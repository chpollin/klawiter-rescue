// Dashboard: one fixed screen with the filter column on the left and four
// panels of equal rank. The selection core (units.js) holds every criterion;
// the filter column and the panels only toggle categories through it. The
// panel contract stands at the top of units.js.
import { loadCore } from "./units.js";
import { createUnitDetail } from "./unit-detail.js";
import { mountFilterColumn } from "./filter-column.js";
import { node } from "./unit-model.js";

const $ = (id) => document.getElementById(id);
// The Bestand panel divides its columns by the view state "farbe", and its
// named segments filter that dimension; the filter column leaves out the rows
// of that dimension rather than repeat them (the field keeps its select).
const DEFAULT_COLOR = "typ";
// Quelle and Zeitraum are filtered in the Zeit panel, whose rows and columns
// are those categories, so the column does not repeat them. The filter column
// itself is filter-column.js, shared with bestand.html.
const FILTER_DIMS = ["typ", "abgleich", "seite", "feld"];

main();

async function main() {
  let core;
  try {
    core = await loadCore();
  } catch {
    $("dash-status").textContent = "Der Bestand konnte nicht geladen werden.";
    return;
  }
  $("dash-status").hidden = true;
  $("dash").hidden = false;
  filters(core);
  dialog(core);
  await Promise.all([...document.querySelectorAll(".panel")].map((root) => mountPanel(root, core)));
}

async function mountPanel(root, core) {
  const name = root.dataset.panel;
  let module;
  try {
    module = await import("./panel-" + name + ".js");
  } catch {
    // A panel not yet built keeps its title link to the deep page and stays empty.
    const title = root.querySelector(".panel-title");
    const page = title.getAttribute("href");
    const relink = () => (title.href = core.deepLink(page));
    relink();
    core.subscribe(relink);
    return;
  }
  try {
    await module.mount(root, core);
  } catch (error) {
    console.error(error);
    root.querySelector(".panel-body").replaceChildren(node("p", "Dieser Bereich konnte nicht geladen werden.", "panel-error"));
  }
}

function filters(core) {
  mountFilterColumn(core, {
    groups: FILTER_DIMS,
    colored: "hide",
    colorKey() {
      const value = core.view("farbe") || DEFAULT_COLOR;
      return value === "feld" ? "feld-" + core.field : value;
    },
  });
}

function dialog(core) {
  const box = $("unit-dialog");
  const els = {
    title: $("unit-title"),
    meta: $("unit-meta"),
    open: $("unit-open"),
    fields: $("unit-fields"),
    text: $("unit-text"),
    links: $("unit-links"),
  };
  let returnTo = null;
  const detail = createUnitDetail(core.data, core.helpers, els, {
    onUnit: (unit) => show(unit),
  });
  function setParam(key) {
    const url = new URL(location.href);
    if (key) url.searchParams.set("einheit", key);
    else url.searchParams.delete("einheit");
    history.replaceState(null, "", url);
  }
  async function show(unit) {
    if (!box.open) box.showModal();
    setParam(core.key(unit));
    $("unit-holdings").href = "bestand.html?einheit=" + encodeURIComponent(core.key(unit));
    await detail.show(unit);
    $("unit-close").focus();
  }
  core.setOpener((unit, from) => {
    returnTo = from || document.activeElement;
    show(unit);
  });
  box.addEventListener("close", () => {
    setParam(null);
    const target = returnTo;
    returnTo = null;
    if (target?.isConnected) target.focus();
  });
  new ResizeObserver(() => box.open && detail.relink()).observe(box);
  const wanted = core.fromKey(new URLSearchParams(location.search).get("einheit"));
  if (wanted !== undefined) core.open(wanted, null);
}
