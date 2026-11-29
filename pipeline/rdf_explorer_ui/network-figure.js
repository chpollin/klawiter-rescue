// The proposal network drawn as one small figure per connected component,
// shared by the dashboard panel (panel-network.js) and netz.html (network.js).
//
// Every figure shows its own proposals: print objects as dots on the left,
// targets as dots on the right (a target is one publication of a Wiki page or
// a whole Wiki page), each proposal as a dashed line between
// them, so a pair reads as a dash, a fan converges, a fork spreads and a
// tangle crosses. The figures stand in a band, one class after the other from
// clean to tangled.
//
// Sizing rule: every print object and every Wiki target takes the same area.
// A figure in the band is one column wide and as tall as its print objects
// plus targets, so the area of a class is its share of all nodes. A component
// above GIANT_NODES nodes is drawn as a disc of the same area per node; it is
// taller than the band and breaks through the band's rules.
const SVG = "http://www.w3.org/2000/svg";
export const GIANT_NODES = 100;
export const CLASSES = [
  { key: "pair", label: "Paare", one: "Paar", def: "ein Druckobjekt, ein Ziel" },
  { key: "fan", label: "Fächer", one: "Fächer", def: "mehrere Druckobjekte, ein Ziel" },
  { key: "fork", label: "Gabeln", one: "Gabel", def: "ein Druckobjekt, mehrere Ziele" },
  { key: "tangle", label: "Knäuel", one: "Knäuel", def: "mehrere Druckobjekte, mehrere Ziele" },
  {
    key: "giant",
    label: "Großkomponente",
    one: "Großkomponente",
    def: "mehr als " + GIANT_NODES + " Druckobjekte und Ziele",
  },
];
export const GIANT = 4;
// Tooltip line naming what a target is, since "Ziel" alone leaves it open.
export const TARGET_RULE = "Ein Ziel ist eine Publikation einer Wiki-Seite oder eine ganze Wiki-Seite";
// Tooltip line for the disc, since its size is the one encoding a reader cannot guess.
export const AREA_RULE = "Jedes Druckobjekt und jedes Ziel nimmt in allen Figuren dieselbe Fläche ein";
// The sides of every figure, said in the tooltips rather than written on the disc.
export const SIDE_RULE = "Druckobjekte links und dunkel, Ziele rechts und violett";
const SHAPE_CLASS = { "one-one": 0, "many-one": 1, "one-many": 2, "many-many": 3 };
const LABEL = 15;
const DISC_GAP = 22;
const CHAR = 6.6;

function el(tag, attrs, parent) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  parent?.append(node);
  return node;
}

const classOf = (component) =>
  component.print.length + component.targets.length > GIANT_NODES ? GIANT : SHAPE_CLASS[component.shape];

// Components with their class, node order and local edges, in drawing order.
export function prepare(data) {
  const targetsOf = new Map();
  const degree = new Map();
  for (const [p, t] of data.edges) {
    if (!targetsOf.has(p)) targetsOf.set(p, []);
    targetsOf.get(p).push(t);
    degree.set(t, (degree.get(t) || 0) + 1);
  }
  const pageTitle = (page) => data.pages[page]?.title ?? "Wiki-Seite " + page;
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
    return {
      index,
      id: c.id,
      cls: classOf(c),
      state: c.state,
      nodes: prints.length + targets.length,
      prints,
      targets,
      edges,
      pages: c.pages,
      name: pageTitle(first) + (rest ? " und " + rest + (rest === 1 ? " weitere Seite" : " weitere Seiten") : ""),
    };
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

export function layout(prep, width, height) {
  const small = prep.order.filter((c) => c.cls !== GIANT);
  const giants = prep.order.filter((c) => c.cls === GIANT);
  const tallest = Math.max(1, ...small.map((c) => c.nodes));
  for (let u = 9; u >= 0.4; u -= 0.05) {
    const geo = geometry(u);
    const discs = giants.map((c) => 2 * Math.sqrt((c.nodes * geo.area) / Math.PI));
    const largest = Math.max(0, ...discs);
    if (largest > height - 2) continue;
    // The band is lower than the disc, so the disc visibly leaves it.
    const band = Math.min(height - 2 * LABEL, largest ? largest * 0.92 : Infinity);
    if (band < tallest * u) continue;
    const packed = pack(small, geo, band);
    const discRoom = discs.reduce((s, d) => s + d + DISC_GAP, 0);
    if (packed.width + discRoom > width) continue;
    const top = (height - band) / 2;
    // The discs follow the band directly, so the two read as one figure.
    let left = packed.width + DISC_GAP;
    const bodies = giants.map((comp, i) => {
      const r = discs[i] / 2;
      const body = { comp, cx: left + r, cy: height / 2, r };
      left += discs[i] + DISC_GAP;
      return body;
    });
    const extent = bodies.length ? left - DISC_GAP : packed.width;
    return { geo, band, top, width, height, extent, ...packed, bodies };
  }
  return null;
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
  for (let i = 0; i < comp.prints.length; i++) prints += dot(left, at(i, comp.prints.length), r);
  let targets = "";
  for (let i = 0; i < comp.targets.length; i++) targets += dot(right, at(i, comp.targets.length), r);
  return { lines, prints, targets };
}

// Print objects on the left half circle, targets on the right, proposals as chords.
function bodyPaths(comp, cx, cy, r) {
  const point = (i, n, side) => {
    const angle = Math.PI / 2 + (side * Math.PI * (i + 0.5)) / n;
    return [cx + r * Math.cos(angle), cy - r * Math.sin(angle)];
  };
  let lines = "";
  for (const [p, t] of comp.edges) {
    const [x1, y1] = point(p, comp.prints.length, 1);
    const [x2, y2] = point(t, comp.targets.length, -1);
    lines += `M${x1.toFixed(1)} ${y1.toFixed(1)}L${x2.toFixed(1)} ${y2.toFixed(1)}`;
  }
  const arc = (side) => {
    const [x1, y1] = [cx, cy - r];
    const [x2, y2] = [cx, cy + r];
    return `M${x1} ${y1}A${r} ${r} 0 0 ${side > 0 ? 0 : 1} ${x2} ${y2}`;
  };
  return { lines, prints: arc(1), targets: arc(-1) };
}

// opts: label, href(comp), open(comp, event) or null, state(comp) -> "on" | "out" | "off",
// current(comp), pressed(comp) (a figure that switches a choice: a button with
// aria-pressed; a modified click still follows its href), chosen(cls),
// toggle(cls), describe(comp), describeClass(cls), tip(target, lines), hideTip().
export function createFigure(container, prep, opts) {
  const svg = el("svg", { class: "network-figure", role: "group", "aria-label": opts.label });
  container.append(svg);
  const glyphs = new Map();
  let classItems = [];
  let glyphOrder = [];
  let focusClass = 0;
  let focusGlyph = 0;
  let lastSize = null;

  function hover(node, lines) {
    node.addEventListener("pointerenter", () => opts.tip(node, lines()));
    node.addEventListener("pointerleave", () => opts.hideTip());
    node.addEventListener("focus", () => opts.tip(node, lines()));
    node.addEventListener("blur", () => opts.hideTip());
  }

  function glyph(comp, parent) {
    const link = el("a", { class: "network-glyph", href: opts.href(comp), tabindex: "-1" }, parent);
    link.setAttribute("aria-label", opts.describe(comp).join(", "));
    hover(link, () => opts.describe(comp));
    if (opts.open)
      link.addEventListener("click", (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;
        event.preventDefault();
        opts.open(comp, link);
      });
    glyphs.set(comp.index, link);
    return link;
  }

  function draw(width, height) {
    if (!width || !height) return;
    lastSize = [width, height];
    const hadFocus = svg.contains(document.activeElement)
      ? document.activeElement.classList.contains("network-glyph")
        ? "glyph"
        : "class"
      : null;
    svg.replaceChildren();
    glyphs.clear();
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    const lay = layout(prep, width, height);
    if (!lay) return;
    const { geo, top, band } = lay;
    const r = Math.max(0.7, Math.min(1.8, geo.u * 0.42));
    const classLayer = el("g", {}, svg);
    for (const y of [top - 0.5, top + band + 0.5])
      el("line", { class: "network-rule", x1: 0, x2: lay.extent, y1: y, y2: y }, svg);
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
      el("path", { class: "network-target", d: paths.targets }, g);
    }
    const bodies = [];
    for (const body of lay.bodies) {
      const g = glyph(body.comp, svg);
      el("circle", { class: "network-body", cx: body.cx, cy: body.cy, r: body.r }, g);
      const paths = bodyPaths(body.comp, body.cx, body.cy, body.r);
      el("path", { class: "network-lines is-dense", d: paths.lines }, g);
      el("path", { class: "network-arc network-print-arc", d: paths.prints }, g);
      el("path", { class: "network-arc network-target-arc", d: paths.targets }, g);
      bodies.push(body);
    }

    // Class labels sit above the band; a label without room moves below it.
    classItems = [];
    let lastEnd = -Infinity;
    for (const start of lay.starts) {
      const item = classButton(start.cls, classLayer);
      el("rect", { class: "network-class-hit", x: start.x - 2, y: top - 1, width: start.end - start.x + 4, height: band + 2 }, item);
      const text = el("text", { class: "network-label", x: start.x }, item);
      text.textContent = CLASSES[start.cls].label;
      const above = start.x >= lastEnd;
      text.setAttribute("y", above ? top - 4 : top + band + 12);
      if (above) lastEnd = start.x + CLASSES[start.cls].label.length * CHAR + 6;
    }
    for (const body of bodies) {
      const item = classButton(GIANT, svg);
      const text = el("text", { class: "network-label network-body-label", x: body.cx, y: body.cy + 4, "text-anchor": "middle" }, item);
      text.textContent = CLASSES[GIANT].label;
    }
    glyphOrder = prep.order.filter((c) => glyphs.has(c.index));
    focusClass = Math.min(focusClass, classItems.length - 1);
    focusGlyph = Math.min(focusGlyph, glyphOrder.length - 1);
    update();
    if (hadFocus === "glyph") glyphs.get(glyphOrder[focusGlyph].index)?.focus();
    else if (hadFocus === "class") classItems[focusClass]?.node.focus();
  }

  function classButton(cls, parent) {
    const node = el("g", { class: "network-class", role: "button", tabindex: "-1" }, parent);
    node.setAttribute("aria-label", CLASSES[cls].label + ", " + CLASSES[cls].def);
    node.addEventListener("click", () => opts.toggle(cls));
    hover(node, () => opts.describeClass(cls));
    const index = classItems.length;
    node.addEventListener("focus", () => (focusClass = index));
    classItems.push({ cls, node });
    return node;
  }

  function update() {
    for (const comp of glyphOrder) {
      const link = glyphs.get(comp.index);
      link.dataset.state = opts.state(comp);
      link.setAttribute("href", opts.href(comp));
      if (opts.current?.(comp)) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
      if (opts.pressed) {
        link.setAttribute("role", "button");
        link.setAttribute("aria-pressed", String(Boolean(opts.pressed(comp))));
      }
      link.setAttribute("tabindex", "-1");
    }
    for (const { cls, node } of classItems) {
      node.setAttribute("aria-pressed", String(Boolean(opts.chosen(cls))));
      node.setAttribute("tabindex", "-1");
    }
    classItems[focusClass]?.node.setAttribute("tabindex", "0");
    if (glyphOrder.length) glyphs.get(glyphOrder[focusGlyph].index).setAttribute("tabindex", "0");
  }

  function moveGlyph(next) {
    focusGlyph = Math.max(0, Math.min(glyphOrder.length - 1, next));
    for (const link of glyphs.values()) link.setAttribute("tabindex", "-1");
    const link = glyphs.get(glyphOrder[focusGlyph].index);
    link.setAttribute("tabindex", "0");
    link.focus();
  }
  function moveClass(next) {
    focusClass = Math.max(0, Math.min(classItems.length - 1, next));
    for (const { node } of classItems) node.setAttribute("tabindex", "-1");
    classItems[focusClass].node.setAttribute("tabindex", "0");
    classItems[focusClass].node.focus();
  }
  const firstOf = (cls) => glyphOrder.findIndex((c) => c.cls === cls);

  svg.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const onGlyph = event.target.classList?.contains("network-glyph");
    const onClass = event.target.classList?.contains("network-class");
    if (onClass && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      opts.toggle(classItems[focusClass].cls);
      return;
    }
    if (onGlyph && event.key === " ") {
      event.preventDefault();
      event.target.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
      return;
    }
    let handled = true;
    if (onClass) {
      if (event.key === "ArrowLeft") moveClass(focusClass - 1);
      else if (event.key === "ArrowRight") moveClass(focusClass + 1);
      else if (event.key === "ArrowDown") moveGlyph(firstOf(classItems[focusClass].cls));
      else handled = false;
    } else if (onGlyph) {
      const cls = glyphOrder[focusGlyph].cls;
      if (event.key === "ArrowRight" || event.key === "ArrowDown") moveGlyph(focusGlyph + 1);
      else if (event.key === "ArrowLeft" || event.key === "ArrowUp") moveGlyph(focusGlyph - 1);
      else if (event.key === "PageDown") {
        const next = glyphOrder.findIndex((c) => c.cls > cls);
        moveGlyph(next < 0 ? glyphOrder.length - 1 : next);
      } else if (event.key === "PageUp") {
        const prev = glyphOrder.findIndex((c) => c.cls === cls);
        moveGlyph(prev === focusGlyph ? firstOf(glyphOrder[Math.max(0, prev - 1)].cls) : prev);
      } else if (event.key === "Home") moveGlyph(0);
      else if (event.key === "End") moveGlyph(glyphOrder.length - 1);
      else if (event.key === "Escape") moveClass(classItems.findIndex((item) => item.cls === cls));
      else handled = false;
    } else handled = false;
    if (handled) event.preventDefault();
  });
  svg.addEventListener("focusin", (event) => {
    if (!event.target.classList?.contains("network-glyph")) return;
    const at = glyphOrder.findIndex((c) => glyphs.get(c.index) === event.target);
    if (at >= 0) focusGlyph = at;
  });

  return {
    svg,
    draw,
    update,
    redraw: () => lastSize && draw(...lastSize),
    glyph: (index) => glyphs.get(index),
  };
}
