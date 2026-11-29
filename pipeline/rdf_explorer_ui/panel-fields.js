// Feldweg panel: for the field the filter column shows, one band per pair of
// origin and TEI state carries the selected Wiki pages from where the field's
// value came from (rule, LLM, gap by rule, empty in the source) to what the
// TEI export holds for it. A value that existed and does not reach the TEI
// unchanged is drawn strongly; the ordinary case and the gaps stay quiet. The
// evidence and review stages of felder.html are left to that page: at panel
// size two columns read, four do not.
//
// The bands count the Wiki pages that pass every criterion except this field's
// origin and TEI state, so a band outside the chosen ones stays visible, dimmed.
// The panel registers one dimension per field, `tei-<field>`, joined from
// fields.json by Wiki page id; print objects hold a category of their own there.
//
// Loss rule. A value is lost only where the export could carry it: a producer
// gave it, and the TEI holds another value, no value on a page with
// publications, or no publication on an edition page. The TEI export gives a
// publication only where a page has a publication layer, and an author page
// becomes a person there, so "no publication" on any other page function is
// the expected outcome. It is a category of its own, drawn quietly.
import { ROLES } from "./unit-model.js";

const SVG = "http://www.w3.org/2000/svg";
// Fixed category order of the registered dimensions; the URL stores these
// indices, so fields.json is read by key, never by its own order. Index 5 is
// the print objects' category, index 6 the edition page without publication.
const TEI_KEYS = ["same", "different", "added", "absent", "no-publication"];
const EDITION_LOST = 6;
const NO_PUBLICATION = 4;
// Per category: band label, short label, category label, definition.
const TEI = [
  ["im TEI gleich", "TEI gleich", "Gleicher Wert", "Eine Publikation der Seite trägt im TEI wörtlich diesen Wert."],
  ["im TEI anders", "TEI anders", "Anderer Wert", "Die Publikationen der Seite tragen im TEI nur andere Werte."],
  ["im TEI ergänzt", "TEI ergänzt", "Im TEI ergänzt", "Das Feld ist leer, die Publikationsschicht liefert im TEI einen Wert."],
  ["kein Wert im TEI", "kein TEI-Wert", "Kein Wert im TEI", "Die Seite hat Publikationen im TEI, keine trägt das Feld."],
  [
    "nicht exportiert, Seitenart",
    "Seitenart",
    "Seitenart ohne Publikation",
    "Nicht exportiert: Autorenseiten, Werkübersichten und andere Seiten ohne Publikationsschicht geben im TEI keine Publikation. Das ist erwartet, kein Verlust.",
  ],
  null,
  [
    "Ausgabe ohne TEI-Publikation",
    "Ausgabe o. Publ.",
    "Ausgabe ohne TEI-Publikation",
    "Eine Ausgabenseite gibt im TEI keine Publikation, ihr Wert erreicht den Export nicht.",
  ],
];
// Origins as the categories of the built-in dimension feld-<Feld>: 0 Leer,
// 1 Lücke nach Regel, 2 Regelbasiert, 3 LLM-Ergänzung, 4 Verfahren offen.
const ORIGIN_ORDER = [2, 3, 4, 1, 0];
const ORIGIN = {
  0: ["leer in der Quelle", "leer"],
  1: ["Lücke nach Regel", "Lücke"],
  2: ["Regel", "Regel"],
  3: ["LLM", "LLM"],
  4: ["Verfahren offen", "offen"],
};
const TEI_ORDER = [0, 1, 3, EDITION_LOST, 2, NO_PUBLICATION];
const GAPS = new Set([0, 1]);
const LOSSES = new Set([1, 3, EDITION_LOST]);
// Fill of a segment of a TEI node by the origin of its pairs, so an LLM value
// that reaches the TEI stays hatched there.
const ORIGIN_FILL = { 0: "var(--paper)", 1: "var(--paper)", 2: ROLES.rule, 3: "url(#fields-hatch-llm)", 4: ROLES.open };
const REVIEW = { proposed: "vorgeschlagen", contested: "strittig", confirmed: "bestätigt" };
const NODE = 8;
const LABEL_ROOM = 15;
const PAD = 4;
const MIN_BAND = 1.5;

function svg(tag, attrs = {}, parent) {
  const el = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  parent?.append(el);
  return el;
}

// Dimension keys allow only lowercase ASCII.
const slug = (field) =>
  field.toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss");

// What becomes of a value: lost (see the loss rule), gained (an empty field
// the TEI fills), not exported as expected for its page function, a gap, or
// the ordinary case.
function kind(origin, tei) {
  if (GAPS.has(origin)) return tei === 2 ? "gain" : "gap";
  if (tei === NO_PUBLICATION) return "expected";
  return LOSSES.has(tei) ? "loss" : "plain";
}

export async function mount(root, core) {
  await core.style("panel-fields.css");
  const title = root.querySelector(".panel-title");
  const figure = root.querySelector(".panel-figure");
  const body = root.querySelector(".panel-body");
  const response = await fetch("fields.json");
  if (!response.ok) throw new Error(response.status);
  const data = await response.json();

  // Join fields.json to the units by Wiki page id.
  const row = new Map(data.pages.id.map((id, index) => [id, index]));
  const position = new Int32Array(core.wikiCount);
  for (let unit = 0; unit < core.wikiCount; unit++) {
    const at = row.get(core.data.wiki.id[unit]);
    if (at === undefined) throw new Error("Wiki page " + core.data.wiki.id[unit] + " has no field route");
    position[unit] = at;
  }
  const teiIndex = data.stages.tei.map((key) => TEI_KEYS.indexOf(key));
  if (teiIndex.includes(-1)) throw new Error("Unknown TEI state in fields.json");
  const edition = data.kinds.indexOf("edition-page");
  const isEdition = (unit) => data.pages.kind[position[unit]] === edition;
  // Pages whose literally equal TEI value is marked as an LLM value (resp app-llm).
  const llmCarried = Object.fromEntries(
    core.fields.map((field) => [field, new Set(data.teiLlm?.[field] || [])]),
  );
  const reviews = data.stages.review;
  const teiDim = (field) => "tei-" + slug(field);
  core.batch(() => {
    for (const field of core.fields) {
      const codes = data.codes[field];
      const values = new Uint8Array(core.total).fill(TEI_KEYS.length);
      for (let unit = 0; unit < core.wikiCount; unit++) {
        const state = teiIndex[codes[position[unit]] % 10];
        values[unit] = state === NO_PUBLICATION && isEdition(unit) ? EDITION_LOST : state;
      }
      core.register({
        key: teiDim(field),
        label: "TEI-Export, " + core.fieldLabel(field),
        short: "TEI " + core.fieldLabel(field),
        cats: [
          ...TEI_KEYS.map((key, index) => ({
            label: TEI[index][2],
            color: [ROLES.count, ROLES.loss, ROLES.count, ROLES.loss, "#e4ddd5"][index],
            mark: index === NO_PUBLICATION ? "gap" : undefined,
          })),
          { label: "Druckobjekt, kein Feldweg", color: "#f1ece5", mark: "none", inapplicable: true },
          { label: TEI[EDITION_LOST][2], color: ROLES.loss },
        ],
        values,
      });
    }
  });

  const tools = root.querySelector(".panel-tools");
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "fields-toggle";
  toggle.textContent = "nur Werte";
  toggle.title = "Seiten ohne Wert im Feld ausblenden";
  toggle.onclick = () => core.setView("werte", onlyValues() ? null : "1");
  tools.append(toggle);

  const chart = svg("svg", {
    role: "group",
    "aria-label":
      "Weg des Felds von der Erzeugung zum TEI-Export. Pfeiltasten wechseln zwischen Knoten und Bändern, Eingabe wählt.",
  });
  const note = document.createElement("p");
  note.className = "fields-note";
  body.append(chart, note);
  const items = new Map();
  let focusKey = "o2";

  const onlyValues = () => core.view("werte") === "1";
  const keys = () => ({ origin: "feld-" + core.field, tei: teiDim(core.field) });

  function counts() {
    const { origin, tei } = keys();
    const o = core.dim(origin).values;
    const t = core.dim(tei).values;
    const codes = data.codes[core.field];
    const flows = new Map();
    const carried = llmCarried[core.field];
    let pairs = 0;
    for (let unit = 0; unit < core.wikiCount; unit++) {
      if (!core.passes(unit, [origin, tei])) continue;
      if (onlyValues() && GAPS.has(o[unit])) continue;
      const id = o[unit] + "-" + t[unit];
      if (!flows.has(id)) flows.set(id, { origin: o[unit], tei: t[unit], n: 0, llm: 0, review: {} });
      const flow = flows.get(id);
      flow.n++;
      if (carried.has(position[unit])) flow.llm++;
      const state = reviews[Math.floor(codes[position[unit]] / 10) % 10];
      if (REVIEW[state]) flow.review[state] = (flow.review[state] || 0) + 1;
      pairs++;
    }
    return { flows: [...flows.values()], pairs };
  }

  function activate(item) {
    const { origin, tei } = keys();
    if (item.col === 0) core.toggle(origin, item.origin);
    else if (item.col === 2) core.toggle(tei, item.tei);
    else {
      // A band chooses its origin and its TEI state together, or releases both.
      const origins = new Set(core.chosen(origin));
      const states = new Set(core.chosen(tei));
      const both = origins.has(item.origin) && states.has(item.tei);
      for (const [set, value] of [
        [origins, item.origin],
        [states, item.tei],
      ])
        if (both) set.delete(value);
        else set.add(value);
      core.batch(() => {
        core.setChosen(origin, [...origins]);
        core.setChosen(tei, [...states]);
      });
    }
  }

  function tipLines(item) {
    const field = core.fieldLabel(core.field);
    if (item.col === 0) return [field + ": " + ORIGIN[item.origin][0], core.units(item.n, 0)];
    if (item.col === 2) return [field + ": " + TEI[item.tei][2], core.units(item.n, 0), TEI[item.tei][3]];
    const lines = [
      ORIGIN[item.origin][0] + " nach " + TEI[item.tei][0],
      core.units(item.n, 0) + ", " + field,
    ];
    if (item.kind === "loss")
      lines.push(item.tei === 1 ? "Der Wert weicht im TEI ab." : "Der Wert erreicht den TEI nicht.");
    if (item.kind === "expected") lines.push(TEI[item.tei][3]);
    if (item.origin === 3 && item.tei === 0)
      lines.push(
        core.format(item.llm) +
          " davon im TEI als LLM-Wert ausgewiesen, " +
          core.format(item.n - item.llm) +
          " gleich aus einer Publikation nach Regel",
      );
    const reviewed = Object.entries(item.review).map(([state, n]) => core.format(n) + " " + REVIEW[state]);
    lines.push(reviewed.length ? "Prüfstand: " + reviewed.join(", ") : "Nicht geprüft");
    return lines;
  }

  function focusable(el, item) {
    el.setAttribute("tabindex", "-1");
    el.setAttribute("role", "button");
    el.setAttribute("aria-label", tipLines(item).join(". "));
    const show = () => core.showTip(el, tipLines(item));
    el.addEventListener("click", () => {
      focusKey = item.key;
      activate(item);
    });
    el.addEventListener("pointerenter", show);
    el.addEventListener("pointerleave", () => core.hideTip());
    el.addEventListener("focus", () => {
      focusKey = item.key;
      show();
    });
    el.addEventListener("blur", () => core.hideTip());
    item.el = el;
    items.set(item.key, item);
  }

  // Vertical layout of one column: every node gets at least a label's height,
  // and the scale is the largest at which every column fits.
  function scaleFor(values, room) {
    let scale = room;
    for (let round = 0; round < 4; round++) {
      let fixed = PAD * (values.length - 1);
      let free = 0;
      for (const v of values) {
        if (v * scale < LABEL_ROOM) fixed += LABEL_ROOM;
        else free += v;
      }
      scale = free ? Math.max(0, (room - fixed) / free) : room;
    }
    return scale;
  }

  function place(nodes, scale, top) {
    let y = top;
    for (const node of nodes) {
      const height = Math.max(node.thickness, 1);
      const slot = Math.max(height, LABEL_ROOM);
      node.y0 = y + (slot - height) / 2;
      node.y1 = node.y0 + height;
      node.mid = y + slot / 2;
      y += slot + PAD;
    }
  }

  function draw() {
    const width = body.clientWidth;
    const height = body.clientHeight;
    if (!width || !height) return;
    const hadFocus = chart.contains(document.activeElement);
    chart.replaceChildren();
    items.clear();
    const { flows, pairs } = counts();
    note.textContent = "";
    if (!pairs) {
      const [wiki, print] = core.size();
      note.textContent =
        print && !wiki
          ? "Druckobjekte haben keinen Feldweg."
          : onlyValues()
            ? "Keine Wiki-Seite der Auswahl hat einen Wert im Feld."
            : "Keine Wiki-Seite in der Auswahl.";
      return;
    }
    chart.setAttribute("viewBox", `0 0 ${width} ${height}`);
    const short = width < 420;
    const defs = svg("defs", {}, chart);
    for (const [id, color, ground] of [
      ["fields-hatch-llm", ROLES.llm, "#f6ede3"],
      ["fields-hatch-loss", ROLES.loss, "#f7e6e1"],
    ]) {
      const hatch = svg("pattern", { id, width: 5, height: 5, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
      svg("rect", { width: 5, height: 5, fill: ground }, hatch);
      svg("line", { x1: 0, y1: 0, x2: 0, y2: 5, stroke: color, "stroke-width": 2.2 }, hatch);
    }

    const { origin: originKey, tei: teiKey } = keys();
    const chosenO = core.chosen(originKey);
    const chosenT = core.chosen(teiKey);
    const left = ORIGIN_ORDER.map((origin) => ({ col: 0, origin, n: 0, key: "o" + origin }));
    const right = TEI_ORDER.map((tei) => ({ col: 2, tei, n: 0, key: "t" + tei }));
    for (const flow of flows) {
      left.find((d) => d.origin === flow.origin).n += flow.n;
      right.find((d) => d.tei === flow.tei).n += flow.n;
    }
    const lefts = left.filter((d) => d.n);
    const rights = right.filter((d) => d.n);
    const room = height - 4;
    const scale = Math.min(scaleFor(lefts.map((d) => d.n), room), scaleFor(rights.map((d) => d.n), room));
    const thick = (n) => Math.max(n * scale, MIN_BAND);
    for (const nodes of [lefts, rights])
      for (const node of nodes) node.thickness = flows.filter((f) => (node.col ? f.tei === node.tei : f.origin === node.origin)).reduce((sum, f) => sum + thick(f.n), 0);
    place(lefts, scale, 2);
    place(rights, scale, 2);

    // Labels first, so the columns sit next to the widest one.
    const labelLayer = svg("g", {}, chart);
    const labels = [...lefts, ...rights].map((node) => {
      const text = svg("text", { class: "fields-label", y: node.mid, dy: "0.35em" }, labelLayer);
      text.textContent = node.col ? TEI[node.tei][short ? 1 : 0] : ORIGIN[node.origin][short ? 1 : 0];
      // A TEI state that receives a lost value takes the loss colour, so the
      // burgundy band names its outcome at its own end.
      if (node.col && flows.some((f) => f.tei === node.tei && kind(f.origin, f.tei) === "loss"))
        text.classList.add("is-loss");
      return [node, text];
    });
    const widest = (col) => Math.max(0, ...labels.filter(([n]) => n.col === col).map(([, t]) => t.getComputedTextLength()));
    const xLeft = Math.ceil(widest(0)) + 6;
    const xRight = width - Math.ceil(widest(2)) - 6 - NODE;
    for (const [node, text] of labels) {
      if (node.col) text.setAttribute("x", xRight + NODE + 5);
      else {
        text.setAttribute("x", xLeft - 5);
        text.setAttribute("text-anchor", "end");
      }
    }

    // Bands: sorted out of each origin by TEI order and into each TEI state by
    // origin order, so they do not cross inside a node.
    const yOut = new Map(lefts.map((d) => [d.origin, d.y0]));
    const yIn = new Map(rights.map((d) => [d.tei, d.y0]));
    const bands = flows.map((flow) => ({ ...flow, col: 1, key: "f" + flow.origin + "-" + flow.tei, kind: kind(flow.origin, flow.tei) }));
    bands.sort((a, b) => ORIGIN_ORDER.indexOf(a.origin) - ORIGIN_ORDER.indexOf(b.origin) || TEI_ORDER.indexOf(a.tei) - TEI_ORDER.indexOf(b.tei));
    for (const band of bands) {
      band.a = yOut.get(band.origin);
      yOut.set(band.origin, band.a + thick(band.n));
    }
    [...bands]
      .sort((a, b) => TEI_ORDER.indexOf(a.tei) - TEI_ORDER.indexOf(b.tei) || ORIGIN_ORDER.indexOf(a.origin) - ORIGIN_ORDER.indexOf(b.origin))
      .forEach((band) => {
        band.b = yIn.get(band.tei);
        yIn.set(band.tei, band.b + thick(band.n));
      });
    const x0 = xLeft + NODE;
    const x1 = xRight;
    const mid = (x0 + x1) / 2;
    const flowLayer = svg("g", {}, chart);
    // Quiet bands below, losses on top, so a broad gap never covers a loss.
    const rank = { gap: 0, expected: 0, plain: 1, gain: 2, loss: 3 };
    for (const band of [...bands].sort((a, b) => rank[a.kind] - rank[b.kind] || b.n - a.n)) {
      const t = thick(band.n);
      const d =
        `M${x0},${band.a}C${mid},${band.a} ${mid},${band.b} ${x1},${band.b}` +
        `L${x1},${band.b + t}C${mid},${band.b + t} ${mid},${band.a + t} ${x0},${band.a + t}Z`;
      const path = svg("path", { d, class: "fields-flow is-" + band.kind }, flowLayer);
      if (band.origin === 3) path.classList.add("is-llm");
      if (band.origin === 4) path.classList.add("is-open");
      const inside = (!chosenO || chosenO.has(band.origin)) && (!chosenT || chosenT.has(band.tei));
      if (!inside) path.classList.add("is-out");
      path.setAttribute("aria-pressed", String(Boolean(chosenO?.has(band.origin) && chosenT?.has(band.tei))));
      band.y = (band.a + band.b) / 2 + t / 2;
      focusable(path, band);
    }

    const nodeLayer = svg("g", {}, chart);
    for (const node of [...lefts, ...rights]) {
      const chosen = node.col ? chosenT : chosenO;
      const cat = node.col ? node.tei : node.origin;
      const g = svg("g", { class: "fields-node" }, nodeLayer);
      const textWidth = labels.find(([n]) => n === node)[1].getComputedTextLength();
      const hitX = node.col ? xRight : xLeft - textWidth - 6;
      svg("rect", { x: hitX, y: node.mid - LABEL_ROOM / 2, width: textWidth + NODE + 6, height: LABEL_ROOM, class: "fields-hit" }, g);
      if (node.col === 0) {
        const bar = svg("rect", { x: xLeft, y: node.y0, width: NODE, height: node.y1 - node.y0, class: "fields-bar" }, g);
        bar.classList.add("is-o" + node.origin);
      } else {
        // A TEI node is stacked by the origins of its pairs, in the order the bands arrive.
        let y = node.y0;
        for (const band of bands.filter((b) => b.tei === node.tei).sort((a, b) => a.b - b.b)) {
          const h = thick(band.n);
          const seg = svg("rect", { x: xRight, y, width: NODE, height: h, class: "fields-bar", style: "fill:" + ORIGIN_FILL[band.origin] }, g);
          if (GAPS.has(band.origin)) seg.classList.add("is-hollow");
          y += h;
        }
      }
      if (chosen && !chosen.has(cat)) g.classList.add("is-out");
      g.setAttribute("aria-pressed", String(Boolean(chosen?.has(cat))));
      node.y = node.mid;
      focusable(g, node);
    }
    // Labels above the bands and bars; they take no pointer events.
    chart.append(labelLayer);

    const current = items.get(focusKey) || items.values().next().value;
    focusKey = current.key;
    current.el.setAttribute("tabindex", "0");
    if (hadFocus) current.el.focus();
  }

  chart.addEventListener("keydown", (event) => {
    const current = items.get(focusKey);
    if (!current) return;
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      activate(current);
      return;
    }
    const all = [...items.values()];
    let next;
    if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      const column = all.filter((item) => item.col === current.col).sort((a, b) => a.y - b.y);
      next = column[column.indexOf(current) + (event.key === "ArrowUp" ? -1 : 1)];
    } else if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      const col = current.col + (event.key === "ArrowLeft" ? -1 : 1);
      next = all.filter((item) => item.col === col).sort((a, b) => Math.abs(a.y - current.y) - Math.abs(b.y - current.y))[0];
    } else return;
    event.preventDefault();
    if (!next) return;
    current.el.setAttribute("tabindex", "-1");
    next.el.setAttribute("tabindex", "0");
    focusKey = next.key;
    next.el.focus();
  });

  function redraw() {
    let n = 0;
    const origin = core.dim("feld-" + core.field).values;
    for (let unit = 0; unit < core.wikiCount; unit++)
      if (core.selected[unit] && !(onlyValues() && GAPS.has(origin[unit]))) n++;
    const field = core.fieldLabel(core.field);
    figure.textContent = field + (onlyValues() ? " mit Wert" : "") + " auf " + core.units(n, 0);
    toggle.setAttribute("aria-pressed", String(onlyValues()));
    // The deep page selects one TEI state, or else one origin, when exactly one is chosen.
    const { origin: originKey, tei: teiKey } = keys();
    const states = [...(core.chosen(teiKey) || [])];
    const origins = [...(core.chosen(originKey) || [])];
    const wahl =
      states.length === 1
        ? // felder.html gives the edition page without publication the index after the data's own states.
          "3." + (states[0] === EDITION_LOST ? data.stages.tei.length : data.stages.tei.indexOf(TEI_KEYS[states[0]]))
        : origins.length === 1 && origins[0] < 5
          ? "0." + data.stages.origin.indexOf(["missing", "rule-gap", "regex", "llm", "other"][origins[0]])
          : null;
    title.href = core.deepLink("felder.html", { werte: onlyValues() ? "1" : null, wahl });
    draw();
  }

  new ResizeObserver(draw).observe(body);
  // Labels are measured; a web font that arrives later changes their width.
  document.fonts?.ready.then(draw);
  core.subscribe(redraw);
  redraw();
}
