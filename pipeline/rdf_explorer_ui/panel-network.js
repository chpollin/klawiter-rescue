// Druckvorschläge panel: where do the proposals between print and Wiki form
// clean pairs among the selected units, and where do they tangle? Every
// connected component of the proposal network is one small figure, ordered
// from pairs to tangles, and the one very large component is a disc of the
// same area per node (network-figure.js holds the drawing and its rule).
//
// The panel registers two dimensions.
// "netzform": a print object takes the class of its component; a Wiki page
// takes the most tangled class among the components its targets lie in
// (Großkomponente over Knäuel over Gabel over Fächer over Paar), so choosing a
// class keeps every page whose most tangled component has that class. Units
// outside the network have categories of their own.
// "komponente": one category per component, the URL storing its index in
// network.json. A print object lies in one component, a Wiki page in every
// component of its targets (`also`), so choosing a figure keeps exactly the
// units drawn in it.
//
// A figure counts as active, drawn at full strength, when it holds a unit of
// its own class that meets every criterion except the two of this panel: that
// unit is one a choice of the class would keep. The number at rest counts the
// selected print objects and Wiki pages in the network, each in its own unit;
// components are counted on demand. A class label chooses the class; a figure
// chooses its component; a modified click on a figure opens it in netz.html.
import { AREA_RULE, CLASSES, GIANT, SIDE_RULE, TARGET_RULE, createFigure, prepare } from "./network-figure.js";
import { PROPOSAL_COLORS } from "./unit-model.js";

const KEY = "netzform";
const COMPONENT = "komponente";
const OUT_PRINT = CLASSES.length;
const OUT_WIKI = CLASSES.length + 1;
const PAGE_PREFIX = "klawiter:entry/";

function register(core, prep) {
  const values = new Uint8Array(core.total);
  values.fill(OUT_WIKI, 0, core.wikiCount);
  values.fill(OUT_PRINT, core.wikiCount);
  const first = new Uint16Array(core.total).fill(prep.comps.length);
  const more = new Map();
  for (const comp of prep.comps) {
    comp.units = [];
    for (const p of comp.prints) {
      const local = core.helpers.printIndex.get(comp.printIds[p]);
      if (local === undefined) continue;
      const unit = core.wikiCount + local;
      values[unit] = comp.cls;
      first[unit] = comp.index;
      comp.units.push(unit);
    }
    for (const page of comp.pages) {
      const unit = core.helpers.wikiIndex.get(page);
      if (unit === undefined) continue;
      values[unit] = values[unit] === OUT_WIKI ? comp.cls : Math.max(values[unit], comp.cls);
      if (first[unit] === prep.comps.length) first[unit] = comp.index;
      else {
        if (!more.has(unit)) more.set(unit, new Set());
        more.get(unit).add(comp.index);
      }
      comp.units.push(unit);
    }
  }
  core.batch(() => {
    core.register({
      key: KEY,
      label: "Druckvorschläge",
      short: "Netzform",
      cats: [
        ...CLASSES.map((cls, index) => ({ label: cls.label, color: PROPOSAL_COLORS[index], mark: "proposed" })),
        { label: "Druckobjekt ohne Vorschlag", color: "#e2d9d1", inapplicable: true },
        { label: "Wiki-Seite ohne Vorschlag", color: "#eee5df", inapplicable: true },
      ],
      values,
    });
    core.register({
      key: COMPONENT,
      label: "Komponente",
      cats: [
        ...prep.comps.map((comp) => ({ label: comp.name, mark: "proposed" })),
        { label: "Außerhalb des Vorschlagsnetzes", inapplicable: true },
      ],
      values: first,
      also: (unit, cat) => more.get(unit)?.has(cat) ?? false,
    });
  });
  return values;
}

export async function mount(root, core) {
  await core.style("panel-network.css");
  const title = root.querySelector(".panel-title");
  const figure = root.querySelector(".panel-figure");
  const body = root.querySelector(".panel-body");
  let data;
  try {
    const response = await fetch("network.json");
    if (!response.ok) throw new Error(response.status);
    data = await response.json();
  } catch {
    body.textContent = "Das Vorschlagsnetz konnte nicht geladen werden.";
    return;
  }
  const prep = prepare(data);
  for (const comp of prep.comps) {
    comp.printIds = data.print.id;
    comp.wholePages = comp.targets.filter((t) => data.targets.iri[t].startsWith(PAGE_PREFIX)).length;
  }
  const own = register(core, prep);

  let active = new Uint8Array(prep.comps.length);
  function computeActive() {
    active = new Uint8Array(prep.comps.length);
    for (const comp of prep.comps)
      if (comp.units.some((unit) => own[unit] === comp.cls && core.passes(unit, [KEY, COMPONENT])))
        active[comp.index] = 1;
  }
  const chosen = (cls) => core.chosen(KEY)?.has(cls) ?? false;
  const picked = (comp) => core.chosen(COMPONENT)?.has(comp.index) ?? false;
  const inside = (comp) => (!core.chosen(KEY) || chosen(comp.cls)) && (!core.chosen(COMPONENT) || picked(comp));

  const plural = (n, one, many) => core.format(n) + " " + (n === 1 ? one : many);
  // Targets named by what they are, a publication or a whole Wiki page.
  function nodes(comp) {
    const publications = comp.targets.length - comp.wholePages;
    const targets = [
      publications ? plural(publications, "Publikation", "Publikationen") : null,
      comp.wholePages ? plural(comp.wholePages, "ganze Wiki-Seite", "ganze Wiki-Seiten") : null,
    ].filter(Boolean);
    return plural(comp.prints.length, "Druckobjekt", "Druckobjekte") + ", Ziel: " + targets.join(" und ");
  }

  const view = createFigure(body, prep, {
    label:
      "Druckvorschläge, eine Figur je Komponente, also je durch Vorschläge verbundene Gruppe: Druckobjekte links, Ziele rechts. " +
      "Pfeiltasten wechseln, Eingabe wählt eine Klasse oder eine Komponente für alle Bereiche.",
    href: (comp) => core.deepLink("netz.html", { komponente: comp.id }),
    open: (comp) => core.toggle(COMPONENT, comp.index),
    pressed: picked,
    state: (comp) => (!active[comp.index] ? "off" : inside(comp) ? "on" : "out"),
    chosen,
    toggle: (cls) => core.toggle(KEY, cls),
    describe: (comp) => [
      comp.name,
      nodes(comp),
      CLASSES[comp.cls].one + ", nur vorgeschlagen",
      SIDE_RULE,
      "Klick grenzt alle Bereiche auf diese Komponente ein",
    ],
    describeClass(cls) {
      const members = prep.comps.filter((comp) => comp.cls === cls && active[comp.index]);
      const tally = core.tally(KEY)[cls];
      return [
        CLASSES[cls].label + ": " + CLASSES[cls].def,
        "Wahl ergibt " + core.units(tally[1], 1) + ", " + core.units(tally[0], 0),
        plural(members.length, "Komponente", "Komponenten") + " in der Auswahl",
        TARGET_RULE,
        ...(cls === GIANT ? [AREA_RULE] : []),
      ];
    },
    tip: core.showTip,
    hideTip: core.hideTip,
  });

  function redraw() {
    computeActive();
    const sizes = [0, 0];
    for (let unit = 0; unit < core.total; unit++)
      if (core.selected[unit] && own[unit] < CLASSES.length) sizes[core.side(unit)]++;
    figure.textContent = "im Netz " + core.units(sizes[1], 1) + ", " + core.units(sizes[0], 0);
    const classes = [...(core.chosen(KEY) || [])].filter((cls) => cls < CLASSES.length);
    const comps = [...(core.chosen(COMPONENT) || [])].filter((index) => index < prep.comps.length);
    title.href = core.deepLink(
      "netz.html",
      comps.length === 1
        ? { komponente: prep.comps[comps[0]].id }
        : { form: classes.length === 1 ? classes[0] : null },
    );
    view.update();
  }

  new ResizeObserver(() => {
    view.draw(body.clientWidth, body.clientHeight);
    redraw();
  }).observe(body);
  core.subscribe(redraw);
  view.draw(body.clientWidth, body.clientHeight);
  redraw();
}
