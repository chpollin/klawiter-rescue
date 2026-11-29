// Druckvorschläge panel: where do the proposals between print and Wiki form
// clean pairs among the selected units, and where do they tangle? Every
// connected component of the proposal network is one small figure, ordered
// from pairs to tangles, and the one very large component is a disc of the
// same area per node (network-figure.js holds the drawing and its rule).
//
// The panel registers the dimension "netzform": a print object takes the class
// of its component; a Wiki page takes the most tangled class among the
// components its targets lie in (Großkomponente over Knäuel over Gabel over
// Fächer over Paar), so choosing a class keeps every page that takes part in
// such a component. Units outside the network have categories of their own.
// A class label chooses the class for every panel; a figure opens netz.html
// with its component.
import { AREA_RULE, CLASSES, GIANT, createFigure, prepare } from "./network-figure.js";

const KEY = "netzform";
const OUT_PRINT = CLASSES.length;
const OUT_WIKI = CLASSES.length + 1;
const COLORS = ["#527c8f", "#306763", "#ab6c28", "#9a5b75", "#604a75", "#e2d9d1", "#eee5df"];

function register(core, prep) {
  const values = new Uint8Array(core.total);
  values.fill(OUT_WIKI, 0, core.wikiCount);
  values.fill(OUT_PRINT, core.wikiCount);
  for (const comp of prep.comps) {
    comp.units = [];
    for (const p of comp.prints) {
      const local = core.helpers.printIndex.get(comp.printIds[p]);
      if (local === undefined) continue;
      const unit = core.wikiCount + local;
      values[unit] = comp.cls;
      comp.units.push(unit);
    }
    for (const page of comp.pages) {
      const unit = core.helpers.wikiIndex.get(page);
      if (unit === undefined) continue;
      values[unit] = values[unit] === OUT_WIKI ? comp.cls : Math.max(values[unit], comp.cls);
      comp.units.push(unit);
    }
  }
  core.register({
    key: KEY,
    label: "Druckvorschläge",
    short: "Netzform",
    cats: [
      ...CLASSES.map((cls, index) => ({ label: cls.label, color: COLORS[index], mark: "proposed" })),
      { label: "Druckobjekt ohne Vorschlag", color: COLORS[5], inapplicable: true },
      { label: "Wiki-Seite ohne Vorschlag", color: COLORS[6], inapplicable: true },
    ],
    values,
  });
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
    comp.targetCount = comp.targets.length;
  }
  register(core, prep);

  // A component is active when one of its units meets every criterion but
  // this panel's own, so a figure outside a chosen class stays visible, dimmed.
  let active = new Uint8Array(prep.comps.length);
  function computeActive() {
    active = new Uint8Array(prep.comps.length);
    for (const comp of prep.comps)
      if (comp.units.some((unit) => core.passes(unit, KEY))) active[comp.index] = 1;
  }
  const chosen = (cls) => core.chosen(KEY)?.has(cls) ?? false;
  const inside = (comp) => !core.chosen(KEY) || chosen(comp.cls);

  const plural = (n, one, many) => core.format(n) + " " + (n === 1 ? one : many);
  const nodes = (comp) =>
    plural(comp.prints.length, "Druckobjekt", "Druckobjekte") + ", " + plural(comp.targetCount, "Wiki-Ziel", "Wiki-Ziele");

  const view = createFigure(body, prep, {
    label:
      "Druckvorschläge, eine Figur je Komponente, also je durch Vorschläge verbundene Gruppe: Druckobjekte links, Wiki-Ziele rechts. " +
      "Pfeiltasten wechseln, Eingabe wählt eine Klasse oder öffnet eine Komponente im Vorschlagsnetz.",
    href: (comp) => core.deepLink("netz.html", { komponente: comp.id }),
    open: null,
    state: (comp) => (!active[comp.index] ? "off" : inside(comp) ? "on" : "out"),
    chosen,
    toggle: (cls) => core.toggle(KEY, cls),
    describe: (comp) => [comp.name, nodes(comp), CLASSES[comp.cls].one + ", nur vorgeschlagen"],
    describeClass(cls) {
      const members = prep.comps.filter((comp) => comp.cls === cls && active[comp.index]);
      const tally = core.tally(KEY)[cls];
      return [
        CLASSES[cls].label + ": " + CLASSES[cls].def,
        plural(members.length, "Komponente", "Komponenten") + " in der Auswahl",
        "Wahl ergibt " + core.units(tally[0], 0) + ", " + core.units(tally[1], 1),
        ...(cls === GIANT ? [AREA_RULE] : []),
      ];
    },
    tip: core.showTip,
    hideTip: core.hideTip,
  });

  function redraw() {
    computeActive();
    let lit = 0;
    for (const comp of prep.comps) if (active[comp.index] && inside(comp)) lit++;
    figure.textContent = plural(lit, "Komponente", "Komponenten");
    const classes = [...(core.chosen(KEY) || [])].filter((cls) => cls < CLASSES.length);
    title.href = core.deepLink("netz.html", { form: classes.length === 1 ? classes[0] : null });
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
