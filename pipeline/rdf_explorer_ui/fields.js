// Felder: three views of one subject, the fields of the records. Weg draws the
// route of a field to the TEI, Kombinationen the exact patterns of occupied
// fields per Wiki page, Quellen the book fields of Wiki and the three print
// volumes by period. The views share one field and one page function, which
// this shell owns; each view keeps its own state in its own address parameters,
// so a reload or a link restores every view at once. A view module exports
// mount(page) and returns { render() }; it is loaded when first shown and
// redrawn whenever the shared selection changes while it is visible.

const $ = (id) => document.getElementById(id);
const VIEWS = {
  weg: () => import("./field-route.js"),
  kombinationen: () => import("./field-combinations.js"),
  quellen: () => import("./comparison.js"),
};
export const KINDS = {
  "edition-page": "Ausgabenseiten",
  "work-hub": "Werkübersichten",
  "author-page": "Autorenseiten",
  other: "Sonstige Seiten",
  undetermined: "Unbestimmte Seitenfunktion",
};
// Field keys of the flat RDF export, in the order of overview.json and fields.json.
export const FIELDS = ["Jahr", "Sprache", "Verlag", "Übersetzer", "Ort", "Seitenzahl"];
export const fieldLabel = (field) => (field === "Seitenzahl" ? "Umfang" : field);
export const count = new Intl.NumberFormat("de");
export const percent = new Intl.NumberFormat("de", { style: "percent", maximumFractionDigits: 1 });

const params = new URLSearchParams(location.search);
const state = {
  view: Object.hasOwn(VIEWS, params.get("ansicht")) ? params.get("ansicht") : "weg",
  field: FIELDS.includes(params.get("merkmal")) ? params.get("merkmal") : "",
  kind: Object.hasOwn(KINDS, params.get("seite")) ? params.get("seite") : "",
};
const mounted = new Map();
const tip = $("fv-tip");

const page = {
  get field() {
    return state.field;
  },
  get kind() {
    return state.kind;
  },
  get view() {
    return state.view;
  },
  param: (name) => params.get(name),
  // A view's own parameter; null or "" removes it.
  setParam(name, value) {
    if (value === null || value === undefined || value === "") params.delete(name);
    else params.set(name, String(value));
    persist();
  },
  setField(field) {
    state.field = FIELDS.includes(field) ? field : "";
    shared();
  },
  setTotal(text) {
    $("field-total").textContent = text;
  },
  // Numbers on demand: shown on hover and on keyboard focus, so a tap on a
  // touch screen, which focuses, shows them as well.
  showTip(target, lines) {
    tip.replaceChildren(
      ...lines.map((line, index) => {
        const el = document.createElement(index ? "span" : "strong");
        el.textContent = line;
        return el;
      }),
    );
    tip.hidden = false;
    const box = target.getBoundingClientRect();
    const left = Math.min(box.left + box.width / 2 - tip.offsetWidth / 2, innerWidth - tip.offsetWidth - 4);
    const above = box.top - tip.offsetHeight - 6;
    tip.style.left = Math.max(4, left) + scrollX + "px";
    tip.style.top = (above > 4 ? above : box.bottom + 6) + scrollY + "px";
  },
  hideTip() {
    tip.hidden = true;
  },
};

function persist() {
  params.delete("ansicht");
  params.delete("merkmal");
  params.delete("seite");
  const url = new URL(location.href);
  url.search = "";
  if (state.view !== "weg") url.searchParams.set("ansicht", state.view);
  if (state.field) url.searchParams.set("merkmal", state.field);
  if (state.kind) url.searchParams.set("seite", state.kind);
  for (const [name, value] of params) url.searchParams.append(name, value);
  history.replaceState(null, "", url);
}

const fieldSelect = $("field-select");
fieldSelect.add(new Option("Alle sechs Felder", ""));
for (const field of FIELDS) fieldSelect.add(new Option(fieldLabel(field), field));
const kindSelect = $("kind-select");
kindSelect.add(new Option("Alle Seitenfunktionen", ""));
// The select names the page function already, so its last option can be short.
for (const [kind, label] of Object.entries(KINDS))
  kindSelect.add(new Option(kind === "undetermined" ? "Unbestimmt" : label, kind));
const tabs = [...document.querySelectorAll('[role="tab"]')];

function shared() {
  fieldSelect.value = state.field;
  kindSelect.value = state.kind;
  persist();
  mounted.get(state.view)?.then((view) => view?.render());
}

async function show(name, focus = false) {
  state.view = name;
  for (const tab of tabs) {
    const active = tab.dataset.view === name;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    $(tab.getAttribute("aria-controls")).hidden = !active;
  }
  $("field-total").parentElement.dataset.view = name;
  for (const el of document.querySelectorAll("[data-for]"))
    el.hidden = !el.dataset.for.split(" ").includes(name);
  if (focus) $("tab-" + name).focus();
  page.setTotal("");
  page.hideTip();
  persist();
  if (!mounted.has(name)) {
    const root = $("view-" + name);
    const status = root.querySelector(".fv-status");
    mounted.set(
      name,
      VIEWS[name]()
        .then((module) => module.mount(page, root))
        .then((view) => {
          status.hidden = true;
          root.querySelector(".fv-body").hidden = false;
          return view;
        })
        .catch(() => {
          status.textContent = "Diese Ansicht konnte nicht geladen werden.";
          return null;
        }),
    );
  }
  const view = await mounted.get(name);
  if (state.view === name) view?.render();
}

for (const tab of tabs) {
  tab.addEventListener("click", () => show(tab.dataset.view));
  tab.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const next = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length];
    show(next.dataset.view, true);
  });
}
fieldSelect.onchange = () => page.setField(fieldSelect.value);
kindSelect.onchange = () => {
  state.kind = kindSelect.value;
  shared();
};
addEventListener("scroll", () => page.hideTip(), { passive: true });

fieldSelect.value = state.field;
kindSelect.value = state.kind;
show(state.view);
