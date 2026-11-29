// Dashboard: one fixed screen with the filter column on the left and four
// panels of equal rank. The selection core (units.js) holds every criterion;
// the filter column and the panels only toggle categories through it. The
// panel contract stands at the top of units.js.
import { loadCore } from "./units.js";
import { createUnitDetail } from "./unit-detail.js";
import { node } from "./unit-model.js";

const $ = (id) => document.getElementById(id);
// The Bestand panel divides its columns by the view state "farbe", and its
// named segments filter that dimension; the filter column leaves out the rows
// of that dimension rather than repeat them (the field keeps its select).
const DEFAULT_COLOR = "typ";
// Quelle and Zeitraum are filtered in the Zeit panel, whose rows and columns
// are those categories, so the column does not repeat them. "seite" shows the
// page-function categories of the built-in dimension gliederung, so its
// criteria keep the address form k=gliederung:<cat> of the holdings page.
const FILTER_DIMS = ["typ", "abgleich", "seite", "feld"];
const PAGE_FUNCTIONS = 5;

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
  const box = $("filter-dims");
  const colorKey = () => {
    const value = core.view("farbe") || DEFAULT_COLOR;
    return value === "feld" ? "feld-" + core.field : value;
  };
  const dimKey = (name) =>
    name === "feld" ? "feld-" + core.field : name === "seite" ? "gliederung" : name;
  const groups = FILTER_DIMS.map((name) => {
    const group = node("div", undefined, "filter-dim");
    group.setAttribute("role", "group");
    const head = node("div", undefined, "filter-name");
    if (name === "feld") {
      const pick = node("select");
      pick.setAttribute("aria-label", "Feld wählen");
      for (const field of core.fields)
        pick.add(new Option("Feld " + core.fieldLabel(field), field, false, field === core.field));
      pick.onchange = () => core.setField(pick.value);
      head.append(pick);
      group.setAttribute("aria-label", "Zustand eines Felds");
    } else if (name === "seite" || name === "typ") {
      // The rows name page functions and types themselves; the group keeps its
      // name for assistive technology only, which the text budget of the screen asks.
      group.setAttribute("aria-label", name === "seite" ? "Seitenfunktion" : "Typ");
    } else {
      const label = node("span", core.dim(name).label);
      label.id = "filter-" + name;
      head.append(label);
      group.setAttribute("aria-labelledby", label.id);
    }
    if (head.childElementCount) group.append(head);
    box.append(group);
    return { name, group, rows: [] };
  });

  // Which sources each category occurs in, once per dimension: a category
  // that only Wiki pages can hold shows no print bar and no print count.
  const presence = new Map();
  const occurs = (dim) => {
    if (!presence.has(dim.key)) {
      const seen = dim.cats.map(() => [false, false]);
      dim.values.forEach((v, u) => (seen[v][u < core.wikiCount ? 0 : 1] = true));
      presence.set(dim.key, seen);
    }
    return presence.get(dim.key);
  };

  function tipLines(dim, cat, tally) {
    const lines = [dim.cats[cat].label];
    for (const side of [0, 1]) if (occurs(dim)[cat][side]) lines.push(core.units(tally[cat][side], side));
    if (dim.cats[cat].note) lines.push(dim.cats[cat].note);
    return lines;
  }

  function draw() {
    const colored = colorKey();
    for (const entry of groups) {
      const dim = core.dim(dimKey(entry.name));
      const hidden = colored === dim.key;
      entry.group.classList.toggle("is-colored", hidden);
      if (hidden && entry.name !== "feld") {
        entry.group.hidden = true;
        continue;
      }
      entry.group.hidden = false;
      const tally = core.tally(dim.key);
      // Wiki pages and print objects each have their own denominator; no bar adds the two.
      const sums = [0, 1].map((side) => tally.reduce((n, row) => n + row[side], 0));
      const chosen = core.chosen(dim.key);
      const seen = occurs(dim);
      if (entry.key !== dim.key) {
        for (const row of entry.rows) row.remove();
        entry.rows = [];
        entry.key = dim.key;
        for (const [cat, category] of dim.cats.entries()) {
          if (category.inapplicable || (!seen[cat][0] && !seen[cat][1])) continue;
          if (entry.name === "seite" && cat >= PAGE_FUNCTIONS) continue;
          const row = node("button", undefined, "filter-row");
          row.type = "button";
          row.dataset.key = dim.key;
          row.dataset.cat = cat;
          row.id = "f-" + dim.key + "-" + cat;
          // The text truncates with an ellipsis; the button keeps the full name.
          const label = node("span", undefined, "filter-label");
          label.append(node("span", category.label));
          row.append(label, node("span", undefined, "filter-bar"), node("span", undefined, "filter-bar"));
          row.onclick = () => core.toggle(row.dataset.key, Number(row.dataset.cat));
          const show = () => {
            const current = core.dim(row.dataset.key);
            core.showTip(row, tipLines(current, Number(row.dataset.cat), core.tally(current.key)));
          };
          row.addEventListener("pointerenter", show);
          row.addEventListener("focus", show);
          row.addEventListener("pointerleave", () => core.hideTip());
          row.addEventListener("blur", () => core.hideTip());
          // A hairline parts the categories only Wiki pages hold from those only print objects hold.
          const previous = entry.rows.at(-1);
          if (previous && seen[cat][1] && !seen[cat][0] && !seen[previous.dataset.cat][1])
            row.classList.add("side-break");
          entry.group.append(row);
          entry.rows.push(row);
        }
      }
      for (const row of entry.rows) {
        const cat = Number(row.dataset.cat);
        const category = dim.cats[cat];
        row.setAttribute("aria-pressed", String(Boolean(chosen?.has(cat))));
        row.hidden = hidden;
        const bars = row.querySelectorAll(".filter-bar");
        for (const side of [0, 1]) {
          // Keep the grid column of an absent bar, so both bar columns stay aligned.
          bars[side].style.visibility = seen[cat][side] ? "" : "hidden";
          bars[side].style.setProperty("--w", (sums[side] ? (100 * tally[cat][side]) / sums[side] : 0) + "%");
        }
      }
    }
    drawCriteria();
  }

  const firstRow = () => $("filter-dims").querySelector(".filter-dim:not([hidden]) .filter-row:not([hidden])");
  const more = $("criteria-more");
  const holder = document.querySelector(".filter-criteria");
  // One criterion stands as a chip in the head line; two or more fold into a
  // count that opens all of them over the filter rows, so the column never grows.
  function setOpen(open) {
    holder.classList.toggle("is-open", open);
    more.setAttribute("aria-expanded", String(open));
  }
  function drawCriteria() {
    const list = $("criteria");
    const focused = document.activeElement?.closest?.("#criteria") ? document.activeElement.dataset.key : null;
    list.replaceChildren();
    const criteria = core.criteria();
    for (const [key, chosen] of criteria) {
      const dim = core.dim(key);
      // Page functions are the Wiki part of gliederung and keep their own name.
      const kinds = key === "gliederung" && [...chosen].every((cat) => cat < PAGE_FUNCTIONS);
      const name = (kinds ? "Seitenfunktion" : dim.short || dim.label) + ": ";
      const value = [...chosen]
        .sort((a, b) => a - b)
        .map((cat) => dim.cats[cat].label)
        .join(" oder ");
      const chip = node("button");
      chip.type = "button";
      chip.dataset.key = key;
      chip.title = name + value;
      chip.append(node("span", name), node("strong", value), node("span", " ×"));
      chip.lastChild.setAttribute("aria-hidden", "true");
      chip.setAttribute("aria-label", name + value + ", als Kriterium entfernen");
      chip.onclick = () => {
        core.setChosen(key, null);
        ($("criteria").querySelector("button") || (more.hidden ? null : more) || firstRow())?.focus();
      };
      list.append(chip);
    }
    if (focused) list.querySelector(`[data-key="${CSS.escape(focused)}"]`)?.focus();
    holder.classList.toggle("is-folded", criteria.length > 1);
    more.hidden = criteria.length < 2;
    more.textContent = core.format(criteria.length) + " Kriterien";
    more.setAttribute("aria-label", core.format(criteria.length) + " aktive Kriterien zeigen");
    $("criteria-clear").hidden = criteria.length < 2;
    if (criteria.length < 2) setOpen(false);
  }
  more.onclick = () => {
    const open = !holder.classList.contains("is-open");
    setOpen(open);
    if (open) $("criteria").querySelector("button")?.focus();
  };
  holder.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !holder.classList.contains("is-open")) return;
    event.stopPropagation();
    setOpen(false);
    more.focus();
  });
  document.addEventListener("pointerdown", (event) => {
    if (!holder.contains(event.target)) setOpen(false);
  });
  $("criteria-clear").onclick = () => {
    core.clear();
    firstRow()?.focus();
  };

  core.subscribe(draw);
  draw();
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
