// Druckvorschläge panel: where do the proposals between print and Wiki form
// clean pairs among the selected units, and where do they tangle? Every
// connected group of proposals (a component of the network) is one small
// figure, ordered from pairs to tangles, and the one large group is a disc of
// the same area per node, cut into strips by Wiki page (network-figure.js
// holds the drawing and its rule). The interface says "Gruppe"; the address
// keeps the parameter `komponente` for old links.
//
// The panel registers two dimensions.
// "netzform": a print object takes the class of its component; a Wiki page
// takes the most tangled class among the components its targets lie in
// (große Gruppe over Knäuel over Gabel over Fächer over Paar), so choosing a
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
// groups are counted on demand. The labels follow the three parts of netz.html,
// Paare, kleine Gruppen (fans, forks and tangles chosen together) and Große
// Gruppe, so the panel spends no more labels than with one per class; the two
// largest strips of the disc carry their page names. A label chooses its
// classes; a figure or strip chooses its group; a modified click opens it in
// netz.html, a strip with its page expanded.
import { AREA_RULE, CLASSES, GIANT, SIDE_RULE, STRIP_RULE, TARGET_RULE, createFigure, prepare } from "./network-figure.js";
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
      label: "Gruppe",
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
  const chosenClass = (cls) => core.chosen(KEY)?.has(cls) ?? false;
  const chosen = (classes) => classes.every(chosenClass);
  const picked = (comp) => core.chosen(COMPONENT)?.has(comp.index) ?? false;
  const inside = (comp) => (!core.chosen(KEY) || chosenClass(comp.cls)) && (!core.chosen(COMPONENT) || picked(comp));
  // A label of several classes chooses them together and releases them together.
  function toggle(classes) {
    const now = new Set(core.chosen(KEY) || []);
    const on = classes.every((cls) => now.has(cls));
    for (const cls of classes) on ? now.delete(cls) : now.add(cls);
    core.setChosen(KEY, [...now]);
  }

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
  const untitled = (n) => (n ? [plural(n, "Druckobjekt", "Druckobjekte") + " ohne gelesenen Titel, hohl"] : []);

  const view = createFigure(body, prep, {
    label:
      "Druckvorschläge, eine Figur je durch Vorschläge verbundene Gruppe: Druckobjekte links, Ziele rechts. " +
      "Pfeiltasten wechseln, Eingabe wählt eine Klasse oder eine Gruppe für alle Bereiche.",
    groups: [
      { label: "Paare", classes: [0] },
      { label: "kleine Gruppen", classes: [1, 2, 3] },
      { label: CLASSES[GIANT].label, classes: [GIANT] },
    ],
    strips: {
      shown: 12,
      names: () => 2,
      counts: false,
      restLabel: false,
      below: true,
      href: (comp, strip) =>
        core.deepLink("netz.html", strip.page === null ? { komponente: comp.id } : { komponente: comp.id, seiten: strip.page }),
      open: (comp) => core.toggle(COMPONENT, comp.index),
      describe: (comp, strip) => [
        strip.title,
        plural(strip.count, "Druckobjekt", "Druckobjekte") + " der großen Gruppe von " + core.format(comp.prints.length),
        ...untitled(strip.untitled),
        STRIP_RULE,
        "Klick grenzt alle Bereiche auf die große Gruppe ein",
      ],
    },
    href: (comp) => core.deepLink("netz.html", { komponente: comp.id }),
    open: (comp) => core.toggle(COMPONENT, comp.index),
    pressed: picked,
    state: (comp) => (!active[comp.index] ? "off" : inside(comp) ? "on" : "out"),
    chosen,
    toggle,
    describe: (comp) => [
      comp.name,
      nodes(comp),
      ...untitled(comp.open.size),
      CLASSES[comp.cls].one + ", nur vorgeschlagen",
      SIDE_RULE,
      "Klick grenzt alle Bereiche auf diese Gruppe ein",
    ],
    describeClass(classes) {
      const members = prep.comps.filter((comp) => classes.includes(comp.cls) && active[comp.index]);
      const tally = core.tally(KEY);
      const sum = (side) => classes.reduce((n, cls) => n + tally[cls][side], 0);
      return [
        ...classes.map((cls) => CLASSES[cls].label + ": " + CLASSES[cls].def),
        "Wahl ergibt " + core.units(sum(1), 1) + ", " + core.units(sum(0), 0),
        plural(members.length, "Gruppe", "Gruppen") + " in der Auswahl",
        TARGET_RULE,
        ...(classes.includes(GIANT) ? [AREA_RULE] : []),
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
