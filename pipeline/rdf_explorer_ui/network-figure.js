// The proposal network drawn as one small figure per connected group of
// proposals, shared by the dashboard panel (panel-network.js) and netz.html
// (network.js).
//
// Every small figure shows its own proposals: print objects as dots on the
// left, targets as dots on the right (a target is one publication of a Wiki
// page or a whole Wiki page), each proposal as a dashed line between them, so
// a pair reads as a dash, a fan converges, a fork spreads and a tangle
// crosses. A print object without a read title is a hollow dot. The figures
// stand in a band, one class after the other from clean to tangled.
//
// Sizing rule: every print object and every Wiki target takes the same area.
// A figure in the band is one column wide and as tall as its print objects
// plus targets, so the area of a class is its share of all nodes. A group
// above GIANT_NODES nodes is drawn as a disc of the same area per node. The
// disc is cut into horizontal strips, one per Wiki page, each strip's area in
// proportion to the print objects whose primary page it is (network.json
// print.page), the largest pages on top and named at the side, the rest
// gathered in one strip at the bottom. Hollow rings in a strip are its print
// objects without a read title.
const SVG = "http://www.w3.org/2000/svg";
export const GIANT_NODES = 100;
export const CLASSES = [
  { key: "pair", label: "Paare", one: "Paar", def: "ein Druckobjekt, ein Ziel" },
  { key: "fan", label: "Fächer", one: "Fächer", def: "mehrere Druckobjekte, ein Ziel" },
  { key: "fork", label: "Gabeln", one: "Gabel", def: "ein Druckobjekt, mehrere Ziele" },
  { key: "tangle", label: "Knäuel", one: "Knäuel", def: "mehrere Druckobjekte, mehrere Ziele" },
  {
    key: "giant",
    label: "Große Gruppe",
    one: "große Gruppe",
    def: "mehr als " + GIANT_NODES + " Druckobjekte und Ziele",
  },
];
export const GIANT = 4;
// Tooltip line naming what a target is, since "Ziel" alone leaves it open.
export const TARGET_RULE = "Ein Ziel ist eine Publikation einer Wiki-Seite oder eine ganze Wiki-Seite";
// Tooltip line for the disc, since its size is the one encoding a reader cannot guess.
export const AREA_RULE = "Jedes Druckobjekt und jedes Ziel nimmt in allen Figuren dieselbe Fläche ein";
// Tooltip line for a strip of the disc, since a print object can be proposed for several pages.
export const STRIP_RULE =
  "Jedes Druckobjekt zählt bei einer Seite, der mit den meisten Druckobjekten unter seinen Zielen";
// The sides of every figure, said in the tooltips rather than written on the disc.
export const SIDE_RULE = "Druckobjekte links und dunkel, Ziele rechts und violett, hohl: ohne gelesenen Titel";
const SHAPE_CLASS = { "one-one": 0, "many-one": 1, "one-many": 2, "many-many": 3 };

// One icon family for the proposal pages, drawn in a 20 x 14 box: a dark dot
// is a print object, a violet dot a target, a dashed line a proposal, an
// outlined sheet a Wiki page. The class icons repeat the shape of their
// figures, so an icon reads as the figures it labels. Static markup only.
const P = (x, y) => `<circle class="i-print" cx="${x}" cy="${y}" r="2.1"/>`;
const T = (x, y) => `<circle class="i-target" cx="${x}" cy="${y}" r="2.1"/>`;
const L = (...xy) => `<path class="i-line" d="${xy.map((v, i) => (i % 4 === 0 ? "M" : i % 4 === 2 ? "L" : "") + v).join(" ")}"/>`;
const SHEET = (x, y, w, h) => `<rect class="i-page" x="${x}" y="${y}" width="${w}" height="${h}" rx="0.8"/>`;
export const ICONS = {
  pair: L(4, 7, 16, 7) + P(4, 7) + T(16, 7),
  fan: L(4, 3, 16, 7, 4, 11, 16, 7) + P(4, 3) + P(4, 11) + T(16, 7),
  fork: L(4, 7, 16, 3, 4, 7, 16, 11) + P(4, 7) + T(16, 3) + T(16, 11),
  tangle: L(4, 3, 16, 3, 4, 3, 16, 11, 4, 11, 16, 3, 4, 11, 16, 11) + P(4, 3) + P(4, 11) + T(16, 3) + T(16, 11),
  giant:
    '<circle class="i-disc" cx="10" cy="7" r="6"/><path class="i-strip" d="M4.6 4.5H15.4M4 7.5H16M4.8 10.2H15.2"/>',
  open: '<circle class="i-open" cx="10" cy="7" r="3"/>',
  bridge: L(4, 7, 14, 3.5, 4, 7, 14, 10.5) + SHEET(12.5, 0.8, 6, 5.2) + SHEET(12.5, 8, 6, 5.2) + P(4, 7),
  whole: L(4, 7, 11.5, 7) + '<rect class="i-page is-whole" x="11.5" y="1.5" width="7" height="11" rx="0.8"/>' + P(4, 7),
  editions: L(4, 7, 15, 4.3, 4, 7, 15, 9.7) + SHEET(11.5, 0.8, 7, 12.4) + P(4, 7) + T(15, 4.3) + T(15, 9.7),
  page: SHEET(5.5, 1, 9, 12) + '<path class="i-rule" d="M7.5 4.5H12.5M7.5 7H12.5"/>' + T(10, 10.2),
  expand: '<path class="i-stroke" d="M10 3V11M6 7H14"/>',
  collapse: '<path class="i-stroke" d="M6 7H14"/>',
  close: '<path class="i-stroke" d="M6 3L14 11M14 3L6 11"/>',
  elsewhere: '<path class="i-stroke" d="M4 7H15M11.5 3.5L15 7L11.5 10.5"/>',
  none: '<circle class="i-none" cx="10" cy="7" r="3.2"/>',
};
// An icon as an inline SVG element, hidden from assistive technology: its
// name lies on the element that carries it.
export function iconSvg(name) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 20 14");
  svg.setAttribute("class", "net-icon-svg");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = ICONS[name];
  return svg;
}
const ICON_W = 20;
const ICON_H = 14;
const LABEL = 15;
const DISC_GAP = 22;
const CHAR = 6.6;
const LINE = 13;

function el(tag, attrs, parent) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  parent?.append(node);
  return node;
}

const classOf = (component) =>
  component.print.length + component.targets.length > GIANT_NODES ? GIANT : SHAPE_CLASS[component.shape];

// A page title short enough for a strip label: without the "(VIST)" mark and,
// where the title has a subtitle after ". " or ": ", the main title alone.
export function shortTitle(title) {
  const plain = title.replace(/\s*\(VIST\)$/, "");
  const head = plain.split(/\. |: /)[0];
  return head.length >= 10 && head !== "Stefan Zweig" ? head : plain;
}
const clip = (text, chars) => (text.length > chars ? text.slice(0, Math.max(1, chars - 1)).trimEnd() + "…" : text);

// Groups with their class, node order, local edges and, for the large group,
// its strips by primary page, in drawing order.
export function prepare(data) {
  const targetsOf = new Map();
  const degree = new Map();
  for (const [p, t] of data.edges) {
    if (!targetsOf.has(p)) targetsOf.set(p, []);
    targetsOf.get(p).push(t);
    degree.set(t, (degree.get(t) || 0) + 1);
  }
  const pageTitle = (page) => data.pages[page]?.title ?? "Wiki-Seite " + page;
  const untitled = (p) => !data.print.title[p];
  const comps = data.components.map((c, index) => {
    // Targets by page, print objects by the mean place of their targets, which keeps lines short.
    const targets = [...c.targets].sort((a, b) => data.targets.page[a] - data.targets.page[b] || a - b);
    const rank = new Map(targets.map((t, i) => [t, i]));
    const mean = new Map(
      c.print.map((p) => {
        const ts = targetsOf.get(p) || [];
        return [p, ts.reduce((s, t) => s + rank.get(t), 0) / (ts.length || 1)];
      }),
    );
    const prints = [...c.print].sort((a, b) => mean.get(a) - mean.get(b) || a - b);
    const edges = [];
    prints.forEach((p, i) => {
      for (const t of targetsOf.get(p) || []) edges.push([i, rank.get(t)]);
    });
    const weight = new Map();
    for (const t of c.targets) {
      const page = data.targets.page[t];
      weight.set(page, (weight.get(page) || 0) + (degree.get(t) || 0));
    }
    const [first] = [...weight].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0];
    const rest = c.pages.length - 1;
    const comp = {
      index,
      id: c.id,
      cls: classOf(c),
      state: c.state,
      nodes: prints.length + targets.length,
      prints,
      targets,
      edges,
      pages: c.pages,
      open: new Set(prints.flatMap((p, i) => (untitled(p) ? [i] : []))),
      name: pageTitle(first) + (rest ? " und " + rest + (rest === 1 ? " weitere Seite" : " weitere Seiten") : ""),
    };
    if (comp.cls === GIANT) {
      const byPage = new Map();
      for (const p of c.print) {
        const page = data.print.page[p];
        if (!byPage.has(page)) byPage.set(page, { page, count: 0, untitled: 0 });
        const strip = byPage.get(page);
        strip.count++;
        if (untitled(p)) strip.untitled++;
      }
      comp.strips = [...byPage.values()]
        .sort((a, b) => b.count - a.count || a.page - b.page)
        .map((strip) => ({ ...strip, title: pageTitle(strip.page) }));
    }
    return comp;
  });
  const order = [...comps].sort((a, b) => a.cls - b.cls || a.nodes - b.nodes || a.index - b.index);
  return { comps, order };
}

function geometry(u) {
  const width = 2.4 * u + 5;
  const gap = 0.6 * u + 1.5;
  return { u, width, gap, area: (width + gap) * u };
}

// Columns of one class each, filled top to bottom; a class starts a new column.
function pack(small, geo, band) {
  const tiles = new Map();
  const starts = [];
  let x = 0;
  let cls = -1;
  let y = 0;
  for (const comp of small) {
    const h = comp.nodes * geo.u;
    if (comp.cls !== cls) {
      if (cls >= 0) x += geo.width + geo.gap + Math.max(geo.width, 8);
      cls = comp.cls;
      y = 0;
      starts.push({ cls, x, end: x + geo.width });
    } else if (y + h > band + 0.01) {
      x += geo.width + geo.gap;
      y = 0;
    }
    tiles.set(comp.index, { x, y, h });
    starts.at(-1).end = x + geo.width;
    y += h;
  }
  return { tiles, starts, width: small.length ? x + geo.width : 0 };
}

// The band fills the height under the label row; the largest node size wins
// at which band, discs and the room for the strip labels fit: a column of
// labelWidth beside each disc, or `below` label rows under it with a bracket
// of leaders at its right, which costs no width a panel cannot spare.
export function layout(prep, width, height, labelWidth = 0, below = 0, extraTop = 0) {
  const small = prep.order.filter((c) => c.cls !== GIANT);
  const giants = prep.order.filter((c) => c.cls === GIANT);
  const tallest = Math.max(1, ...small.map((c) => c.nodes));
  const top = LABEL + 2 + extraTop;
  const band = height - top - 2;
  for (let u = 9; u >= 0.4; u -= 0.05) {
    const geo = geometry(u);
    const discs = giants.map((c) => 2 * Math.sqrt((c.nodes * geo.area) / Math.PI));
    if (Math.max(0, ...discs) > band - (below ? below * LINE + 4 : 0)) continue;
    if (band < tallest * u) continue;
    const packed = pack(small, geo, band);
    const side = labelWidth + (below ? 4 + 3 * below : 0);
    const discRoom = discs.reduce((s, d) => s + d + DISC_GAP + side, 0);
    if (packed.width + discRoom > width) continue;
    let left = packed.width + DISC_GAP;
    const bodies = giants.map((comp, i) => {
      const r = discs[i] / 2;
      const body = { comp, cx: left + r, cy: top + r, r };
      left += discs[i] + side + DISC_GAP;
      return body;
    });
    const extent = bodies.length ? left - DISC_GAP - side : packed.width;
    return { geo, band, top, width, height, extent, ...packed, bodies };
  }
  return null;
}

// Area of the cap of a circle of radius r cut at depth h from its top.
const cap = (r, h) => r * r * Math.acos((r - h) / r) - (r - h) * Math.sqrt(Math.max(0, 2 * r * h - h * h));

// Depths from the disc top at which the cumulative shares are reached.
function stripBounds(r, shares) {
  const whole = Math.PI * r * r;
  let sum = 0;
  return shares.map((share) => {
    sum += share;
    const goal = Math.min(1, sum) * whole;
    let lo = 0;
    let hi = 2 * r;
    for (let i = 0; i < 40; i++) {
      const mid = (lo + hi) / 2;
      if (cap(r, mid) < goal) lo = mid;
      else hi = mid;
    }
    return hi;
  });
}

const dot = (x, y, r) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;

function glyphPaths(comp, x, y, w, h, r) {
  const at = (i, n) => y + (h * (i + 0.5)) / n;
  const left = x + r + 0.5;
  const right = x + w - r - 0.5;
  let lines = "";
  for (const [p, t] of comp.edges)
    lines += `M${left} ${at(p, comp.prints.length)}L${right} ${at(t, comp.targets.length)}`;
  let prints = "";
  let open = "";
  for (let i = 0; i < comp.prints.length; i++) {
    if (comp.open.has(i)) open += dot(left, at(i, comp.prints.length), r);
    else prints += dot(left, at(i, comp.prints.length), r);
  }
  let targets = "";
  for (let i = 0; i < comp.targets.length; i++) targets += dot(right, at(i, comp.targets.length), r);
  return { lines, prints, open, targets };
}

let clipCount = 0;

// opts: label, href(comp), open(comp, event) or null, state(comp) -> "on" | "out" | "off",
// current(comp), pressed(comp) (a figure that switches a choice: a button with
// aria-pressed; a modified click still follows its href), chosen(classes),
// toggle(classes), describe(comp), describeClass(classes), tip(target, lines), hideTip().
// groups: the class labels as [{ label, classes, icon }], one per class by default;
// icons: true draws each default class label as its icon from ICONS instead of its word.
// captions: { class index: word } names a part in a row above the icon of its first class where room allows.
// strips: { shown, names(width), counts, restLabel, below, labelWidth(width), href(comp, strip), open(comp, strip, link),
// current(comp, strip), describe(comp, strip), share(comp, strip) } for the strips of the large group,
// share giving the part of a strip to fill (0 to 1) or null; strip.ids lists the pages of the rest strip.
// The largest `shown` pages get a strip each and the first `names` of them a
// label; strip.page is null for the strip of the remaining pages.
export function createFigure(container, prep, opts) {
  const svg = el("svg", { class: "network-figure", role: "group", "aria-label": opts.label });
  container.append(svg);
  const groups =
    opts.groups ?? CLASSES.map((cls, index) => ({ label: cls.label, classes: [index], icon: opts.icons ? cls.key : null }));
  const groupOf = (cls) => groups.findIndex((g) => g.classes.includes(cls));
  const strips = opts.strips;
  const glyphs = new Map();
  // Focus order: every figure, then the strips of each disc; one item per tab stop.
  let items = [];
  let classItems = [];
  let focusClass = 0;
  let focusItem = 0;
  let lastSize = null;
  let labelWidth = 0;
  let names = 0;

  // Focus given back after a redraw opens no tooltip; the reader did not move.
  let restoring = false;
  function hover(node, lines) {
    node.addEventListener("pointerenter", () => opts.tip(node, lines()));
    node.addEventListener("pointerleave", () => opts.hideTip());
    node.addEventListener("focus", () => restoring || opts.tip(node, lines()));
    node.addEventListener("blur", () => opts.hideTip());
  }
  function follow(link, action) {
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;
      event.preventDefault();
      action();
    });
  }

  function glyph(comp, parent) {
    const link = el("a", { class: "network-glyph", href: opts.href(comp), tabindex: "-1" }, parent);
    link.setAttribute("aria-label", opts.describe(comp).join(", "));
    hover(link, () => opts.describe(comp));
    if (opts.open) follow(link, () => opts.open(comp, link));
    glyphs.set(comp.index, link);
    items.push({ comp, link, cls: comp.cls });
    return link;
  }

  // The disc: strips by primary page, hollow rings for untitled print objects,
  // the named strips labelled at the side with a short leader.
  function disc(body, labels) {
    const { comp, cx, cy, r } = body;
    const id = "network-clip-" + ++clipCount;
    const clipPath = el("clipPath", { id }, el("defs", {}, svg));
    el("circle", { cx, cy, r }, clipPath);
    const total = comp.prints.length;
    const named = comp.strips.slice(0, strips.shown);
    const rest = comp.strips.slice(named.length);
    const parts = [...named];
    if (rest.length)
      parts.push({
        page: null,
        count: rest.reduce((s, x) => s + x.count, 0),
        untitled: rest.reduce((s, x) => s + x.untitled, 0),
        pages: rest.length,
        ids: rest.map((x) => x.page),
        title: "übrige " + rest.length + " Wiki-Seiten",
        short: "übrige " + rest.length + " Seiten",
      });
    const bounds = stripBounds(r, parts.map((part) => part.count / total));
    const whole = glyph(comp, svg);
    el("circle", { class: "network-body", cx, cy, r }, whole);
    const field = el("g", { "clip-path": `url(#${id})` }, svg);
    const ring = Math.max(1.2, Math.min(2.4, r / 70));
    let y0 = cy - r;
    const placed = [];
    parts.forEach((part, i) => {
      const y1 = cy - r + bounds[i];
      const link = el("a", { class: "network-strip" + (part.page === null ? " is-rest" : ""), href: strips.href(comp, part), tabindex: "-1" }, field);
      el("rect", { class: "network-strip-fill", x: cx - r, y: y0, width: 2 * r, height: Math.max(0.5, y1 - y0) }, link);
      const lines = () => strips.describe(comp, part);
      link.setAttribute("aria-label", lines().join(", "));
      hover(link, lines);
      follow(link, () => strips.open(comp, part, link));
      const mid = (y0 + y1) / 2;
      const half = Math.sqrt(Math.max(0, r * r - (mid - cy) ** 2));
      // A share of the strip, filled from its left rim at the strip's middle
      // chord, set by strips.share in update(); empty while no share is asked.
      const mark = strips.share
        ? el("rect", { class: "network-strip-mark", x: cx - half, y: y0, width: 0, height: Math.max(0.5, y1 - y0) }, link)
        : null;
      items.push({ comp, link, cls: comp.cls, part, mark, chord: 2 * half });
      // Rings along the strip's middle, from its left edge, as many as fit.
      if (part.untitled && y1 - y0 >= 2 * ring + 1) {
        let d = "";
        const step = 2 * ring + 1.5;
        const n = Math.min(part.untitled, Math.floor((2 * half - 6) / step));
        for (let k = 0; k < n; k++) d += dot(cx - half + 4 + ring + k * step, mid, ring);
        el("path", { class: "network-open", d }, link);
      }
      if (part.page !== null || strips.restLabel) placed.push({ part, mid, edge: cx + half });
      y0 = y1;
    });
    el("circle", { class: "network-body-line", cx, cy, r }, svg);
    const label = (item, x, y, chars, anchor) => {
      const text = el("text", { class: "network-label network-strip-label", x, y, "text-anchor": anchor }, labels);
      const count = strips.counts ? " " + item.part.count : "";
      const name = item.part.page === null ? item.part.short : shortTitle(item.part.title);
      text.textContent = clip(name, chars - count.length) + count;
    };
    // Below the disc: one row per named strip, right-aligned under it, each
    // reached by a leader that runs down outside the rim. The top strip takes
    // the outer leader and the lowest row, so no two leaders cross.
    if (strips.below) {
      placed.slice(0, names).forEach((item, k) => {
        const y = cy + r + LINE * (names - k) + 1;
        const bend = cx + r + 4 + 3 * (names - k);
        el("path", { class: "network-leader", d: `M${item.edge} ${item.mid}H${bend}V${y - 4}H${cx + r + 1}` }, labels);
        label(item, cx + r - 1, y, Math.floor((2 * r) / CHAR), "end");
      });
      return;
    }
    // Beside the disc: labels at the strip middles, pushed apart to one line each.
    const x = cx + r + 8;
    const chars = Math.floor((labelWidth - 10) / CHAR);
    let floor = -Infinity;
    const shownLabels = labelWidth ? placed.slice(0, names).concat(placed.filter((item) => item.part.page === null)) : [];
    for (const item of shownLabels) {
      const y = Math.max(item.mid, floor + LINE);
      if (y > cy + r + LINE) break;
      floor = y;
      el("path", { class: "network-leader", d: `M${item.edge} ${item.mid}L${x - 2} ${y - 4}` }, labels);
      label(item, x, y, chars, "start");
    }
  }

  function draw(width, height) {
    if (!width || !height) return;
    lastSize = [width, height];
    const hadFocus = svg.contains(document.activeElement)
      ? document.activeElement.closest(".network-class")
        ? "class"
        : "item"
      : null;
    svg.replaceChildren();
    glyphs.clear();
    items = [];
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    labelWidth = strips && !strips.below ? strips.labelWidth(width) : 0;
    names = strips ? strips.names(width) : 0;
    // Without room for the strip labels the disc goes unlabelled rather than undrawn.
    const captionRow = opts.captions ? LINE : 0;
    let lay = layout(prep, width, height, labelWidth, strips?.below ? names : 0, captionRow);
    if (!lay && (labelWidth || names)) {
      labelWidth = 0;
      names = 0;
      lay = layout(prep, width, height, 0, 0, captionRow);
    }
    if (!lay) return;
    const { geo, top, band } = lay;
    const r = Math.max(0.7, Math.min(1.8, geo.u * 0.42));
    const classLayer = el("g", {}, svg);
    // lay.width is the width of the packed band; the rules frame the band only.
    for (const y of [top - 0.5, top + band + 0.5])
      el("line", { class: "network-rule", x1: 0, x2: lay.width, y1: y, y2: y }, svg);
    const field = el("g", {}, svg);
    for (const comp of prep.order) {
      const tile = lay.tiles.get(comp.index);
      if (!tile) continue;
      const g = glyph(comp, field);
      const x = tile.x;
      const y = top + tile.y;
      const h = Math.max(1, tile.h - Math.min(1, geo.u * 0.4));
      el("rect", { class: "network-hit", x, y, width: geo.width, height: tile.h }, g);
      const paths = glyphPaths(comp, x, y, geo.width, h, r);
      el("path", { class: "network-lines", d: paths.lines }, g);
      el("path", { class: "network-print", d: paths.prints }, g);
      if (paths.open) el("path", { class: "network-open", d: paths.open }, g);
      el("path", { class: "network-target", d: paths.targets }, g);
    }
    const labels = el("g", { "aria-hidden": "true" }, svg);
    for (const body of lay.bodies) disc(body, labels);

    // One label per class group above the band, or above the disc for the large group.
    classItems = [];
    const spans = new Map();
    for (const start of lay.starts) {
      const index = groupOf(start.cls);
      const span = spans.get(index);
      if (span) span.end = start.end;
      else spans.set(index, { index, x: start.x, end: start.end, y: top, h: band });
    }
    for (const body of lay.bodies)
      spans.set(groupOf(GIANT), { index: groupOf(GIANT), x: body.cx - body.r, end: body.cx + body.r, y: body.cy - body.r, h: 0 });
    let lastEnd = -Infinity;
    const sorted = [...spans.values()].sort((a, b) => a.x - b.x);
    const captions = el("g", { class: "network-captions", "aria-hidden": "true" }, svg);
    sorted.forEach((span, k) => {
      const item = classButton(span.index, classLayer);
      if (span.h) el("rect", { class: "network-class-hit", x: span.x - 2, y: span.y - 1, width: span.end - span.x + 4, height: span.h + 2 }, item);
      const x = Math.max(span.x, lastEnd);
      const icon = groups[span.index].icon;
      if (icon) {
        // The icon replaces the word; its name stays in aria-label and the tooltip.
        // A transparent backing makes the whole icon box a click target.
        el("rect", { class: "network-icon-hit", x: x - 2, y: top - ICON_H - 4, width: ICON_W + 4, height: ICON_H + 4 }, item);
        const box = el("svg", { class: "network-class-icon", x, y: top - ICON_H - 3, width: ICON_W, height: ICON_H, viewBox: "0 0 20 14" }, item);
        box.innerHTML = ICONS[icon];
        el("rect", { class: "network-class-mark", x: x - 1, y: top - 3, width: ICON_W + 2, height: 2.5 }, item);
        lastEnd = x + ICON_W + 8;
        // A part name in its own row above the first icon of its part, where it
        // fits before the next part's name.
        const caption = opts.captions?.[groups[span.index].classes[0]];
        const next = sorted.slice(k + 1).find((other) => opts.captions[groups[other.index].classes[0]]);
        if (caption && caption.length * CHAR <= (next?.x ?? width) - x) {
          const text = el("text", { class: "network-caption", x, y: top - ICON_H - 6 }, captions);
          text.textContent = caption;
        }
      } else {
        const text = el("text", { class: "network-label", x, y: top - 4 }, item);
        text.textContent = groups[span.index].label;
        lastEnd = x + groups[span.index].label.length * CHAR + 6;
      }
    });
    focusClass = Math.min(focusClass, classItems.length - 1);
    focusItem = Math.min(focusItem, items.length - 1);
    update();
    restoring = true;
    if (hadFocus === "item") items[focusItem]?.link.focus();
    else if (hadFocus === "class") classItems[focusClass]?.node.focus();
    restoring = false;
  }

  function classButton(index, parent) {
    const { label, classes } = groups[index];
    const node = el("g", { class: "network-class", role: "button", tabindex: "-1" }, parent);
    node.setAttribute("aria-label", label + ", " + classes.map((cls) => CLASSES[cls].def).join(" oder "));
    node.addEventListener("click", () => opts.toggle(classes));
    hover(node, () => opts.describeClass(classes));
    const at = classItems.length;
    node.addEventListener("focus", () => (focusClass = at));
    classItems.push({ classes, node });
    return node;
  }

  function update() {
    for (const { comp, link, part, mark, chord } of items) {
      if (mark) mark.setAttribute("width", Math.max(0, (strips.share(comp, part) ?? 0) * chord));
      link.dataset.state = opts.state(comp);
      link.setAttribute("href", part ? strips.href(comp, part) : opts.href(comp));
      const current = part ? strips.current?.(comp, part) : opts.current?.(comp);
      if (current) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
      if (opts.pressed) {
        link.setAttribute("role", "button");
        link.setAttribute("aria-pressed", String(Boolean(opts.pressed(comp))));
      }
      link.setAttribute("tabindex", "-1");
    }
    for (const { classes, node } of classItems) {
      node.setAttribute("aria-pressed", String(Boolean(opts.chosen(classes))));
      node.setAttribute("tabindex", "-1");
    }
    classItems[focusClass]?.node.setAttribute("tabindex", "0");
    items[focusItem]?.link.setAttribute("tabindex", "0");
  }

  function moveItem(next) {
    focusItem = Math.max(0, Math.min(items.length - 1, next));
    for (const { link } of items) link.setAttribute("tabindex", "-1");
    items[focusItem].link.setAttribute("tabindex", "0");
    items[focusItem].link.focus();
  }
  function moveClass(next) {
    focusClass = Math.max(0, Math.min(classItems.length - 1, next));
    for (const { node } of classItems) node.setAttribute("tabindex", "-1");
    classItems[focusClass].node.setAttribute("tabindex", "0");
    classItems[focusClass].node.focus();
  }
  const firstOf = (classes) => items.findIndex((item) => classes.includes(item.cls));
  const isItem = (target) => target.classList?.contains("network-glyph") || target.classList?.contains("network-strip");

  svg.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const onItem = isItem(event.target);
    const onClass = event.target.classList?.contains("network-class");
    if (onClass && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      opts.toggle(classItems[focusClass].classes);
      return;
    }
    if (onItem && event.key === " ") {
      event.preventDefault();
      event.target.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
      return;
    }
    let handled = true;
    if (onClass) {
      if (event.key === "ArrowLeft") moveClass(focusClass - 1);
      else if (event.key === "ArrowRight") moveClass(focusClass + 1);
      else if (event.key === "ArrowDown") moveItem(firstOf(classItems[focusClass].classes));
      else handled = false;
    } else if (onItem) {
      const cls = items[focusItem].cls;
      if (event.key === "ArrowRight" || event.key === "ArrowDown") moveItem(focusItem + 1);
      else if (event.key === "ArrowLeft" || event.key === "ArrowUp") moveItem(focusItem - 1);
      else if (event.key === "PageDown") {
        const next = items.findIndex((item) => item.cls > cls);
        moveItem(next < 0 ? items.length - 1 : next);
      } else if (event.key === "PageUp") {
        const prev = items.findIndex((item) => item.cls === cls);
        moveItem(prev === focusItem ? firstOf([items[Math.max(0, prev - 1)].cls]) : prev);
      } else if (event.key === "Home") moveItem(0);
      else if (event.key === "End") moveItem(items.length - 1);
      else if (event.key === "Escape") moveClass(classItems.findIndex((item) => item.classes.includes(cls)));
      else handled = false;
    } else handled = false;
    if (handled) event.preventDefault();
  });
  svg.addEventListener("focusin", (event) => {
    if (!isItem(event.target)) return;
    const at = items.findIndex((item) => item.link === event.target);
    if (at >= 0) focusItem = at;
  });

  return {
    svg,
    draw,
    update,
    redraw: () => lastSize && draw(...lastSize),
    glyph: (index) => glyphs.get(index),
  };
}
