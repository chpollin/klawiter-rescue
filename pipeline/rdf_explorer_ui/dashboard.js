// Dashboard: one fixed screen with the filter column on the left and four
// panels of equal rank. The selection core (units.js) holds every criterion;
// the filter column and the panels only toggle categories through it. The
// panel contract stands at the top of units.js.
import { loadCore } from "./units.js";
import { createUnitDetail } from "./unit-detail.js";
import { node } from "./unit-model.js";

const $ = (id) => document.getElementById(id);
// The Bestand panel colours its cells by the view state "farbe"; the filter
// column then carries that dimension's colours as the legend.
const DEFAULT_COLOR = "typ";
// Quelle and Zeitraum are filtered in the Zeit panel, whose rows and columns
// are those categories, so the column does not repeat them.
const FILTER_DIMS = ["typ", "abgleich", "feld"];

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
  const dimKey = (name) => (name === "feld" ? "feld-" + core.field : name);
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
    } else {
      const label = node("span", core.dim(name).label);
      label.id = "filter-" + name;
      head.append(label);
      group.setAttribute("aria-labelledby", label.id);
    }
    group.append(head);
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
    return lines;
  }

  function draw() {
    const colored = colorKey();
    for (const entry of groups) {
      const dim = core.dim(dimKey(entry.name));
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
          const row = node("button", undefined, "filter-row");
          row.type = "button";
          row.dataset.key = dim.key;
          row.dataset.cat = cat;
          row.id = "f-" + dim.key + "-" + cat;
          const label = node("span", category.label, "filter-label");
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
        row.classList.toggle("is-colored", colored === dim.key && Boolean(category.color));
        row.dataset.mark = category.mark || "";
        row.style.setProperty("--fill", category.color || "transparent");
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

  function drawCriteria() {
    const list = $("criteria");
    const focused = document.activeElement?.closest?.("#criteria") ? document.activeElement.dataset.key : null;
    list.replaceChildren();
    for (const [key, chosen] of core.criteria()) {
      const dim = core.dim(key);
      const chip = node("button");
      chip.type = "button";
      chip.dataset.key = key;
      chip.append(
        node("span", (dim.short || dim.label) + ": "),
        node(
          "strong",
          [...chosen]
            .sort((a, b) => a - b)
            .map((cat) => dim.cats[cat].label)
            .join(" oder "),
        ),
        node("span", " ×"),
      );
      chip.lastChild.setAttribute("aria-hidden", "true");
      chip.setAttribute("aria-label", (dim.short || dim.label) + " als Kriterium entfernen");
      chip.onclick = () => {
        core.setChosen(key, null);
        ($("criteria").querySelector("button") || $("filter-dims").querySelector("button"))?.focus();
      };
      list.append(chip);
    }
    if (focused) list.querySelector(`[data-key="${CSS.escape(focused)}"]`)?.focus();
    $("criteria-clear").hidden = core.criteria().length < 2;
  }
  $("criteria-clear").onclick = () => {
    core.clear();
    $("filter-dims").querySelector("button")?.focus();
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
