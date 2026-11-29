// Selection core of the dashboard and of bestand.html. It loads the units
// once, holds the dimensions and the criteria, keeps one selection mask over
// all units and tells the panels when anything changes. Every panel narrows
// all panels by switching categories through this core, never by filtering on
// its own. The filter column of both pages (filter-column.js) reads and
// switches the same criteria, so an address with `k=` gives the same
// selection on either page.
//
// PANEL CONTRACT
//
// File and entry. A panel is one ES module `panel-<name>.js` next to
// dashboard.html that exports `mount(root, core)`. dashboard.js imports it
// dynamically; a missing file leaves its slot quiet. `mount` runs once, after
// the units are loaded, and may be async (await your own JSON there). It draws
// once and then on every notification (see subscribe).
//
// Slot. `root` is the panel's <section class="panel">, already in the grid.
// It holds, in this order:
//   a.panel-title     the panel name, linked to its deep page; set its href
//                     with core.deepLink() on every redraw
//   span.panel-figure the one number of the panel at rest (see Numbers)
//   span.panel-tools  optional; at most one or two small controls
//   div.panel-body    the figure; it has a fixed size given by the grid.
// Fill only these. The body never scrolls and never grows: size the figure to
// body.clientWidth x body.clientHeight and redraw on a ResizeObserver of the
// body. A direct <canvas> or <svg> child of the body is stretched over it by
// dashboard.css. Below 900 px width the panels stack and the body gets a
// fixed height.
//
// Styles. Put a panel's rules in panel-<name>.css and load it at the start of
// mount with `await core.style("panel-<name>.css")`. Prefix every class with
// the panel name and use the tokens of overview.css (--ink, --muted, --rule,
// --accent, --paper).
//
// Units. A unit is an integer 0 <= u < core.total. Wiki content pages come
// first (u < core.wikiCount), then print objects. core.side(u) is 0 for a Wiki
// page and 1 for a print object, core.source(u) is 0 Wiki-Seiten, 1 Hauptband,
// 2 Addendum I, 3 Addendum II (core.SOURCES holds the labels).
// core.data is cells.json as loaded (read only). core.title(u), core.meta(u),
// core.year(u), core.key(u) ("w3" or "pI/A/1#1") and core.fromKey(text) give
// labels and the URL form of a unit.
//
// Reading the selection.
//   core.isSelected(u)        true when u meets every criterion
//   core.selected             Uint8Array mask over all units (read only)
//   core.size()               [wiki pages, print objects] selected
//   core.passes(u, except)    meets every criterion except the dimension
//                             key(s) in `except` (a key or an array of keys)
//   core.tally(key, except)   per category of dimension `key`, the pair
//                             [wiki pages, print objects] that pass every
//                             criterion except `except` (default: `key` itself),
//                             so a category's bar shows what choosing it gives
// Read per source with core.side(u) or core.source(u). Wiki pages and print
// objects are never added into one number.
//
// Dimensions. A dimension assigns every unit exactly one category:
//   { key, label, cats: [{ label, color, mark }], values: Uint8Array(total) }
// core.dims() lists them, core.dim(key) returns one. Built in: quelle,
// abgleich, zeit, typ, feld-<Feld> for each of core.fields, text, gliederung.
// `mark` tells how strongly to draw a category: "proposed" (a proposal, draw
// weaker than a decision would be, e.g. hatched or dashed), "llm" (an LLM
// value, never stronger than a rule value), "gap" (empty or a gap, draw as a
// gap, light or hollow), "none" (the source has no such field), or undefined.
//
// Toggling. core.toggle(key, cat) switches one category on or off. Categories
// chosen inside a dimension are alternatives, and all dimensions with a choice
// must hold. core.setChosen(key, cats) replaces the choice (an empty array or
// null clears it), core.chosen(key) returns the Set or undefined,
// core.criteria() lists [key, Set] pairs, core.clear() removes all. Every
// change recomputes the mask, writes the URL and notifies every subscriber.
// core.batch(fn) runs several changes in fn and notifies once at the end,
// for a mark that chooses two dimensions at once.
//
// Range. core.restrict(units) narrows the selection to a Set of units a page
// drew around (the dragged rectangle of bestand.html); core.restrict(null)
// and core.clear() lift it, core.restricted() returns it or null. It holds for
// every count, passes(u, except) included, and stands among the active
// criteria, but it is no dimension and never enters the URL: its members
// depend on the drawn layout, and a category index in the URL must keep its
// meaning across reloads.
//
// Registering a dimension. core.register(dim) adds a dimension of the shape
// above. `key` is new, lowercase, without ":" or "."; `values` has length
// core.total and every value is a valid category index, so give units the
// dimension does not describe a category of their own with
// `inapplicable: true` (for example "Wiki-Seite, nicht im Netz"). Category
// indices are stable, because the URL stores them. A registered dimension
// behaves like a built-in one: it filters every panel, stands in the filter
// column's list of active criteria and is written to and restored from the
// URL (a criterion in the URL waits until its dimension is registered). Set
// `short` to a short label for that list if `label` is long.
// Two widenings serve a dimension with many categories, such as one category
// per component of the proposal network: `values` may be a Uint16Array, and
// `also(unit, cat)` may name further categories a unit belongs to (a Wiki
// page whose targets lie in several components). A criterion then keeps a
// unit whose value or any `also` category is chosen; tally counts a unit only
// under its value, so such a dimension stays out of the filter column.
//
// Shared field. core.field is the field the filter column shows (one of
// core.fields, e.g. "Verlag"); core.setField(f) changes it. A panel about a
// single field follows it instead of adding its own field select.
//
// View state. core.view(name) and core.setView(name, value) keep a panel's
// own state (a colouring, a counting unit) in the URL so a reload restores it.
// Use one short German parameter name per state and never "k", "merkmal" or
// "einheit"; value null removes it. setView notifies with reason "view".
//
// Notification. core.subscribe(fn) calls fn({ reason }) after every change,
// reason "criteria", "field", "view" or "register"; it returns an unsubscribe
// function. Redraw from the core's state in fn; do not toggle inside it.
//
// Opening a unit. core.open(u, opener) shows the unit's source text and
// proposed print links in the dialog over the dashboard and returns focus to
// `opener` (the element the person used) when it closes.
//
// Numbers on demand. core.showTip(target, lines) shows a tooltip at an
// element or at { x, y } in client coordinates, core.hideTip() hides it.
// Show it on pointer hover and on keyboard focus; a tap on a touch screen
// focuses or selects, so the same handlers serve touch.
// core.units(n, side) formats "1.234 Wiki-Seiten" or "1 Druckobjekt",
// core.format(n) a bare number.
//
// Deep page. core.deepLink(page, extra) returns the URL of bestand.html,
// felder.html or netz.html carrying the criteria that page understands, plus
// your own `extra` parameters ({ name: value }).
//
// A panel must not:
//   filter units itself or keep a selection of its own; every narrowing goes
//   through toggle or setChosen;
//   write core.selected, a dimension's values or location/history directly;
//   fetch cells.json again (core.data has it) or import another panel;
//   show more than one number at rest (the selection size in the panel's own
//   unit, in .panel-figure), or add Wiki pages and print objects into one;
//   add headings (the page has one heading level for its title), a select
//   (the page's two selects are taken), boxes inside boxes, legends as rows of
//   their own, or explanatory sentences; the key sits at the marks or in the
//   control, and counts appear on hover, focus or selection;
//   make the document, the slot or the body scroll;
//   draw a proposal as strong as a decision, an LLM value stronger than a
//   rule value, or a gap as if it held a value;
//   style anything outside its own root (prefix classes with its name).
// On a load failure write one short sentence into .panel-body and stop.
//
// Budget. The density check (work profile, 1280 x 800) allows the whole first
// screen 70 text elements, 45 controls and 12 text styles, and the four panels
// with the filter column and header use the text elements up to that limit.
// A label a panel adds is therefore paid for by one it removes (SVG text
// counts; focusable SVG marks with a roving tabindex add no controls), and a
// panel reuses the styles in place: chart labels 12px in --ink, the figure as
// .panel-figure sets it. The colour roles stand at ROLES in unit-model.js.
import { count, dimensions, fieldLabel, SOURCES, unitHelpers } from "./unit-model.js";

const RESERVED = new Set(["k", "merkmal", "einheit"]);
// Criteria each deep page reads from its URL. bestand.html shares the
// dimensions and so every built-in criterion; felder.html reads the field and
// one page function.
const KIND_KEYS = ["edition-page", "work-hub", "author-page", "other", "undetermined"];

export async function loadCore(url = "cells.json") {
  const response = await fetch(url);
  if (!response.ok) throw new Error(response.status);
  return createCore(await response.json(), new URLSearchParams(location.search));
}

export function createCore(data, params) {
  const wikiCount = data.wiki.id.length;
  const total = wikiCount + data.print.id.length;
  const builtIn = dimensions(data, total, wikiCount);
  const dims = new Map(builtIn);
  const helpers = unitHelpers(data, builtIn);
  const source = helpers.source;
  const selected = new Uint8Array(total).fill(1);
  const criteria = new Map();
  const pending = new Map();
  const listeners = new Set();
  const views = new Map();
  let field = data.fields.includes(params.get("merkmal")) ? params.get("merkmal") : "Verlag";
  let opener = () => {};
  let range = null;

  for (const item of params.getAll("k")) {
    const [key, values] = item.split(":");
    const cats = (values || "").split(".").map(Number).filter(Number.isInteger);
    if (cats.length) pending.set(key, cats);
  }
  for (const [name, value] of params)
    if (!RESERVED.has(name)) views.set(name, value);
  for (const key of dims.keys()) adopt(key);

  // Move a URL criterion onto its dimension once the dimension exists.
  function adopt(key) {
    const cats = pending.get(key);
    const dim = dims.get(key);
    if (!cats || !dim) return;
    pending.delete(key);
    const valid = cats.filter((cat) => cat >= 0 && cat < dim.cats.length);
    if (valid.length) criteria.set(key, new Set(valid));
  }

  function passes(unit, except) {
    if (range && !range.has(unit)) return false;
    const skip = except === undefined ? [] : [].concat(except);
    for (const [key, chosen] of criteria) {
      if (skip.includes(key)) continue;
      const dim = dims.get(key);
      if (chosen.has(dim.values[unit])) continue;
      if (!dim.also || ![...chosen].some((cat) => dim.also(unit, cat))) return false;
    }
    return true;
  }

  function recompute() {
    for (let unit = 0; unit < total; unit++) selected[unit] = passes(unit) ? 1 : 0;
  }

  function persist() {
    const url = new URL(location.href);
    url.searchParams.delete("k");
    url.searchParams.delete("merkmal");
    for (const name of [...url.searchParams.keys()])
      if (!RESERVED.has(name)) url.searchParams.delete(name);
    for (const [key, chosen] of criteria)
      url.searchParams.append("k", key + ":" + [...chosen].sort((a, b) => a - b).join("."));
    for (const [key, cats] of pending) url.searchParams.append("k", key + ":" + cats.join("."));
    if (field !== "Verlag") url.searchParams.set("merkmal", field);
    for (const [name, value] of views) url.searchParams.set(name, value);
    history.replaceState(null, "", url);
  }

  let batching = 0;
  let deferred = null;
  function notify(reason) {
    if (batching) {
      deferred = deferred && deferred !== reason ? "criteria" : reason;
      return;
    }
    if (reason === "criteria" || reason === "register") recompute();
    persist();
    for (const fn of [...listeners]) fn({ reason });
  }

  function tally(key, except = key) {
    const dim = dims.get(key);
    const rows = dim.cats.map(() => [0, 0]);
    for (let unit = 0; unit < total; unit++)
      if (passes(unit, except)) rows[dim.values[unit]][unit < wikiCount ? 0 : 1]++;
    return rows;
  }

  let tip = null;
  function showTip(target, lines) {
    if (!tip) {
      tip = document.createElement("div");
      tip.className = "dash-tip";
      tip.setAttribute("role", "status");
      document.body.append(tip);
    }
    tip.replaceChildren(
      ...lines.map((line, index) => {
        const el = document.createElement(index ? "span" : "strong");
        el.textContent = line;
        return el;
      }),
    );
    tip.hidden = false;
    const box =
      target instanceof Element
        ? target.getBoundingClientRect()
        : { left: target.x, right: target.x, top: target.y, bottom: target.y };
    const width = tip.offsetWidth;
    const height = tip.offsetHeight;
    let left = Math.min(box.left, innerWidth - width - 6);
    let top = box.bottom + 8;
    if (top + height > innerHeight - 4) top = box.top - height - 8;
    tip.style.left = Math.max(4, left) + "px";
    tip.style.top = Math.max(4, top) + "px";
  }

  const core = {
    data,
    total,
    wikiCount,
    SOURCES,
    fields: data.fields,
    side: (unit) => (unit < wikiCount ? 0 : 1),
    source: (unit) => source[unit],
    title: helpers.title,
    meta: helpers.meta,
    year: helpers.year,
    key: helpers.key,
    fromKey: helpers.fromKey,
    helpers,
    selected,
    isSelected: (unit) => selected[unit] === 1,
    passes,
    tally,
    size() {
      const sizes = [0, 0];
      for (let unit = 0; unit < total; unit++) sizes[unit < wikiCount ? 0 : 1] += selected[unit];
      return sizes;
    },
    dims: () => [...dims.values()],
    dim: (key) => dims.get(key),
    chosen: (key) => criteria.get(key),
    criteria: () => [...criteria].map(([key, chosen]) => [key, new Set(chosen)]),
    toggle(key, cat) {
      if (!dims.get(key)?.cats[cat]) throw new Error("Unknown category " + key + ":" + cat);
      const chosen = criteria.get(key) || new Set();
      if (chosen.has(cat)) chosen.delete(cat);
      else chosen.add(cat);
      if (chosen.size) criteria.set(key, chosen);
      else criteria.delete(key);
      notify("criteria");
    },
    setChosen(key, cats) {
      const dim = dims.get(key);
      if (!dim) throw new Error("Unknown dimension " + key);
      const valid = (cats || []).filter((cat) => dim.cats[cat]);
      if (valid.length) criteria.set(key, new Set(valid));
      else criteria.delete(key);
      notify("criteria");
    },
    clear() {
      criteria.clear();
      pending.clear();
      range = null;
      notify("criteria");
    },
    restrict(units) {
      range = units?.size ? new Set(units) : null;
      notify("criteria");
    },
    restricted: () => range,
    batch(fn) {
      batching++;
      try {
        fn();
      } finally {
        batching--;
      }
      if (!batching && deferred) {
        const reason = deferred;
        deferred = null;
        notify(reason);
      }
    },
    style(href) {
      if (document.querySelector(`link[href="${CSS.escape(href)}"]`)) return Promise.resolve();
      return new Promise((resolve, reject) => {
        const link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = href;
        link.onload = resolve;
        link.onerror = reject;
        document.head.append(link);
      });
    },
    register(dim) {
      if (!/^[a-z][a-z0-9-]*$/.test(dim.key) || dims.has(dim.key))
        throw new Error("Dimension key taken or malformed: " + dim.key);
      const typed = dim.values instanceof Uint8Array || dim.values instanceof Uint16Array;
      if (!typed || dim.values.length !== total)
        throw new Error("Dimension " + dim.key + " needs a Uint8Array or Uint16Array over all units");
      for (const value of dim.values)
        if (!dim.cats[value]) throw new Error("Dimension " + dim.key + " has an unknown category " + value);
      dims.set(dim.key, dim);
      adopt(dim.key);
      notify("register");
    },
    get field() {
      return field;
    },
    setField(next) {
      if (!data.fields.includes(next) || next === field) return;
      field = next;
      notify("field");
    },
    fieldLabel,
    view: (name) => views.get(name) ?? null,
    setView(name, value) {
      if (RESERVED.has(name)) throw new Error("Reserved parameter " + name);
      if (value === null || value === undefined || value === "") views.delete(name);
      else views.set(name, String(value));
      notify("view");
    },
    subscribe(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    open: (unit, from) => opener(unit, from),
    // dashboard.js installs the dialog; panels call core.open.
    setOpener(fn) {
      opener = fn;
    },
    showTip,
    hideTip() {
      if (tip) tip.hidden = true;
    },
    format: (n) => count.format(n),
    units: (n, side) =>
      count.format(n) +
      " " +
      (side ? (n === 1 ? "Druckobjekt" : "Druckobjekte") : n === 1 ? "Wiki-Seite" : "Wiki-Seiten"),
    deepLink(page, extra = {}) {
      const url = new URL(page, location.href);
      if (page === "bestand.html") {
        for (const [key, chosen] of criteria)
          if (builtIn.has(key)) url.searchParams.append("k", key + ":" + [...chosen].join("."));
        if (field !== "Verlag") url.searchParams.set("merkmal", field);
      } else if (page === "felder.html") {
        url.searchParams.set("merkmal", field);
        const kinds = [...(criteria.get("gliederung") || [])];
        if (kinds.length === 1 && kinds[0] < KIND_KEYS.length)
          url.searchParams.set("seite", KIND_KEYS[kinds[0]]);
      }
      for (const [name, value] of Object.entries(extra))
        if (value !== null && value !== undefined) url.searchParams.set(name, value);
      return url.pathname.split("/").pop() + url.search;
    },
  };
  recompute();
  persist();
  return core;
}
