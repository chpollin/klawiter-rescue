// Bestand panel: how the selection is composed by the colouring dimension,
// per source. Every source is one column of the same height, its 100 %, so a
// Wiki column and a print column compare as shares and never as one quantity
// or one area. A segment is a category of the colouring; its selected part is
// solid from the left edge, the rest of the category stays an outlined light
// area. A segment narrows every panel by its category through the core. The
// one-cell-per-unit map and the opening of single units belong to bestand.html,
// which the panel title links with the current criteria.
//
// Labels: a category is named once, in its tallest segment (a type is Wiki or
// print, so each side names its own), when that segment can carry a line; the residual
// categories ("Weitere ...") and the gaps and fields print does not have, pale
// and outlined like the hollow bar of the Zeit panel, stay unnamed. The text budget of the dashboard
// allows no more, and the name of every segment is on hover and focus with
// its count.
const SVG = "http://www.w3.org/2000/svg";
const COLORS = [
  ["typ", "Typ"],
  ["abgleich", "Druckabgleich"],
  ["feld", "Feld"],
];
const SHORT = ["Wiki", "Hauptb.", "Add. I", "Add. II"];
const HEAD = 16;
const GAP = 8;
// The Wiki column stands apart from the three print columns.
const SIDE_GAP = 26;
// Two line heights: a name needs room around it to read as the segment's.
const MIN_LABEL = 28;
const RESIDUAL = /^Weitere /;

function svg(tag, attrs = {}, parent) {
  const el = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  parent?.append(el);
  return el;
}

export async function mount(root, core) {
  await core.style("panel-holdings.css");
  const title = root.querySelector(".panel-title");
  const figure = root.querySelector(".panel-figure");
  const body = root.querySelector(".panel-body");
  const pick = document.createElement("select");
  pick.setAttribute("aria-label", "Bestand teilen nach");
  root.querySelector(".panel-tools").append(pick);
  const chart = svg("svg", {
    role: "group",
    "aria-label":
      "Bestand je Quelle, jede Spalte ist der ganze Bestand ihrer Quelle. Pfeiltasten wechseln zwischen den Abschnitten, Eingabe wählt die Kategorie.",
  });
  body.append(chart);
  const items = new Map();
  let focusKey = null;

  const colorChoice = () => {
    const value = core.view("farbe");
    return COLORS.some(([key]) => key === value) ? value : "typ";
  };
  const colorDim = () => {
    const choice = colorChoice();
    return core.dim(choice === "feld" ? "feld-" + core.field : choice);
  };

  function fillPicker() {
    pick.replaceChildren(
      ...COLORS.map(
        ([key, label]) =>
          new Option(
            key === "feld" ? "Feld " + core.fieldLabel(core.field) : label,
            key,
            false,
            key === colorChoice(),
          ),
      ),
    );
  }
  pick.onchange = () => core.setView("farbe", pick.value === "typ" ? null : pick.value);

  // Per source and category: all units and the selected ones.
  function counts(dim) {
    const rows = [0, 1, 2, 3].map(() => dim.cats.map(() => [0, 0]));
    for (let unit = 0; unit < core.total; unit++) {
      const cell = rows[core.source(unit)][dim.values[unit]];
      cell[0]++;
      cell[1] += core.selected[unit];
    }
    return rows;
  }

  function describe(item) {
    const dim = colorDim();
    const cat = dim.cats[item.cat];
    const side = item.source ? 1 : 0;
    const lines = [
      cat.label + ", " + core.SOURCES[item.source],
      core.units(item.selected, side) + " gewählt von " + core.format(item.all),
      Math.round((100 * item.all) / item.sourceSize) + " % der Quelle",
    ];
    if (cat.note) lines.push(cat.note);
    return lines;
  }

  function focusable(g, item) {
    g.setAttribute("tabindex", "-1");
    g.setAttribute("role", "button");
    g.setAttribute("aria-label", describe(item).slice(0, 2).join(", "));
    const show = () => core.showTip(g, describe(item));
    g.addEventListener("click", () => {
      focusKey = item.key;
      core.toggle(colorDim().key, item.cat);
    });
    g.addEventListener("pointerenter", show);
    g.addEventListener("pointerleave", () => core.hideTip());
    g.addEventListener("focus", () => {
      focusKey = item.key;
      show();
    });
    g.addEventListener("blur", () => core.hideTip());
    item.el = g;
    items.set(item.key, item);
  }

  // Hatching for a proposal or an LLM value, so neither reads as strong as a
  // decision or a rule value would.
  function hatch(defs, color, index) {
    const id = "holdings-hatch-" + index;
    const pattern = svg("pattern", { id, width: 4, height: 4, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
    svg("rect", { width: 4, height: 4, fill: "#fbf8f4" }, pattern);
    svg("line", { x1: 0, y1: 0, x2: 0, y2: 4, stroke: color, "stroke-width": 2.4 }, pattern);
    return "url(#" + id + ")";
  }

  function fitText(text, room) {
    const full = text.textContent;
    if (text.getComputedTextLength() <= room) return;
    let n = full.length;
    while (n > 1 && text.getComputedTextLength() > room) text.textContent = full.slice(0, --n) + "…";
    if (text.getComputedTextLength() > room) text.textContent = "";
  }

  function draw() {
    const width = body.clientWidth;
    const height = body.clientHeight;
    if (!width || !height) return;
    const hadFocus = chart.contains(document.activeElement);
    chart.replaceChildren();
    items.clear();
    chart.setAttribute("viewBox", `0 0 ${width} ${height}`);
    const dim = colorDim();
    const chosen = core.chosen(dim.key);
    const rows = counts(dim);
    const defs = svg("defs", {}, chart);
    const fills = dim.cats.map((cat, index) =>
      cat.mark === "proposed" || cat.mark === "llm" ? hatch(defs, cat.color, index) : cat.color,
    );
    const column = (width - SIDE_GAP - 2 * GAP) / 4;
    const x = (s) => (s === 0 ? 0 : column + SIDE_GAP + (s - 1) * (column + GAP));
    const room = height - HEAD - 1;
    svg("line", { x1: column + SIDE_GAP / 2, x2: column + SIDE_GAP / 2, y1: 2, y2: height, class: "holdings-side" }, chart);

    const segments = [];
    for (let s = 0; s < 4; s++) {
      const name = svg("text", { x: x(s), y: 11, class: "holdings-source" }, chart);
      name.textContent = core.SOURCES[s];
      if (name.getComputedTextLength() > column) name.textContent = SHORT[s];
      const size = rows[s].reduce((n, [all]) => n + all, 0);
      let y = HEAD;
      for (const [cat, [all, selected]] of rows[s].entries()) {
        if (!all) continue;
        const h = (room * all) / size;
        segments.push({ key: s + ":" + cat, source: s, cat, all, selected, sourceSize: size, x: x(s), y, h });
        y += h;
      }
    }

    const layer = svg("g", {}, chart);
    for (const seg of segments) {
      const category = dim.cats[seg.cat];
      const g = svg("g", { class: "holdings-seg" }, layer);
      if (chosen && !chosen.has(seg.cat)) g.classList.add("is-out");
      g.setAttribute("aria-pressed", String(Boolean(chosen?.has(seg.cat))));
      const top = Math.round(seg.y);
      const bottom = Math.round(seg.y + seg.h);
      const h = Math.max(1, bottom - top - (bottom - top > 3 ? 1 : 0));
      svg("rect", { x: seg.x, y: top, width: column, height: h, class: "holdings-rest", fill: category.color, stroke: category.color }, g);
      const share = seg.selected / seg.all;
      if (seg.selected)
        svg("rect", { x: seg.x, y: top, width: Math.max(1, column * share), height: h, class: "holdings-chosen", fill: fills[seg.cat] }, g);
      if (category.mark === "gap" || category.mark === "none") g.classList.add("is-gap");
      seg.y = top;
      seg.h = h;
      focusable(g, seg);
    }

    // One name per category and side, in its tallest segment.
    const best = new Map();
    for (const seg of segments) {
      const id = seg.cat;
      const category = dim.cats[seg.cat];
      const quiet = category.mark === "gap" || category.mark === "none";
      if (RESIDUAL.test(category.label) || quiet || seg.h < MIN_LABEL) continue;
      if (!best.has(id) || best.get(id).h < seg.h) best.set(id, seg);
    }
    for (const seg of best.values()) {
      const text = svg("text", { x: seg.x + 4, y: seg.y + seg.h / 2, dy: "0.35em", class: "holdings-label" }, seg.el);
      text.textContent = dim.cats[seg.cat].label;
      fitText(text, column - 7);
    }

    const current = items.get(focusKey) || items.values().next().value;
    if (!current) return;
    focusKey = current.key;
    current.el.setAttribute("tabindex", "0");
    if (hadFocus) current.el.focus();
  }

  chart.addEventListener("keydown", (event) => {
    const current = items.get(focusKey);
    if (!current) return;
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      core.toggle(colorDim().key, current.cat);
      return;
    }
    const all = [...items.values()];
    let next;
    if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      const col = all.filter((item) => item.source === current.source);
      next = col[col.indexOf(current) + (event.key === "ArrowUp" ? -1 : 1)];
    } else if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      const source = current.source + (event.key === "ArrowLeft" ? -1 : 1);
      const mid = current.y + current.h / 2;
      next = all
        .filter((item) => item.source === source)
        .sort((a, b) => Math.abs(a.y + a.h / 2 - mid) - Math.abs(b.y + b.h / 2 - mid))[0];
    } else return;
    event.preventDefault();
    if (!next) return;
    current.el.setAttribute("tabindex", "-1");
    next.el.setAttribute("tabindex", "0");
    focusKey = next.key;
    next.el.focus();
  });

  function redraw() {
    fillPicker();
    const [wiki, print] = core.size();
    figure.textContent = core.units(wiki, 0) + ", " + core.units(print, 1);
    const choice = colorChoice();
    title.href = core.deepLink("bestand.html", {
      farbe: choice === "typ" ? null : choice === "feld" ? "feld-" + core.field : choice,
    });
    draw();
  }

  new ResizeObserver(draw).observe(body);
  // Labels are measured; a web font that arrives later changes their width.
  document.fonts?.ready.then(draw);
  core.subscribe(redraw);
  redraw();
}
