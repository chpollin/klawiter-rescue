// Filter column shared by the dashboard and bestand.html. It draws one group
// of rows per dimension, each row a switch with two thin bars, Wiki pages and
// print objects, whose counts appear on hover or focus, and it holds the
// active criteria in its head line. It reads and switches the selection core
// (units.js) only, so a criterion means the same on both pages.
//
// mountFilterColumn(core, { groups, colorKey, colored })
//   groups   names of the groups in order: a built-in dimension key ("quelle",
//            "abgleich", "zeit", "typ", "text"), "feld" for the state of the
//            field of the core (its head is the field select), "seite" for
//            the page functions and "teil" for the print sections, the two
//            parts of the dimension gliederung, so their criteria keep the
//            address form k=gliederung:<cat>.
//   colorKey function returning the key of the dimension that colours the
//            page's main figure, or null.
//   colored  "hide" leaves that dimension's rows out, because the figure names
//            its categories already (the dashboard); "swatch" keeps them and
//            puts its colour at each row, so the legend stands in the control
//            that filters (bestand.html).
//   heads    true names every group above its rows; false names only the
//            groups whose rows need it, as the dashboard's text budget asks.
// The markup is that of the two pages: #filter-dims for the groups, and in
// the head line #criteria, #criteria-more, #criteria-clear inside .filter-criteria.
import { node } from "./unit-model.js";

const PAGE_FUNCTIONS = 5;
const GROUP_LABELS = { seite: "Seitenfunktion", teil: "Teil im Druck" };

export function mountFilterColumn(
  core,
  { groups: names, colorKey = () => null, colored = "hide", heads = false },
) {
  const $ = (id) => document.getElementById(id);
  const box = $("filter-dims");
  const dimKey = (name) =>
    name === "feld"
      ? "feld-" + core.field
      : name === "seite" || name === "teil"
        ? "gliederung"
        : name;
  const keeps = (name, cat) =>
    name === "seite" ? cat < PAGE_FUNCTIONS : name === "teil" ? cat >= PAGE_FUNCTIONS : true;
  const groups = names.map((name) => {
    const group = node("div", undefined, "filter-dim");
    group.setAttribute("role", "group");
    const head = node("div", undefined, "filter-name");
    const label = GROUP_LABELS[name] || core.dim(dimKey(name)).label;
    if (name === "feld") {
      const pick = node("select");
      pick.setAttribute("aria-label", "Feld wählen");
      pick.onchange = () => core.setField(pick.value);
      head.append(pick);
      group.setAttribute("aria-label", "Zustand eines Felds");
    } else if (heads ? name === "quelle" : name === "seite" || name === "typ") {
      // The rows name sources, page functions and types themselves; the group
      // keeps its name for assistive technology only.
      group.setAttribute("aria-label", label);
    } else {
      const title = node("span", label);
      title.id = "filter-" + name;
      head.append(title);
      group.setAttribute("aria-labelledby", title.id);
    }
    if (head.childElementCount) group.append(head);
    box.append(group);
    return { name, group, rows: [], pick: head.querySelector("select") };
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
    for (const row of entry.rows) row.remove();
    entry.rows = [];
    entry.key = dim.key;
    const seen = occurs(dim);
    for (const [cat, category] of dim.cats.entries()) {
      if (category.inapplicable || (!seen[cat][0] && !seen[cat][1])) continue;
      if (!keeps(entry.name, cat)) continue;
      const row = node("button", undefined, "filter-row");
      row.type = "button";
      row.dataset.key = dim.key;
      row.dataset.cat = cat;
      row.id = "f-" + dim.key + "-" + cat;
      // The text truncates with an ellipsis; the button keeps the full name.
      const label = node("span", undefined, "filter-label");
      label.append(node("span", category.label));
      row.append(label, node("span", undefined, "filter-bar"), node("span", undefined, "filter-bar"));
      row.style.setProperty("--fill", category.color || "transparent");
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

  function draw() {
    const coloring = colorKey();
    for (const entry of groups) {
      const dim = core.dim(dimKey(entry.name));
      if (entry.pick && entry.pick.value !== core.field) {
        entry.pick.replaceChildren(
          ...core.fields.map(
            (field) => new Option("Feld " + core.fieldLabel(field), field, false, field === core.field),
          ),
        );
      }
      const isColored = coloring === dim.key;
      const hidden = isColored && colored === "hide";
      entry.group.classList.toggle("is-colored", isColored);
      entry.group.classList.toggle("is-swatched", isColored && colored === "swatch");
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
      if (entry.key !== dim.key) buildRows(entry, dim);
      for (const row of entry.rows) {
        const cat = Number(row.dataset.cat);
        row.setAttribute("aria-pressed", String(Boolean(chosen?.has(cat))));
        row.hidden = hidden;
        const bars = row.querySelectorAll(".filter-bar");
        for (const side of [0, 1]) {
          // Keep the grid column of an absent bar, so both bar columns stay aligned.
          bars[side].style.visibility = seen[cat][side] ? "" : "hidden";
          bars[side].style.setProperty(
            "--w",
            (sums[side] ? (100 * tally[cat][side]) / sums[side] : 0) + "%",
          );
        }
      }
    }
    drawCriteria();
  }

  const firstRow = () =>
    box.querySelector(".filter-dim:not([hidden]) .filter-row:not([hidden])");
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
