// Kombinationen, a view of felder.html: the exact combinations of occupied
// fields. They partition the Wiki pages of the selected page function, the
// combination without any field included, so the bars add up to the one total
// the view states. The print choice restricts the pages to those a print
// object with one or with several proposed targets reaches, and the occupancy
// choice keeps the combinations with or without the chosen field while the
// shares keep the whole selection as their denominator.
import { count, fieldLabel, FIELDS } from "./fields.js";
import { drawPatterns } from "./field-patterns.js";

const $ = (id) => document.getElementById(id);
const SCOPES = ["one", "many"];

export async function mount(page) {
  const response = await fetch("overview.json");
  if (!response.ok) throw new Error(response.status);
  const data = await response.json();
  // overview.json orders its fields as the flat export does; the bits follow it.
  if (data.fields.join() !== FIELDS.join()) throw new Error("Unexpected field order");
  const host = $("combinations");
  const state = {
    druck: SCOPES.includes(page.param("druck")) ? page.param("druck") : "all",
    belegung: ["with", "without"].includes(page.param("belegung")) ? page.param("belegung") : "",
  };

  // The partition of the selected pages, checked before anything is drawn.
  function partition() {
    const scope = data.scopes[state.druck];
    const sections = page.kind ? [scope[page.kind]].filter(Boolean) : Object.values(scope);
    const masks = new Map();
    let total = 0;
    for (const section of sections) {
      total += section.total;
      for (const [mask, n] of Object.entries(section.combinations))
        masks.set(Number(mask), (masks.get(Number(mask)) || 0) + n);
    }
    const sum = [...masks.values()].reduce((a, b) => a + b, 0);
    if (sum !== total) throw new Error("Combinations do not partition the pages");
    return { masks, total };
  }

  function render() {
    for (const key of SCOPES) $("druck-" + key).setAttribute("aria-pressed", String(state.druck === key));
    const field = page.field;
    const bit = field ? 1 << FIELDS.indexOf(field) : 0;
    const name = fieldLabel(field);
    for (const [key, word] of [
      ["with", "mit "],
      ["without", "ohne "],
    ]) {
      const button = $("belegung-" + key);
      button.textContent = word + name;
      button.setAttribute("aria-pressed", String(state.belegung === key));
    }
    $("belegung-with").parentElement.hidden = !field;
    let parts;
    try {
      parts = partition();
    } catch {
      host.replaceChildren();
      page.setTotal("Die Feldkombinationen gehen nicht auf.");
      return;
    }
    const keep = ([mask]) => !field || !state.belegung || Boolean(mask & bit) === (state.belegung === "with");
    const patterns = [...parts.masks]
      .filter(keep)
      .sort(([a, n], [b, m]) => m - n || a - b)
      .map(([mask, n]) => ({ mask, n }));
    const shown = patterns.reduce((sum, p) => sum + p.n, 0);
    const pages = (n) => count.format(n) + (n === 1 ? " Wiki-Seite" : " Wiki-Seiten");
    page.setTotal(shown === parts.total ? pages(parts.total) : count.format(shown) + " von " + pages(parts.total));
    if (!patterns.length) {
      host.replaceChildren();
      host.removeAttribute("height");
      host.setAttribute("viewBox", "0 0 300 30");
      const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
      text.setAttribute("y", 20);
      text.textContent = "Keine Wiki-Seiten in dieser Auswahl.";
      host.append(text);
      return;
    }
    drawPatterns(host, page, {
      fields: FIELDS.map(fieldLabel),
      patterns,
      has: (mask, i) => Boolean(mask & (1 << i)),
      total: parts.total,
      unit: pages,
      highlight: field ? FIELDS.indexOf(field) : -1,
      // The bars take the height the first screen leaves under the controls.
      barsH: Math.max(170, Math.min(340, innerHeight - host.getBoundingClientRect().top - scrollY - FIELDS.length * 22 - 40)),
    });
  }

  for (const key of SCOPES)
    $("druck-" + key).onclick = () => {
      state.druck = state.druck === key ? "all" : key;
      page.setParam("druck", state.druck === "all" ? null : state.druck);
      render();
    };
  for (const key of ["with", "without"])
    $("belegung-" + key).onclick = () => {
      state.belegung = state.belegung === key ? "" : key;
      page.setParam("belegung", state.belegung);
      render();
    };
  let lastWidth = null;
  new ResizeObserver(() => {
    const width = host.parentElement.clientWidth;
    if (!width || width === lastWidth) return;
    lastWidth = width;
    render();
  }).observe(host.parentElement);
  return { render };
}
