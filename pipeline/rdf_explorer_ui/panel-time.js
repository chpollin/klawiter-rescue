// Zeit panel: one row per source, one column per period of the recorded
// year, and the units without a year as a column of their own. A bar's height
// is the share of its source's units in that period, so a Wiki row and a print
// row compare as shapes and no number adds pages and objects. The bars count
// the units that pass every criterion except source and period; a bar outside
// the chosen source or period stays visible, dimmed.
const SVG = "http://www.w3.org/2000/svg";
const LABEL_WIDTH = 82;
// The axis uses the category names of the criteria at every width; where they
// do not fit side by side, every second one moves to a second line.
const AXIS = 18;
const AXIS_TWO = 32;
const NO_YEAR = 5;

function svg(tag, attrs = {}, parent) {
  const el = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  parent?.append(el);
  return el;
}

export function mount(root, core) {
  const title = root.querySelector(".panel-title");
  const figure = root.querySelector(".panel-figure");
  const body = root.querySelector(".panel-body");
  const period = core.dim("zeit");
  const source = core.dim("quelle");
  const chart = svg("svg", {
    role: "group",
    "aria-label":
      "Einheiten nach Quelle und Zeitraum. Pfeiltasten wechseln zwischen Balken und Beschriftungen, Eingabe wählt.",
  });
  body.append(chart);
  // Roving focus over a grid: row r < 4 is a source, column c >= 1 a period;
  // column 0 holds the source labels and row 4 the period labels.
  let focus = [0, 1];
  const items = new Map();

  function counts() {
    const rows = source.cats.map(() => period.cats.map(() => 0));
    for (let unit = 0; unit < core.total; unit++)
      if (core.passes(unit, ["zeit", "quelle"])) rows[source.values[unit]][period.values[unit]]++;
    return rows;
  }

  function activate(r, c) {
    if (c === 0) core.toggle("quelle", r);
    else if (r === 4) core.toggle("zeit", c - 1);
    else {
      // A bar chooses its source and its period together, or releases both.
      const both = core.chosen("quelle")?.has(r) && core.chosen("zeit")?.has(c - 1);
      const periods = new Set(core.chosen("zeit"));
      const sources = new Set(core.chosen("quelle"));
      for (const [set, value] of [
        [sources, r],
        [periods, c - 1],
      ])
        if (both) set.delete(value);
        else set.add(value);
      focus = [r, c];
      core.batch(() => {
        core.setChosen("zeit", [...periods]);
        core.setChosen("quelle", [...sources]);
      });
    }
  }

  function describe(r, c, rows) {
    if (c === 0) return [source.cats[r].label];
    if (r === 4) return [period.cats[c - 1].label];
    const all = rows[r].reduce((a, b) => a + b, 0);
    const n = rows[r][c - 1];
    return [
      source.cats[r].label + ", " + period.cats[c - 1].label,
      core.units(n, r ? 1 : 0) +
        (all ? ", " + Math.round((100 * n) / all) + " % der Quelle" : ""),
    ];
  }

  function item(r, c, rows, label) {
    const g = svg("g", { class: "time-item", role: "button", tabindex: "-1", "aria-label": label });
    const show = () => core.showTip(g, describe(r, c, rows));
    g.addEventListener("click", () => activate(r, c));
    g.addEventListener("pointerenter", show);
    g.addEventListener("pointerleave", () => core.hideTip());
    g.addEventListener("focus", () => {
      focus = [r, c];
      show();
    });
    g.addEventListener("blur", () => core.hideTip());
    items.set(r + ":" + c, g);
    return g;
  }

  function draw() {
    const width = body.clientWidth;
    const height = body.clientHeight;
    if (!width || !height) return;
    const hadFocus = chart.contains(document.activeElement);
    chart.replaceChildren();
    items.clear();
    chart.setAttribute("viewBox", `0 0 ${width} ${height}`);
    const rows = counts();
    const chosenPeriods = core.chosen("zeit");
    const chosenSources = core.chosen("quelle");
    const gap = 10;
    const column = (width - LABEL_WIDTH - gap) / 6;
    const x = (c) => LABEL_WIDTH + (c - 1) * column + (c - 1 === NO_YEAR ? gap : 0);
    const probe = svg("text", { class: "time-label" }, chart);
    const stagger = period.cats.some((per) => {
      probe.textContent = per.label;
      return probe.getComputedTextLength() > column - 4;
    });
    probe.remove();
    const axis = stagger ? AXIS_TWO : AXIS;
    const band = (height - axis) / 4;
    for (const [r, cat] of source.cats.entries()) {
      const top = r * band;
      const all = rows[r].reduce((a, b) => a + b, 0);
      const label = item(r, 0, rows, cat.label);
      label.setAttribute("aria-pressed", String(Boolean(chosenSources?.has(r))));
      svg("rect", { x: 0, y: top, width: LABEL_WIDTH - 6, height: band, class: "time-hit" }, label);
      const text = svg("text", { x: 0, y: top + band - 4, class: "time-label" }, label);
      text.textContent = cat.label;
      chart.append(label);
      svg("line", { x1: LABEL_WIDTH, x2: width, y1: top + band - 0.5, y2: top + band - 0.5, class: "time-base" }, chart);
      for (const [p, per] of period.cats.entries()) {
        const c = p + 1;
        const n = rows[r][p];
        const inside = (!chosenSources || chosenSources.has(r)) && (!chosenPeriods || chosenPeriods.has(p));
        const g = item(r, c, rows, cat.label + ", " + per.label);
        g.setAttribute("aria-pressed", String(Boolean(chosenSources?.has(r) && chosenPeriods?.has(p))));
        svg("rect", { x: x(c), y: top, width: column, height: band, class: "time-hit" }, g);
        const h = all ? ((band - 4) * n) / all : 0;
        const w = Math.min(column * 0.66, 46);
        const bar = svg(
          "rect",
          {
            x: x(c) + (column - w) / 2,
            y: top + band - 1 - Math.max(h, n ? 1 : 0),
            width: w,
            height: Math.max(h, n ? 1 : 0),
            class: "time-bar",
          },
          g,
        );
        // Units without a year are a gap: drawn hollow, not as a filled value.
        if (per.mark === "gap") bar.classList.add("is-gap");
        if (!inside) bar.classList.add("is-out");
        chart.append(g);
      }
    }
    for (const [p, per] of period.cats.entries()) {
      const c = p + 1;
      const g = item(4, c, rows, per.label);
      g.setAttribute("aria-pressed", String(Boolean(chosenPeriods?.has(p))));
      svg("rect", { x: x(c), y: height - axis, width: column, height: axis, class: "time-hit" }, g);
      // One line sits under the baseline of the last row; when staggered, every
      // second label rises to a line of its own, still below that baseline.
      const line = stagger && p % 2 === 0 ? 1 : 0;
      const text = svg("text", { x: x(c) + column / 2, y: height - 4 - line * (AXIS_TWO - AXIS), class: "time-label", "text-anchor": "middle" }, g);
      text.textContent = per.label;
      chart.append(g);
      // A label at the edge keeps inside the panel.
      const half = text.getComputedTextLength() / 2;
      if (x(c) + column / 2 + half > width - 1) text.setAttribute("x", width - half - 1);
    }
    const current = items.get(focus.join(":")) || items.get("0:1");
    current.setAttribute("tabindex", "0");
    if (hadFocus) current.focus();
  }

  chart.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      activate(...focus);
      return;
    }
    const step = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[event.key];
    if (!step) return;
    event.preventDefault();
    let [r, c] = focus;
    for (let tries = 0; tries < 7; tries++) {
      r = Math.max(0, Math.min(4, r + step[0]));
      c = Math.max(0, Math.min(6, c + step[1]));
      if (items.has(r + ":" + c)) break;
    }
    const next = items.get(r + ":" + c);
    if (!next) return;
    for (const g of items.values()) g.setAttribute("tabindex", "-1");
    next.setAttribute("tabindex", "0");
    next.focus();
  });

  // The share without a year is the main message for print, so it is the
  // panel's number at rest, per kind of unit and never added across them.
  function redraw() {
    const without = [0, 0];
    const all = [0, 0];
    for (let unit = 0; unit < core.total; unit++) {
      if (!core.selected[unit]) continue;
      all[core.side(unit)]++;
      if (period.values[unit] === NO_YEAR) without[core.side(unit)]++;
    }
    const parts = [0, 1]
      .filter((side) => all[side])
      .map((side) => Math.round((100 * without[side]) / all[side]) + " % der " + (side ? "Druckobjekte" : "Wiki-Seiten"));
    figure.textContent = parts.length ? "ohne Jahr: " + parts.join(", ") : "keine Einheit in der Auswahl";
    figure.title = "Ohne Jahr: " + core.units(without[0], 0) + " von " + core.format(all[0]) + ", " + core.units(without[1], 1) + " von " + core.format(all[1]);
    title.href = core.deepLink("bestand.html", { farbe: "zeit" });
    draw();
  }

  new ResizeObserver(draw).observe(body);
  // Labels are measured; a web font that arrives later changes their width.
  document.fonts?.ready.then(draw);
  core.subscribe(redraw);
  redraw();
}
