// Holdings page (bestand.html): one cell per Wiki page and print object, the
// filter column of the dashboard beside it, and under the map the unit detail
// and the list of the selection. The selection core (units.js) holds every
// criterion and the filter column (filter-column.js) switches them, as on the
// dashboard, so an address with `k=` gives the same selection on both pages.
//
// The map zooms in three levels, which is navigation and sets no criterion:
//   0  the whole stock, one block per source, sections inside it;
//   1  one source, each section a labelled run of larger cells;
//   2  one section in pages of PAGE entries, each cell large enough to carry
//      its address and short title (a print object) or its title (a Wiki
//      page), in the order of the source. Only here does a cell open the unit.
// A level between source and page would show the same texture in larger
// cells; the larger sections hold thousands of entries and need pages anyway,
// so a click on a cell at level 1 opens the page that holds it.
//
// Page view states stand in the URL through the core: zoom ("1", "1.F",
// "1.F.3": source index, section, page from 1), farbe (the colouring
// dimension, "feld" for the field of the filter column), ordnung, auswahl and
// sortierung. A change of zoom pushes a history entry, so the browser's back
// button walks back through the zoom; every other state replaces the entry.
// A dragged rectangle narrows the selection through core.restrict and stays
// out of the URL, because it depends on the layout.
import { loadCore } from "./units.js";
import { mountFilterColumn } from "./filter-column.js";
import { createUnitDetail } from "./unit-detail.js";
import { count, fold, KINDS, node, SECTIONS, SOURCES } from "./unit-model.js";
import { loadWorks, plural, strip } from "./works-timeline.js";

const $ = (id) => document.getElementById(id);
const COLORS = ["quelle", "abgleich", "zeit", "typ", "feld", "text"];
const GROUPS = ["quelle", "abgleich", "zeit", "typ", "seite", "feld", "text", "teil"];
const SORTS = {
  "": "Ordnung der Karte",
  publikationen: "Nach Publikationen",
  spanne: "Nach Zeitspanne",
};
const LISTED = 12;
const PAGE = 60;
const FONT = '"Source Sans 3", "Segoe UI", sans-serif';

main();

async function main() {
  let core;
  try {
    core = await loadCore();
  } catch {
    $("holdings-status").textContent = "Die Bestandskarte konnte nicht geladen werden.";
    return;
  }
  $("holdings-status").hidden = true;
  $("holdings-body").hidden = false;
  init(core);
}

// Text colour with the stronger contrast on a cell's fill.
function inkOn(hex, ink) {
  const channel = (at) => {
    const c = parseInt(hex.slice(at, at + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  const light = 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5);
  return 1.05 / (light + 0.05) > (light + 0.05) / 0.072 ? "#fff" : ink;
}

function init(core) {
  const data = core.data;
  const helpers = core.helpers;
  const { total } = core;
  const { isWiki, local, title: unitTitle, meta: unitMeta, place: unitPlace, year: unitYear } =
    helpers;
  const source = core.dim("quelle").values;
  const canvas = $("holdings-map");
  const ctx = canvas.getContext("2d");
  const tip = $("holdings-tip");
  const xs = new Int32Array(total);
  const ys = new Int32Array(total);
  const selected = core.selected;
  // cursor: the region the keyboard stands on at levels 0 and 1; hover: the
  // region under the pointer; hot: the colour category the key highlights.
  const page = { unit: null, listed: LISTED, works: null, cursor: 0, hover: -1, hot: null };
  const starts = SOURCES.map((_, index) => source.indexOf(index));
  const ends = SOURCES.map((_, index) => source.lastIndexOf(index) + 1);
  // Geometry of the drawn level: cell size, grid stride, the units drawn in
  // order, the zoom regions with their rectangles, and the labels.
  let geo = { w: 3, h: 3, sx: 4, sy: 4 };
  let cells = new Map();
  let drawn = [];
  let regions = [];
  let labels = [];
  let pages = 1;
  let searchIndex = null;

  // The colouring: a dimension key, "feld" following the field of the filter
  // column; an address from the dashboard may name the field dimension itself.
  const colorChoice = () => {
    const value = core.view("farbe");
    if (value?.startsWith("feld-")) return "feld";
    return COLORS.includes(value) ? value : "typ";
  };
  const colorKey = () => {
    const choice = colorChoice();
    return choice === "feld" ? "feld-" + core.field : choice;
  };
  const colorDim = () => core.dim(colorKey());
  const arrange = () => (core.view("ordnung") === "farbe" ? "farbe" : "quelle");
  const sectionKey = () => (arrange() === "farbe" ? colorKey() : "gliederung");
  const chosen = () => core.criteria().length > 0 || core.restricted() !== null;
  const compact = () => core.view("auswahl") === "zusammen" && chosen();
  const sorting = () => (SORTS[core.view("sortierung")] ? core.view("sortierung") : "");
  {
    // A field dimension named in the address sets the field it colours by.
    const named = core.view("farbe");
    if (named?.startsWith("feld-") && core.fields.includes(named.slice(5)))
      core.setField(named.slice(5));
  }

  // Zoom path in the address: "<source>", "<source>.<section>" or
  // "<source>.<section>.<page>". A print section is its letter, any other
  // section the category index of the arranging dimension.
  function sectionToken(cat) {
    return sectionKey() === "gliederung" && cat >= KINDS.length
      ? SECTIONS[cat - KINDS.length]
      : String(cat);
  }
  function zoom() {
    const [first, token, sheet] = (core.view("zoom") || "").split(".");
    const index = Number(first);
    if (first === "" || !Number.isInteger(index) || !SOURCES[index]) return { level: 0 };
    const dim = core.dim(sectionKey());
    let section = /^[A-R]$/.test(token ?? "") && sectionKey() === "gliederung"
      ? KINDS.length + SECTIONS.indexOf(token)
      : /^\d+$/.test(token ?? "")
        ? Number(token)
        : null;
    if (section !== null && !dim.cats[section]) section = null;
    if (section === null) return { level: 1, source: index };
    return { level: 2, source: index, section, page: Math.max(0, (Number(sheet) || 1) - 1) };
  }
  function zoomValue(z) {
    if (!z || z.level === 0) return null;
    if (z.level === 1) return String(z.source);
    return z.source + "." + sectionToken(z.section) + (z.page ? "." + (z.page + 1) : "");
  }
  function zoomHref(z) {
    const url = new URL(location.href);
    const value = zoomValue(z);
    if (value) url.searchParams.set("zoom", value);
    else url.searchParams.delete("zoom");
    return url.pathname.split("/").pop() + url.search;
  }
  // A new zoom pushes a history entry; paging inside a section replaces it.
  function goZoom(z, { push = true } = {}) {
    const value = zoomValue(z);
    if ((core.view("zoom") ?? null) === value) return;
    if (push) history.pushState(null, "", location.href);
    page.cursor = 0;
    page.hover = -1;
    page.hot = null;
    tip.hidden = true;
    core.setView("zoom", value);
  }
  window.addEventListener("popstate", () => {
    const value = new URLSearchParams(location.search).get("zoom");
    if ((core.view("zoom") ?? null) !== value) core.setView("zoom", value);
  });

  const detail = createUnitDetail(
    data,
    helpers,
    {
      title: $("unit-title"),
      meta: $("unit-meta"),
      open: $("unit-open"),
      fields: $("unit-fields"),
      text: $("unit-text"),
      links: $("unit-links"),
    },
    { onUnit: (unit) => select(unit, false) },
  );
  core.setOpener((unit) => select(unit, true));

  // The units of one source in map order: with "Nach Farbe" grouped by the
  // colouring, and only the selection when it is pulled together.
  function sourceUnits(index) {
    const units = [];
    for (let unit = starts[index]; unit < ends[index]; unit++)
      if (!compact() || selected[unit]) units.push(unit);
    if (arrange() === "farbe") {
      const of = core.dim(sectionKey()).values;
      units.sort((a, b) => of[a] - of[b] || a - b);
    }
    return units;
  }
  function sectionUnits(index, section) {
    const of = core.dim(sectionKey()).values;
    return sourceUnits(index).filter((unit) => of[unit] === section);
  }
  // The page of a section that holds a unit, or null when it is not drawn.
  function pathOf(unit) {
    const section = core.dim(sectionKey()).values[unit];
    const at = sectionUnits(source[unit], section).indexOf(unit);
    if (at < 0) return null;
    return { level: 2, source: source[unit], section, page: Math.floor(at / PAGE) };
  }

  function room() {
    const top = canvas.getBoundingClientRect().top + scrollY;
    return Math.max(320, window.innerHeight - top - 14);
  }

  function layout() {
    const width = canvas.parentElement.clientWidth;
    cells = new Map();
    drawn = [];
    regions = [];
    labels = [];
    pages = 1;
    const z = zoom();
    let height;
    if (z.level === 0) height = placeAll(width);
    else if (z.level === 1) height = placeSource(width, z.source);
    else height = placePage(width, z);
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round((height + 6) * ratio);
    canvas.style.height = height + 6 + "px";
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  }

  function put(unit, x, y) {
    xs[unit] = x;
    ys[unit] = y;
    cells.set(Math.floor(y / geo.sy) * 4096 + Math.floor(x / geo.sx), unit);
    drawn.push(unit);
  }

  // Level 0: one block per source side by side, its width by its share of
  // the drawn units, at the largest cell that keeps the map on one screen. A
  // section gets a name line once it is six rows tall; the name never runs
  // beyond its block. A phone stacks the blocks and reads a texture.
  function placeAll(width) {
    const stacked = width < 640;
    const blocks = [];
    for (const [index, name] of SOURCES.entries()) {
      const units = sourceUnits(index);
      if (units.length || !compact()) blocks.push({ index, name, size: ends[index] - starts[index], units });
    }
    const limit = room();
    let height = 0;
    for (const size of stacked ? [2] : [14, 12, 10, 8, 7, 6, 5, 4, 3]) {
      cells = new Map();
      drawn = [];
      regions = [];
      labels = [];
      height = placeBlocks(blocks, width, stacked, size);
      if (height <= limit) break;
    }
    return height;
  }

  function placeBlocks(blocks, width, stacked, pitch) {
    geo = { w: Math.max(pitch - 1, 2), h: Math.max(pitch - 1, 2), sx: pitch, sy: pitch };
    const gap = stacked ? 0 : 18;
    const dim = core.dim(sectionKey());
    const of = dim.values;
    const shown = blocks.reduce((n, block) => n + block.units.length, 0) || 1;
    const lead = 72;
    const free = width - (blocks.length - 1) * gap - blocks.length * lead;
    let x = 0;
    let top = 0;
    let height = 0;
    for (const { index, name, size: full, units } of blocks) {
      const inSelection = units.reduce((n, id) => n + selected[id], 0);
      const columns = stacked
        ? Math.floor(width / pitch)
        : Math.ceil(lead / pitch) + Math.max(0, Math.floor(((free / pitch) * units.length) / shown));
      const left = Math.ceil(x / pitch) * pitch;
      const span = columns * pitch;
      const target = { level: 1, source: index };
      let y = top;
      labels.push(
        { text: name, x: left, y: y + 11, max: span, strong: true, target },
        {
          text:
            inSelection === full
              ? core.units(full, index ? 1 : 0)
              : count.format(inSelection) + " von " + core.units(full, index ? 1 : 0),
          x: left,
          y: y + 25,
          max: span,
        },
      );
      y += 30;
      const perSection = new Map();
      for (const id of units) perSection.set(of[id], (perSection.get(of[id]) || 0) + 1);
      let column = 0;
      let previous = null;
      for (const id of units) {
        const section = of[id];
        if (section !== previous) {
          if (column) y += pitch;
          column = 0;
          if (previous !== null) y += 3;
          if (perSection.get(section) >= columns * 6) {
            labels.push({
              text: dim.cats[section].label,
              x: left,
              y: y + 9,
              max: span,
              target: { level: 2, source: index, section, page: 0 },
            });
            y += 12;
          }
          y = Math.ceil(y / pitch) * pitch;
          previous = section;
        }
        put(id, left + column * pitch, y);
        if (++column === columns) {
          column = 0;
          y += pitch;
        }
      }
      const bottom = y + (column ? pitch : 0);
      regions.push({ target, name, rects: [[left - 3, top, span + 6, bottom - top + 3]] });
      if (stacked) {
        top = bottom + 16;
        height = bottom;
      } else {
        x = left + span + gap;
        height = Math.max(height, bottom);
      }
    }
    return height;
  }

  // Level 1: one source poured into columns, each section a name line and its
  // rows of cells; a section that runs on into the next column names itself
  // again. The largest cell and the fewest columns that fit the screen win.
  function placeSource(width, index) {
    const dim = core.dim(sectionKey());
    const of = dim.values;
    const runs = [];
    for (const unit of sourceUnits(index)) {
      if (runs.at(-1)?.section !== of[unit]) runs.push({ section: of[unit], units: [] });
      runs.at(-1).units.push(unit);
    }
    const limit = room();
    const gap = 18;
    const line = 15;
    const most = width < 640 ? 1 : Math.max(1, Math.floor((width + gap) / (190 + gap)));
    const pour = (pitch, columns, depth) => {
      const colWidth = Math.floor((width - (columns - 1) * gap) / columns);
      const perRow = Math.max(1, Math.floor(colWidth / pitch));
      geo = { w: Math.max(pitch - 1, 2), h: Math.max(pitch - 1, 2), sx: pitch, sy: pitch };
      cells = new Map();
      drawn = [];
      regions = [];
      labels = [];
      let column = 0;
      let y = 0;
      let height = 0;
      const left = () => Math.ceil((column * (colWidth + gap)) / pitch) * pitch;
      for (const run of runs) {
        const target = { level: 2, source: index, section: run.section, page: 0 };
        const region = { target, name: dim.cats[run.section].label, rects: [] };
        const name = (more) => {
          labels.push({
            text: dim.cats[run.section].label + (more ? " (Fortsetzung)" : ""),
            x: left(),
            y: y + 10,
            max: colWidth,
            target,
          });
          y = Math.ceil((y + line) / pitch) * pitch;
        };
        if (y && y + line + pitch > depth) {
          if (++column === columns) return null;
          y = 0;
        }
        let start = y;
        name(false);
        let at = 0;
        for (const unit of run.units) {
          if (at === perRow) {
            at = 0;
            y += pitch;
            if (y + pitch > depth) {
              region.rects.push([left() - 3, start, colWidth + 6, y - start + 2]);
              if (++column === columns) return null;
              y = 0;
              start = 0;
              name(true);
            }
          }
          put(unit, left() + at * pitch, y);
          at++;
        }
        y += pitch;
        region.rects.push([left() - 3, start, colWidth + 6, y - start + 2]);
        regions.push(region);
        height = Math.max(height, y);
        y += 8;
      }
      return height;
    };
    for (const pitch of [18, 16, 14, 12, 10, 9, 8, 7, 6, 5, 4, 3])
      for (let columns = 1; columns <= most; columns++) {
        const height = pour(pitch, columns, limit);
        if (height !== null) return height;
      }
    // Nothing fits the screen: the smallest cell in the most columns, taller.
    for (let depth = limit + 60; ; depth += 60) {
      const height = pour(3, most, depth);
      if (height !== null) return height;
    }
  }

  // Level 2: one page of a section, each cell a readable entry in the order
  // of the source, row by row.
  function placePage(width, z) {
    const units = sectionUnits(z.source, z.section);
    pages = Math.max(1, Math.ceil(units.length / PAGE));
    const at = Math.min(z.page, pages - 1);
    const gap = 4;
    const least = width < 640 ? 150 : 178;
    const columns = Math.max(1, Math.floor((width + gap) / (least + gap)));
    const cellWidth = Math.floor((width - (columns - 1) * gap) / columns);
    geo = { w: cellWidth, h: 40, sx: cellWidth + gap, sy: 40 + gap };
    const slice = units.slice(at * PAGE, (at + 1) * PAGE);
    slice.forEach((unit, i) => put(unit, (i % columns) * geo.sx, Math.floor(i / columns) * geo.sy));
    return slice.length ? Math.ceil(slice.length / columns) * geo.sy - gap : 40;
  }

  // The list follows the map's order over the whole selection, whatever the zoom.
  function listOrder() {
    const units = [];
    for (const index of SOURCES.keys())
      for (const unit of sourceUnits(index)) if (selected[unit]) units.push(unit);
    return units;
  }

  function fitText(text, max) {
    if (ctx.measureText(text).width <= max) return text;
    let low = 0;
    let high = text.length;
    while (low < high) {
      const mid = Math.ceil((low + high) / 2);
      if (ctx.measureText(text.slice(0, mid) + "…").width <= max) low = mid;
      else high = mid - 1;
    }
    return low ? text.slice(0, low).trimEnd() + "…" : "";
  }

  // The two lines of a readable cell.
  function cellLines(unit) {
    if (isWiki(unit)) {
      const words = data.wiki.title[unit].split(" ");
      let first = "";
      while (words.length && ctx.measureText((first + " " + words[0]).trim()).width <= geo.w - 12)
        first = (first + " " + words.shift()).trim();
      if (!first) first = words.shift() || "";
      return [first, words.join(" "), null];
    }
    const i = local(unit);
    return [
      data.print.address[i] || "ohne Adresse",
      data.print.title[i] || "ohne gelesenen Titel",
      data.print.year[i],
    ];
  }

  function draw() {
    const style = getComputedStyle(document.documentElement);
    const ink = style.getPropertyValue("--ink").trim();
    const muted = style.getPropertyValue("--muted").trim();
    const accent = style.getPropertyValue("--accent").trim();
    const paper = style.getPropertyValue("--paper").trim();
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const { cats, values } = colorDim();
    const readable = zoom().level === 2;
    const alpha = (id) =>
      (selected[id] ? 1 : 0.2) * (page.hot === null || values[id] === page.hot ? 1 : 0.2);
    for (const id of drawn) {
      ctx.globalAlpha = alpha(id);
      ctx.fillStyle = cats[values[id]].color;
      ctx.fillRect(xs[id], ys[id], geo.w, geo.h);
    }
    ctx.globalAlpha = 1;
    if (readable) {
      ctx.textBaseline = "alphabetic";
      for (const id of drawn) {
        const strong = alpha(id) === 1;
        const color = strong ? inkOn(cats[values[id]].color, ink) : muted;
        ctx.font = "600 12px " + FONT;
        const [first, second, year] = cellLines(id);
        const x = xs[id] + 6;
        const max = geo.w - 12;
        ctx.fillStyle = color;
        let room = max;
        if (year) {
          const text = String(year);
          const w = ctx.measureText(text).width;
          ctx.font = "12px " + FONT;
          ctx.fillText(text, xs[id] + geo.w - 6 - w, ys[id] + 16);
          ctx.font = "600 12px " + FONT;
          room -= w + 8;
        }
        ctx.fillText(fitText(first, room), x, ys[id] + 16);
        ctx.font = "12px " + FONT;
        ctx.fillText(fitText(second, max), x, ys[id] + 32);
      }
      if (!drawn.length) {
        ctx.fillStyle = muted;
        ctx.font = "13px " + FONT;
        ctx.fillText("Keine Einheit dieses Teils ist in der Auswahl.", 0, 24);
      }
    }
    ctx.textBaseline = "alphabetic";
    for (const label of labels) {
      ctx.fillStyle = label.strong ? ink : muted;
      ctx.font = (label.strong ? "600 13px " : "11px ") + FONT;
      label.shown = fitText(label.text, label.max);
      ctx.fillText(label.shown, label.x, label.y);
      label.width = ctx.measureText(label.shown).width;
    }
    // The zoom target under the pointer, and the one the keyboard stands on.
    const outline = (region, width, dash) => {
      if (!region) return;
      ctx.lineWidth = width;
      ctx.strokeStyle = accent;
      ctx.setLineDash(dash);
      for (const [x, y, w, h] of region.rects) ctx.strokeRect(x + 0.5, y + 0.5, w, h);
      ctx.setLineDash([]);
    };
    outline(regions[page.hover], 1, [4, 3]);
    if (document.activeElement === canvas) outline(regions[page.cursor], 2, []);
    const unit = page.unit;
    if (unit !== null && cells.get(keyOf(xs[unit], ys[unit])) === unit) {
      const x = xs[unit];
      const y = ys[unit];
      if (!readable) {
        ctx.fillStyle = paper;
        ctx.fillRect(x - 4, y - 4, geo.w + 8, geo.h + 8);
        ctx.fillStyle = cats[values[unit]].color;
        ctx.fillRect(x - 2, y - 2, geo.w + 4, geo.h + 4);
      }
      ctx.lineWidth = 2;
      ctx.strokeStyle = ink;
      ctx.strokeRect(x - 3, y - 3, geo.w + 6, geo.h + 6);
    }
    // The canvas has no text for assistive technology; the selection size does.
    const [wiki, print] = core.size();
    $("holdings-size").textContent =
      "Auswahl: " + core.units(wiki, 0) + ", " + core.units(print, 1);
  }

  const keyOf = (x, y) => Math.floor(y / geo.sy) * 4096 + Math.floor(x / geo.sx);

  // Read by the smoke test, which cannot ask the DOM what the canvas draws.
  canvas.drawing = () => {
    const level = zoom().level;
    ctx.font = "600 12px " + FONT;
    return {
      level,
      hot: page.hot,
      regions: regions.map(({ name, rects }) => ({ name, rects })),
      labels: labels.map(({ shown, x, y, target }) => ({ text: shown, x, y, zooms: Boolean(target) })),
      cells: drawn.map((unit) => ({
        key: core.key(unit),
        cat: colorDim().values[unit],
        x: xs[unit],
        y: ys[unit],
        w: geo.w,
        h: geo.h,
        lines: level === 2 ? cellLines(unit).slice(0, 2) : null,
      })),
    };
  };

  // The breadcrumb in the title line and the pages of a section.
  function drawCrumbs() {
    const z = zoom();
    const root = $("crumb-root");
    const nav = $("crumbs");
    const link = (text, target) => {
      const a = node("a", text);
      a.href = zoomHref(target);
      a.onclick = (event) => {
        if (event.button || event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault();
        goZoom(target);
      };
      return a;
    };
    const here = (text) => {
      const span = node("span", text);
      span.setAttribute("aria-current", "location");
      return span;
    };
    root.replaceChildren(z.level ? link("Bestand", { level: 0 }) : "Bestand");
    nav.hidden = !z.level;
    nav.replaceChildren();
    if (!z.level) return;
    const step = () => {
      const mark = node("span", "›", "crumb-step");
      mark.setAttribute("aria-hidden", "true");
      return mark;
    };
    const name = SOURCES[z.source];
    nav.append(step(), z.level === 1 ? here(name) : link(name, { level: 1, source: z.source }));
    if (z.level < 2) return;
    nav.append(step(), here(core.dim(sectionKey()).cats[z.section].label));
    if (pages < 2) return;
    const at = Math.min(z.page, pages - 1);
    const turn = (delta, text, label) => {
      const button = node("button", text, "crumb-page");
      button.type = "button";
      button.setAttribute("aria-label", label);
      button.disabled = at + delta < 0 || at + delta >= pages;
      button.onclick = () => goZoom({ ...z, page: at + delta }, { push: false });
      return button;
    };
    nav.append(
      turn(-1, "‹", "Vorheriges Blatt"),
      node("span", "Blatt " + (at + 1) + " von " + pages, "crumb-sheet"),
      turn(1, "›", "Nächstes Blatt"),
    );
  }

  // The key of the colouring: the categories drawn in the current view, each
  // with its colour; hovering or focusing one highlights its cells, a click or
  // Enter switches it as a criterion like a row of the filter column.
  const legend = $("holdings-legend");
  function drawKey() {
    const dim = colorDim();
    const present = dim.cats.map(() => 0);
    for (const unit of drawn) present[dim.values[unit]]++;
    const cats = dim.cats.map((_, cat) => cat).filter((cat) => present[cat]);
    const signature = dim.key + ":" + cats.join(".");
    if (legend.dataset.signature !== signature) {
      const focused = legend.contains(document.activeElement)
        ? document.activeElement.dataset.cat
        : null;
      legend.dataset.signature = signature;
      legend.replaceChildren(
        ...cats.map((cat, i) => {
          const item = node("span", dim.cats[cat].label, "key-item");
          item.setAttribute("role", "button");
          item.tabIndex = i ? -1 : 0;
          item.dataset.cat = cat;
          item.style.setProperty("--fill", dim.cats[cat].color);
          return item;
        }),
      );
      if (focused !== null) legend.querySelector(`[data-cat="${focused}"]`)?.focus();
    }
    const chosenCats = core.chosen(dim.key);
    for (const item of legend.children)
      item.setAttribute("aria-pressed", String(Boolean(chosenCats?.has(Number(item.dataset.cat)))));
  }
  function heat(item) {
    const cat = item ? Number(item.dataset.cat) : null;
    if (page.hot === cat) return;
    page.hot = cat;
    draw();
    if (!item) return core.hideTip();
    const dim = colorDim();
    const tally = core.tally(dim.key);
    const lines = [dim.cats[cat].label];
    for (const side of [0, 1]) if (tally[cat][side]) lines.push(core.units(tally[cat][side], side));
    core.showTip(item, lines);
  }
  legend.addEventListener("pointerover", (event) => heat(event.target.closest(".key-item")));
  legend.addEventListener("pointerleave", () => heat(null));
  legend.addEventListener("focusin", (event) => heat(event.target.closest(".key-item")));
  legend.addEventListener("focusout", (event) => {
    if (!legend.contains(event.relatedTarget)) heat(null);
  });
  legend.addEventListener("click", (event) => {
    const item = event.target.closest(".key-item");
    if (item) core.toggle(colorKey(), Number(item.dataset.cat));
  });
  legend.addEventListener("keydown", (event) => {
    const item = event.target.closest(".key-item");
    if (!item) return;
    const items = [...legend.children];
    const at = items.indexOf(item);
    const step = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      core.toggle(colorKey(), Number(item.dataset.cat));
      return;
    }
    if (!step) return;
    event.preventDefault();
    const next = items[(at + step + items.length) % items.length];
    for (const other of items) other.tabIndex = other === next ? 0 : -1;
    next.focus();
  });

  function drawTools() {
    const tint = $("tint");
    const value = colorChoice();
    const labelOf = (key) =>
      "Farbe: " + (key === "feld" ? "Feld " + core.fieldLabel(core.field) : core.dim(key).label);
    if ([...tint.options].map((o) => o.text).join() !== COLORS.map(labelOf).join())
      tint.replaceChildren(...COLORS.map((key) => new Option(labelOf(key), key)));
    tint.value = value;
    $("compact-label").hidden = !chosen();
    $("compact").checked = compact();
    for (const mode of ["quelle", "farbe"])
      $("arrange-" + mode).setAttribute("aria-pressed", String(arrange() === mode));
    $("list-sort").value = sorting();
    const z = zoom();
    const where =
      z.level === 0
        ? "Bestandskarte, eine Zelle je Wiki-Seite und Druckobjekt nach Quelle und Gliederung. Pfeiltasten wählen eine Quelle, Eingabe öffnet sie."
        : z.level === 1
          ? SOURCES[z.source] + ", eine Zelle je Einheit nach Gliederung. Pfeiltasten wählen einen Teil, Eingabe öffnet ihn, Escape kehrt zurück."
          : core.dim(sectionKey()).cats[z.section].label +
            ", lesbare Einträge. Pfeiltasten wählen einen Eintrag, Bild-Tasten blättern, Escape kehrt zurück.";
    canvas.setAttribute("aria-label", where);
    // One reading line for the unfamiliar map; the page of entries needs none.
    $("holdings-hint").textContent =
      z.level === 0
        ? "Eine Zelle je Eintrag. Ein Klick auf eine Quelle oder einen Teil öffnet ihn."
        : z.level === 1
          ? "Ein Klick auf einen Teil öffnet seine Einträge."
          : "";
    canvas.dataset.level = z.level;
  }

  // Publications per Wiki page come from works.json, which loads only for a
  // sorting that needs it.
  function sortKey(unit) {
    const row = page.works?.byPage.get(isWiki(unit) ? data.wiki.id[unit] : null);
    if (!row) return [-1, -1];
    const span = row.first === null ? 0 : row.last - row.first + 1;
    return sorting() === "spanne" ? [span, row.pubs] : [row.pubs, span];
  }

  let order = [];
  function listed() {
    if (!sorting() || !page.works) return order;
    return order
      .map((unit) => [unit, sortKey(unit)])
      .sort((a, b) => b[1][0] - a[1][0] || b[1][1] - a[1][1] || a[0] - b[0])
      .map(([unit]) => unit);
  }

  async function ensureWorks() {
    if (page.works || !sorting()) return;
    try {
      const works = await loadWorks();
      page.works = { data: works, byPage: new Map(works.pages.map((row) => [row.id, row])) };
    } catch {
      $("list-sort").value = "";
      return;
    }
    drawList();
  }

  function drawList() {
    const box = $("unit-list");
    box.replaceChildren();
    // The list repeats the map until something is chosen.
    box.closest(".unit-list").hidden = !chosen() && page.unit === null;
    $("list-more").hidden = order.length <= page.listed;
    $("list-export").disabled = !order.length;
    if (!order.length) {
      box.append(
        node(
          "p",
          "Keine Einheit erfüllt alle Kriterien. Entferne ein Kriterium, um wieder Einheiten zu sehen.",
        ),
      );
      return;
    }
    const units = listed();
    const withPubs = Boolean(sorting() && page.works);
    const sources = new Set(order.map((unit) => source[unit]));
    const columns = ["Titel oder Adresse", "Gliederung", "Jahr", "Druckabgleich"];
    if (sources.size > 1) columns.splice(1, 0, "Quelle");
    if (withPubs) columns.splice(1, 0, "Publikationen");
    const table = node("table");
    const head = table.createTHead().insertRow();
    for (const label of columns) {
      const th = node("th", label);
      th.scope = "col";
      head.append(th);
    }
    const body = table.createTBody();
    const match = core.dim("abgleich");
    for (const unit of units.slice(0, page.listed)) {
      const row = body.insertRow();
      const name = node("th");
      name.scope = "row";
      const button = node("button", unitTitle(unit));
      button.type = "button";
      button.setAttribute("aria-current", String(unit === page.unit));
      button.onclick = () => select(unit, true);
      name.append(button);
      row.append(name);
      if (withPubs) {
        const cell = row.insertCell();
        const works = page.works.byPage.get(isWiki(unit) ? data.wiki.id[unit] : null);
        if (works) {
          const label = node("span", count.format(works.pubs));
          label.setAttribute(
            "aria-label",
            plural(works.pubs, "Publikation", "Publikationen") +
              (works.first ? ", " + works.first + " bis " + works.last : ""),
          );
          const pair = node("span", undefined, "list-pubs");
          pair.append(label, strip(page.works.data, works.id));
          cell.append(pair);
        }
      }
      if (sources.size > 1) row.insertCell().textContent = SOURCES[source[unit]];
      row.insertCell().textContent = unitPlace(unit);
      row.insertCell().textContent = unitYear(unit) ?? "";
      row.insertCell().textContent = match.cats[match.values[unit]].label;
    }
    box.append(table);
  }

  function setUnitParam() {
    const url = new URL(location.href);
    if (page.unit === null) url.searchParams.delete("einheit");
    else url.searchParams.set("einheit", core.key(page.unit));
    history.replaceState(null, "", url);
  }

  function refresh() {
    drawTools();
    const top = canvas.getBoundingClientRect().top;
    layout();
    drawCrumbs();
    drawKey();
    // The key holds the categories the layout draws; when it changes the
    // height of the tool row, the map is laid out again for the new room.
    if (canvas.getBoundingClientRect().top !== top) {
      layout();
      drawKey();
    }
    order = listOrder();
    draw();
    drawList();
  }

  function hit(event) {
    const box = canvas.getBoundingClientRect();
    const x = event.clientX - box.left;
    const y = event.clientY - box.top;
    const unit = cells.get(keyOf(x, y));
    if (unit === undefined || x - xs[unit] > geo.w + 1 || y - ys[unit] > geo.h + 1) return undefined;
    return unit;
  }
  function point(event) {
    const box = canvas.getBoundingClientRect();
    return [event.clientX - box.left, event.clientY - box.top];
  }
  function regionAt(event) {
    const [x, y] = point(event);
    return regions.findIndex((region) =>
      region.rects.some(([rx, ry, w, h]) => x >= rx && x <= rx + w && y >= ry && y <= ry + h),
    );
  }
  function labelAt(event) {
    const [x, y] = point(event);
    return labels.find(
      (label) =>
        label.target &&
        x >= label.x - 2 &&
        x <= label.x + (label.width || 0) + 2 &&
        y >= label.y - 11 &&
        y <= label.y + 3,
    );
  }
  // Where a click, a wheel or a pinch at this point zooms to, or null.
  function targetAt(event) {
    const z = zoom();
    if (z.level === 2) return null;
    const label = labelAt(event);
    if (label) return label.target;
    const unit = hit(event);
    if (z.level === 1 && unit !== undefined) return pathOf(unit) || regions[regionAt(event)]?.target;
    return regions[regionAt(event)]?.target ?? null;
  }

  canvas.addEventListener("pointermove", (event) => {
    if (drag) return;
    const level = zoom().level;
    const over = level < 2 ? regionAt(event) : -1;
    if (over !== page.hover) {
      page.hover = over;
      draw();
    }
    canvas.style.cursor = level < 2 && targetAt(event) ? "zoom-in" : level === 2 && hit(event) !== undefined ? "pointer" : "";
    const unit = hit(event);
    if (unit === undefined) {
      tip.hidden = true;
      return;
    }
    const color = colorDim();
    tip.replaceChildren(
      node("strong", unitTitle(unit)),
      node("span", unitMeta(unit)),
      node("span", color.label + ": " + color.cats[color.values[unit]].label),
    );
    tip.hidden = false;
    const box = canvas.parentElement.getBoundingClientRect();
    const left = Math.min(event.clientX - box.left + 12, box.width - tip.offsetWidth - 4);
    tip.style.left = Math.max(0, left) + "px";
    tip.style.top = event.clientY - box.top + 14 + "px";
  });
  canvas.addEventListener("pointerleave", () => {
    tip.hidden = true;
    if (page.hover !== -1) {
      page.hover = -1;
      draw();
    }
  });

  // Dragging a rectangle with the mouse selects the units under it.
  const brush = node("div", undefined, "holdings-brush");
  brush.hidden = true;
  canvas.parentElement.append(brush);
  let drag = null;
  let dragged = false;
  canvas.addEventListener("pointerdown", (event) => {
    if (event.pointerType === "touch" || event.button !== 0) return;
    const [x, y] = point(event);
    drag = { x, y };
    dragged = false;
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!drag) return;
    const [x, y] = point(event);
    if (!dragged && Math.hypot(x - drag.x, y - drag.y) < 5) return;
    if (!dragged) canvas.setPointerCapture(event.pointerId);
    dragged = true;
    tip.hidden = true;
    brush.hidden = false;
    brush.style.left = Math.min(x, drag.x) + "px";
    brush.style.top = Math.min(y, drag.y) + "px";
    brush.style.width = Math.abs(x - drag.x) + "px";
    brush.style.height = Math.abs(y - drag.y) + "px";
  });
  canvas.addEventListener("pointerup", (event) => {
    if (!drag) return;
    const start = drag;
    drag = null;
    brush.hidden = true;
    if (!dragged) return;
    const [x, y] = point(event);
    const range = new Set();
    for (const id of drawn) {
      const cx = xs[id] + geo.w / 2;
      const cy = ys[id] + geo.h / 2;
      if (
        selected[id] &&
        cx >= Math.min(x, start.x) &&
        cx <= Math.max(x, start.x) &&
        cy >= Math.min(y, start.y) &&
        cy <= Math.max(y, start.y)
      )
        range.add(id);
    }
    if (!range.size) return;
    page.listed = LISTED;
    core.restrict(range);
    canvas.focus({ preventScroll: true });
  });
  canvas.addEventListener("click", (event) => {
    if (dragged) {
      dragged = false;
      return;
    }
    if (zoom().level === 2) {
      const unit = hit(event);
      if (unit !== undefined) select(unit, true);
      return;
    }
    const target = targetAt(event);
    if (!target) return;
    // A cell clicked at level 1 stays marked on the page that opens.
    const unit = hit(event);
    if (zoom().level === 1 && unit !== undefined) page.unit = unit;
    goZoom(target);
    canvas.focus({ preventScroll: true });
  });
  // A pinch on a touchpad arrives as a wheel with the control key; one level per gesture.
  let lastWheel = 0;
  canvas.addEventListener(
    "wheel",
    (event) => {
      if (!event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      const now = performance.now();
      if (now - lastWheel < 450) return;
      lastWheel = now;
      if (event.deltaY < 0) {
        const target = targetAt(event);
        if (target) goZoom(target);
      } else zoomOut();
    },
    { passive: false },
  );
  function zoomOut() {
    const z = zoom();
    if (z.level === 2) goZoom({ level: 1, source: z.source });
    else if (z.level === 1) goZoom({ level: 0 });
  }
  function announce(text) {
    $("holdings-focus").textContent = text;
  }
  canvas.addEventListener("focus", () => {
    if (zoom().level < 2 && regions[page.cursor]) announce(regions[page.cursor].name);
    draw();
  });
  canvas.addEventListener("blur", draw);
  canvas.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const z = zoom();
    if (["Escape", "Backspace", "-"].includes(event.key)) {
      if (!z.level) return;
      event.preventDefault();
      zoomOut();
      return;
    }
    const step = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
    if (z.level < 2) {
      if (step) {
        event.preventDefault();
        if (!regions.length) return;
        page.cursor = (page.cursor + step + regions.length) % regions.length;
        announce(regions[page.cursor].name);
        draw();
      } else if (["Enter", " ", "+"].includes(event.key)) {
        event.preventDefault();
        if (regions[page.cursor]) goZoom(regions[page.cursor].target);
      }
      return;
    }
    if (event.key === "PageDown" || event.key === "PageUp") {
      event.preventDefault();
      const next = Math.min(z.page, pages - 1) + (event.key === "PageDown" ? 1 : -1);
      if (next >= 0 && next < pages) goZoom({ ...z, page: next }, { push: false });
      return;
    }
    if (event.key === "Enter" && page.unit !== null) {
      event.preventDefault();
      select(page.unit, true);
      return;
    }
    if (!step) return;
    event.preventDefault();
    if (!drawn.length) return;
    const at = drawn.indexOf(page.unit);
    if (at < 0) return select(drawn[0]);
    const columns = Math.max(1, Math.floor((canvas.parentElement.clientWidth + 4) / geo.sx));
    const move = event.key === "ArrowUp" || event.key === "ArrowDown" ? step * columns : step;
    const next = drawn[at + move];
    if (next !== undefined) select(next);
  });

  async function select(unit, reveal) {
    page.unit = unit;
    // On a page of entries the map follows a unit chosen elsewhere in its section.
    const z = zoom();
    if (z.level === 2 && !drawn.includes(unit)) {
      const path = pathOf(unit);
      if (path && path.source === z.source && path.section === z.section)
        goZoom(path, { push: false });
    }
    draw();
    drawList();
    setUnitParam();
    const panel = $("unit");
    panel.hidden = false;
    if (!(await detail.show(unit))) return;
    if (reveal) panel.scrollIntoView({ block: "nearest", behavior: "auto" });
  }

  const search = $("holdings-search");
  const hits = $("holdings-hits");
  search.addEventListener("input", () => {
    const query = fold(search.value.trim());
    hits.replaceChildren();
    hits.hidden = true;
    if (query.length < 2) return;
    searchIndex ||= Array.from({ length: total }, (_, unit) => fold(unitTitle(unit)));
    let found = 0;
    for (let unit = 0; unit < total && found < 8; unit++) {
      if (!searchIndex[unit].includes(query)) continue;
      found++;
      const item = node("li");
      const button = node("button");
      button.type = "button";
      button.append(node("strong", unitTitle(unit)), node("span", unitMeta(unit)));
      // A hit opens the page of entries that holds it.
      button.onclick = () => {
        hits.hidden = true;
        const path = pathOf(unit);
        if (path) goZoom(path);
        select(unit, true);
      };
      item.append(button);
      hits.append(item);
    }
    if (!found) hits.append(node("li", "Kein Treffer in Titel oder Adresse."));
    hits.hidden = false;
  });
  search.addEventListener("keydown", (event) => {
    if (event.key === "Escape") hits.hidden = true;
  });

  for (const [id, delta] of [
    ["unit-previous", -1],
    ["unit-next", 1],
  ])
    $(id).onclick = () => {
      const units = listed();
      if (!units.length) return;
      const at = units.indexOf(page.unit);
      select(units[(Math.max(at, 0) + delta + units.length) % units.length]);
    };
  // The sections of "Nach Farbe" are the colouring's categories, so a change
  // of arrangement or colouring keeps only the source of the zoom.
  const keepSource = () => {
    const z = zoom();
    if (z.level === 2) core.setView("zoom", String(z.source));
  };
  for (const mode of ["quelle", "farbe"])
    $("arrange-" + mode).onclick = () =>
      core.batch(() => {
        keepSource();
        core.setView("ordnung", mode === "farbe" ? "farbe" : null);
      });
  $("tint").onchange = () =>
    core.batch(() => {
      if (arrange() === "farbe") keepSource();
      core.setView("farbe", $("tint").value === "typ" ? null : $("tint").value);
    });
  $("compact").onchange = () => core.setView("auswahl", $("compact").checked ? "zusammen" : null);
  const sort = $("list-sort");
  sort.replaceChildren(...Object.entries(SORTS).map(([key, label]) => new Option(label, key)));
  sort.onchange = () => {
    page.listed = LISTED;
    core.setView("sortierung", sort.value || null);
  };
  $("list-more").onclick = () => {
    page.listed += 50;
    drawList();
  };
  $("list-export").onclick = () => {
    const match = core.dim("abgleich");
    const quote = (value) => '"' + String(value ?? "").replaceAll('"', '""') + '"';
    const rows = [
      ["Quelle", "Kennung", "Gliederung", "Titel", "Jahr", "Druckabgleich"],
      ...listed().map((unit) => [
        SOURCES[source[unit]],
        isWiki(unit) ? data.wiki.id[unit] : data.print.id[local(unit)],
        unitPlace(unit),
        isWiki(unit) ? data.wiki.title[unit] : data.print.title[local(unit)],
        unitYear(unit),
        match.cats[match.values[unit]].label,
      ]),
    ];
    const blob = new Blob(["﻿" + rows.map((row) => row.map(quote).join(";")).join("\r\n")], {
      type: "text/csv",
    });
    const link = node("a");
    link.href = URL.createObjectURL(blob);
    link.download = "klawiter-auswahl.csv";
    link.click();
    URL.revokeObjectURL(link.href);
  };

  // The key at the map names and switches the colouring's categories, so the
  // filter column leaves that dimension's rows out, as on the dashboard.
  mountFilterColumn(core, { groups: GROUPS, colorKey, colored: "hide" });
  core.subscribe(({ reason }) => {
    if (reason === "criteria") page.listed = LISTED;
    refresh();
    ensureWorks();
  });
  refresh();
  ensureWorks();
  let lastWidth = canvas.parentElement.clientWidth;
  new ResizeObserver(() => {
    const width = canvas.parentElement.clientWidth;
    if (width === lastWidth) return;
    lastWidth = width;
    layout();
    draw();
    drawKey();
    detail.relink();
  }).observe(canvas.parentElement);
  const wanted = core.fromKey(new URLSearchParams(location.search).get("einheit"));
  if (wanted !== undefined) select(wanted, false);
}
