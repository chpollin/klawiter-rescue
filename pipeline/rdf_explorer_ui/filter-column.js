// Filter column shared by the dashboard and bestand.html. Each dimension is
// one line at rest: its name and a strip with one switch per category, whose
// two small bars show the Wiki pages and the print objects the category holds
// (each side against its own largest category). A line opens into one row per
// category with the name and two bars against the side's total. A line whose
// dimension carries a criterion stays open, so what is in use never sits in a
// closed line; any other line opens and closes by its name. Counts appear on
// hover or focus. The head line holds the active criteria.
//
// The switches of one line are one tab stop (roving tabindex): arrow keys move,
// Enter or Space switches. They are elements with role="button" rather than
// <button>, like the focusable marks of the dashboard panels, so the strips do
// not multiply the controls of the first screen; every switch keeps its name,
// its pressed state and its tooltip.
//
// mountFilterColumn(core, { groups, colorKey, colored })
//   groups   names of the groups in order: a built-in dimension key ("quelle",
//            "abgleich", "zeit", "typ", "text"), "feld" for the state of the
//            field of the core (its line carries the field select), "seite" for
//            the page functions and "teil" for the print sections, the two
//            parts of the dimension gliederung, so their criteria keep the
//            address form k=gliederung:<cat>.
//   colorKey function returning the key of the dimension that colours the
//            page's main figure, or null.
//   colored  "hide" leaves that dimension's switches out, because the figure
//            or its key names and switches its categories already.
// The markup is that of the two pages: #filter-dims for the groups, and in
// the head line #criteria, #criteria-more, #criteria-clear inside .filter-criteria.
import { node } from "./unit-model.js";

const PAGE_FUNCTIONS = 5;
const GROUP_LABELS = { seite: "Seitenfunktion", teil: "Teil im Druck" };

export function mountFilterColumn(core, { groups: names, colorKey = () => null, colored = "hide" }) {
  const $ = (id) => document.getElementById(id);
  const box = $("filter-dims");
  const opened = new Set();
  const dimKey = (name) =>
    name === "feld"
      ? "feld-" + core.field
      : name === "seite" || name === "teil"
        ? "gliederung"
        : name;
  const keeps = (name, cat) =>
    name === "seite" ? cat < PAGE_FUNCTIONS : name === "teil" ? cat >= PAGE_FUNCTIONS : true;
  const inUse = (entry) => {
    const chosen = core.chosen(dimKey(entry.name));
    return Boolean(chosen && [...chosen].some((cat) => keeps(entry.name, cat)));
  };

  const groups = names.map((name) => {
    const label = GROUP_LABELS[name] || core.dim(dimKey(name)).label;
    const group = node("div", undefined, "filter-dim");
    group.setAttribute("role", "group");
    const head = node("div", undefined, "filter-name");
    const toggle = node("button", undefined, "filter-toggle");
    toggle.type = "button";
    toggle.id = "filter-" + name;
    const rows = node("div", undefined, "filter-rows");
    rows.id = "filter-rows-" + name;
    rows.setAttribute("role", "toolbar");
    toggle.setAttribute("aria-controls", rows.id);
    head.append(toggle);
    let pick = null;
    if (name === "feld") {
      // The select names the field; the toggle is the chevron alone.
      toggle.setAttribute("aria-label", "Zustände des Felds als Zeilen");
      pick = node("select");
      pick.setAttribute("aria-label", "Feld wählen");
      pick.onchange = () => core.setField(pick.value);
      head.append(pick);
      group.setAttribute("aria-label", "Zustand eines Felds");
      rows.setAttribute("aria-label", "Zustand des Felds");
    } else {
      toggle.append(node("span", label));
      group.setAttribute("aria-labelledby", toggle.id);
      rows.setAttribute("aria-label", label);
    }
    group.append(head, rows);
    box.append(group);
    const entry = { name, group, rows, toggle, pick, items: [], key: null };
    toggle.onclick = () => {
      if (inUse(entry)) return;
      if (opened.has(name)) opened.delete(name);
      else opened.add(name);
      draw();
    };
    return entry;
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
    for (const side of [0, 1])
      if (occurs(dim)[cat][side]) lines.push(core.units(tally[cat][side], side));
    if (dim.cats[cat].note) lines.push(dim.cats[cat].note);
    return lines;
  }

  function buildRows(entry, dim) {
    entry.rows.replaceChildren();
    entry.items = [];
    entry.key = dim.key;
    const seen = occurs(dim);
    for (const [cat, category] of dim.cats.entries()) {
      if (category.inapplicable || (!seen[cat][0] && !seen[cat][1])) continue;
      if (!keeps(entry.name, cat)) continue;
      const row = node("span", undefined, "filter-row");
      row.setAttribute("role", "button");
      row.tabIndex = -1;
      row.dataset.key = dim.key;
      row.dataset.cat = cat;
      row.id = "f-" + dim.key + "-" + cat;
      const label = node("span", undefined, "filter-label");
      label.append(node("span", category.label));
      row.append(label, node("span", undefined, "filter-bar"), node("span", undefined, "filter-bar"));
      const show = () => {
        const current = core.dim(row.dataset.key);
        core.showTip(row, tipLines(current, Number(row.dataset.cat), core.tally(current.key)));
      };
      row.addEventListener("click", () => core.toggle(row.dataset.key, Number(row.dataset.cat)));
      row.addEventListener("pointerenter", show);
      row.addEventListener("focus", show);
      row.addEventListener("pointerleave", () => core.hideTip());
      row.addEventListener("blur", () => core.hideTip());
      // A gap parts the categories only Wiki pages hold from those only print objects hold.
      const previous = entry.items.at(-1);
      if (previous && seen[cat][1] && !seen[cat][0] && !seen[previous.dataset.cat][1])
        row.classList.add("side-break");
      entry.rows.append(row);
      entry.items.push(row);
    }
    entry.items[0] && (entry.items[0].tabIndex = 0);
  }

  // One tab stop per line; the arrow keys move inside it.
  box.addEventListener("keydown", (event) => {
    const row = event.target.closest?.(".filter-row");
    if (!row) return;
    const entry = groups.find((g) => g.rows.contains(row));
    const items = entry.items;
    const at = items.indexOf(row);
    const step = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
    let next = null;
    if (step) next = items[(at + step + items.length) % items.length];
    else if (event.key === "Home") next = items[0];
    else if (event.key === "End") next = items.at(-1);
    else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      core.toggle(row.dataset.key, Number(row.dataset.cat));
      return;
    }
    if (!next) return;
    event.preventDefault();
    for (const item of items) item.tabIndex = item === next ? 0 : -1;
    next.focus();
  });

  function draw() {
    const coloring = colorKey();
    const focused = document.activeElement?.closest?.(".filter-row")?.id;
    for (const entry of groups) {
      const dim = core.dim(dimKey(entry.name));
      if (entry.pick && entry.pick.value !== core.field) {
        entry.pick.replaceChildren(
          ...core.fields.map(
            (field) => new Option("Feld " + core.fieldLabel(field), field, false, field === core.field),
          ),
        );
      }
      const hidden = coloring === dim.key && colored === "hide";
      if (hidden && entry.name !== "feld") {
        entry.group.hidden = true;
        continue;
      }
      entry.group.hidden = false;
      if (entry.key !== dim.key) buildRows(entry, dim);
      entry.rows.hidden = hidden;
      entry.toggle.hidden = hidden;
      const used = inUse(entry);
      const open = !hidden && (used || opened.has(entry.name));
      entry.group.classList.toggle("is-open", open);
      entry.toggle.setAttribute("aria-expanded", String(open));
      entry.toggle.setAttribute("aria-disabled", String(used));
      entry.rows.setAttribute("aria-orientation", open ? "vertical" : "horizontal");
      if (hidden) continue;
      const tally = core.tally(dim.key);
      // Wiki pages and print objects each have their own denominator; no bar adds the two.
      const sums = [0, 1].map((side) => tally.reduce((n, row) => n + row[side], 0));
      const peaks = [0, 1].map((side) => Math.max(...tally.map((row) => row[side])));
      const chosen = core.chosen(dim.key);
      const seen = occurs(dim);
      for (const row of entry.items) {
        const cat = Number(row.dataset.cat);
        row.setAttribute("aria-pressed", String(Boolean(chosen?.has(cat))));
        // In a line at rest the name is read out and shown in the tooltip only.
        row.firstChild.classList.toggle("visually-hidden", !open);
        const bars = row.querySelectorAll(".filter-bar");
        for (const side of [0, 1]) {
          // Keep the place of an absent bar, so both bar columns stay aligned.
          bars[side].style.visibility = seen[cat][side] ? "" : "hidden";
          bars[side].style.setProperty(
            "--w",
            (sums[side] ? (100 * tally[cat][side]) / sums[side] : 0) + "%",
          );
          bars[side].style.setProperty(
            "--h",
            (peaks[side] ? (100 * tally[cat][side]) / peaks[side] : 0) + "%",
          );
        }
      }
    }
    if (focused) $(focused)?.focus();
    drawCriteria();
  }

  const firstRow = () => box.querySelector(".filter-dim:not([hidden]) .filter-row[tabindex='0']");
  const more = $("criteria-more");
  const holder = document.querySelector(".filter-criteria");
  // One criterion stands as a chip in the head line; two or more fold into a
  // count that opens all of them over the filter rows, so the column never grows.
  function setOpen(open) {
    holder.classList.toggle("is-open", open);
    more.setAttribute("aria-expanded", String(open));
  }
  function chip(key, name, value, remove) {
    const button = node("button");
    button.type = "button";
    button.dataset.key = key;
    button.title = name + value;
    button.append(node("span", name), node("strong", value), node("span", " ×"));
    button.lastChild.setAttribute("aria-hidden", "true");
    button.setAttribute("aria-label", name + value + ", als Kriterium entfernen");
    button.onclick = () => {
      remove();
      ($("criteria").querySelector("button") || (more.hidden ? null : more) || firstRow())?.focus();
    };
    return button;
  }
  function drawCriteria() {
    const list = $("criteria");
    const focused = document.activeElement?.closest?.("#criteria")
      ? document.activeElement.dataset.key
      : null;
    list.replaceChildren();
    const criteria = core.criteria();
    for (const [key, chosen] of criteria) {
      const dim = core.dim(key);
      const cats = [...chosen].sort((a, b) => a - b);
      // Page functions and print sections are the two parts of gliederung and keep their own names.
      const part =
        key !== "gliederung"
          ? null
          : cats.every((cat) => cat < PAGE_FUNCTIONS)
            ? "seite"
            : cats.every((cat) => cat >= PAGE_FUNCTIONS)
              ? "teil"
              : null;
      const name = (GROUP_LABELS[part] || dim.short || dim.label) + ": ";
      const value = cats.map((cat) => dim.cats[cat].label).join(" oder ");
      list.append(chip(key, name, value, () => core.setChosen(key, null)));
    }
    const range = core.restricted();
    if (range)
      list.append(chip("bereich", "Bereich: ", core.format(range.size) + " Einheiten", () => core.restrict(null)));
    const n = criteria.length + (range ? 1 : 0);
    if (focused) list.querySelector(`[data-key="${CSS.escape(focused)}"]`)?.focus();
    holder.classList.toggle("is-folded", n > 1);
    more.hidden = n < 2;
    more.textContent = core.format(n) + " Kriterien";
    more.setAttribute("aria-label", core.format(n) + " aktive Kriterien zeigen");
    $("criteria-clear").hidden = n < 2;
    if (n < 2) setOpen(false);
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
