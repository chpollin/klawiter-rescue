// Exact field patterns drawn as an UpSet figure (Lex et al. 2014): one bar per
// pattern of occupied fields and one row of dots per field, a filled dot where
// the pattern holds the field. The patterns partition their units, the empty
// pattern included, so every unit stands under exactly one bar. Numbers appear
// on hover and focus only; the caller states the one total at rest. A wide
// region draws the patterns as columns, a narrow one as rows, so neither scrolls
// sideways. Kombinationen and Quellen of felder.html share this drawing.
import { count, percent } from "./fields.js";
import { ROLES } from "./unit-model.js";

const NS = "http://www.w3.org/2000/svg";
export const NARROW = 560;

export function svg(tag, attrs = {}, parent) {
  const el = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  parent?.append(el);
  return el;
}

// Keyboard and pointer access for the marks of one figure: one tab stop, the
// arrow keys move between marks in drawing order, focus and hover show the
// numbers, Enter and Space act like a click.
export function marks(host, page) {
  const items = [...host.querySelectorAll("[data-mark]")];
  const active = Math.max(0, items.findIndex((el) => el.dataset.active === "true"));
  items.forEach((el, index) => {
    el.setAttribute("tabindex", index === active ? "0" : "-1");
    const lines = () => el.dataset.tip.split("\n");
    el.addEventListener("pointerenter", () => page.showTip(el, lines()));
    el.addEventListener("pointerleave", () => page.hideTip());
    el.addEventListener("focus", () => page.showTip(el, lines()));
    el.addEventListener("blur", () => page.hideTip());
    el.addEventListener("keydown", (event) => {
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
      let next = null;
      if (step) next = items[index + step];
      else if (event.key === "Home") next = items[0];
      else if (event.key === "End") next = items.at(-1);
      else if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        el.dispatchEvent(new MouseEvent("click", { bubbles: true }));
        return;
      } else return;
      event.preventDefault();
      if (!next) return;
      el.setAttribute("tabindex", "-1");
      next.setAttribute("tabindex", "0");
      next.focus();
    });
  });
}

// fields: labels in row order; patterns: [{ mask, n }] sorted for drawing;
// has(mask, i): whether the pattern holds field i; total: the denominator of
// the shares; unit(n): "12 Wiki-Seiten"; highlight: index of the chosen field
// or -1; barsH: the height of the bars as columns; rows: draw rows at any width,
// which suits a few patterns under a wide figure.
export function drawPatterns(host, page, { fields, patterns, has, total, unit, highlight, barsH = 170, rows = false }) {
  host.replaceChildren();
  const width = Math.floor(host.parentElement.clientWidth);
  const narrow = rows || width < NARROW;
  const max = Math.max(1, ...patterns.map((p) => p.n));
  const tipOf = ({ mask, n }) => {
    const held = fields.filter((_, i) => has(mask, i));
    return [
      held.length ? held.join(", ") + " belegt" : "Kein Feld belegt",
      unit(n) + ", " + percent.format(n / total) + " von " + count.format(total),
    ].join("\n");
  };
  const fill = ({ mask }) =>
    !mask ? ROLES.gap : highlight >= 0 && has(mask, highlight) ? ROLES.accent : ROLES.bar;

  if (narrow) {
    // Rows: dots in field columns on the left, the bar to the right.
    const col = 22;
    const head = 66;
    const row = 18;
    const dotsW = fields.length * col;
    const barX = dotsW + 10;
    const barW = Math.max(40, width - barX - 2);
    const height = head + patterns.length * row + 4;
    host.setAttribute("viewBox", `0 0 ${width} ${height}`);
    host.setAttribute("height", height);
    if (highlight >= 0)
      svg("rect", { x: highlight * col, y: 0, width: col, height, class: "fp-band" }, host);
    fields.forEach((label, i) => {
      const x = i * col + col / 2;
      svg(
        "text",
        { x, y: head - 6, transform: `rotate(-55 ${x} ${head - 6})`, class: i === highlight ? "fp-label is-on" : "fp-label" },
        host,
      ).textContent = label;
    });
    key(host, width - 106, 14);
    patterns.forEach((pattern, r) => {
      const y = head + r * row;
      const g = mark(host, pattern, tipOf(pattern));
      svg("rect", { x: 0, y, width, height: row, class: "fp-hit" }, g);
      dots(g, fields, pattern.mask, has, (i) => [i * col + col / 2, y + row / 2], "h");
      svg(
        "rect",
        { x: barX, y: y + 3, width: Math.max(2, (barW * pattern.n) / max), height: row - 6, fill: fill(pattern), class: pattern.mask ? "" : "fp-empty" },
        g,
      );
    });
  } else {
    // Columns: bars above, the dot matrix below, field names on the left.
    const labelW = 104;
    const colW = Math.min(36, (width - labelW) / Math.max(1, patterns.length));
    const row = 22;
    const top = barsH + 10;
    const height = top + fields.length * row + 4;
    host.setAttribute("viewBox", `0 0 ${width} ${height}`);
    host.setAttribute("height", height);
    if (highlight >= 0)
      svg("rect", { x: 0, y: top + highlight * row, width: labelW + colW * patterns.length, height: row, class: "fp-band" }, host);
    fields.forEach((label, i) => {
      svg(
        "text",
        { x: labelW - 10, y: top + i * row + row / 2, dy: "0.35em", "text-anchor": "end", class: i === highlight ? "fp-label is-on" : "fp-label" },
        host,
      ).textContent = label;
    });
    key(host, 0, barsH - 20);
    patterns.forEach((pattern, c) => {
      const x = labelW + c * colW;
      const g = mark(host, pattern, tipOf(pattern));
      svg("rect", { x, y: 0, width: colW, height, class: "fp-hit" }, g);
      const h = Math.max(2, (barsH * pattern.n) / max);
      svg(
        "rect",
        { x: x + colW * 0.16, y: barsH - h, width: colW * 0.68, height: h, fill: fill(pattern), class: pattern.mask ? "" : "fp-empty" },
        g,
      );
      dots(g, fields, pattern.mask, has, (i) => [x + colW / 2, top + i * row + row / 2], "v");
    });
  }
  marks(host, page);
}

function mark(host, { mask, n }, tip) {
  return svg(
    "g",
    { class: "fp-pattern", role: "listitem", "data-mark": "", "data-tip": tip, "data-mask": mask, "data-n": n, "aria-label": tip.replace("\n", ": ") },
    host,
  );
}

function dots(g, fields, mask, has, at, direction) {
  const held = fields.map((_, i) => has(mask, i));
  const first = held.indexOf(true);
  const last = held.lastIndexOf(true);
  if (first >= 0 && last > first) {
    const [x1, y1] = at(first);
    const [x2, y2] = at(last);
    svg("line", { x1, y1, x2, y2, class: "fp-link " + direction }, g);
  }
  fields.forEach((_, i) => {
    const [cx, cy] = at(i);
    svg("circle", { cx, cy, r: held[i] ? 4.5 : 3.5, class: held[i] ? "fp-dot is-held" : "fp-dot" }, g);
  });
}

// The key to the dots sits in the figure's free corner.
function key(host, x, y) {
  const g = svg("g", { class: "fp-key", "aria-hidden": "true" }, host);
  svg("circle", { cx: x + 5, cy: y + 15, r: 4.5, class: "fp-dot is-held" }, g);
  svg("text", { x: x + 14, y: y + 15, dy: "0.35em" }, g).textContent = "belegt";
  svg("circle", { cx: x + 68, cy: y + 15, r: 3.5, class: "fp-dot" }, g);
  svg("text", { x: x + 77, y: y + 15, dy: "0.35em" }, g).textContent = "leer";
}
