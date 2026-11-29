// Holdings page (bestand.html): one cell per Wiki page and print object, the
// filter column of the dashboard beside it, and under the map the unit detail
// and the list of the selection. The selection core (units.js) holds every
// criterion and the filter column (filter-column.js) switches them, as on the
// dashboard, so an address with `k=` gives the same selection on both pages.
// Page view states stand in the URL through the core: farbe (the colouring
// dimension, "feld" for the field of the filter column), ordnung, auswahl and
// sortierung. A dragged rectangle narrows the selection through
// core.restrict and stays out of the URL, because it depends on the layout.
import { loadCore } from "./units.js";
import { mountFilterColumn } from "./filter-column.js";
import { createUnitDetail } from "./unit-detail.js";
import { count, fold, node, SOURCES } from "./unit-model.js";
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

function init(core) {
  const data = core.data;
  const helpers = core.helpers;
  const { total, wikiCount } = core;
  const { isWiki, local, title: unitTitle, meta: unitMeta, place: unitPlace, year: unitYear } =
    helpers;
  const source = core.dim("quelle").values;
  const canvas = $("holdings-map");
  const ctx = canvas.getContext("2d");
  const tip = $("holdings-tip");
  const xs = new Int16Array(total);
  const ys = new Int16Array(total);
  const selected = core.selected;
  const page = { unit: null, listed: LISTED, works: null };
  let cells = new Map();
  let order = [];
  let pitch = 4;
  let labels = [];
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
  const chosen = () => core.criteria().length > 0 || core.restricted() !== null;
  const compact = () => core.view("auswahl") === "zusammen" && chosen();
  const sorting = () => (SORTS[core.view("sortierung")] ? core.view("sortierung") : "");
  {
    // A field dimension named in the address sets the field it colours by.
    const named = core.view("farbe");
    if (named?.startsWith("feld-") && core.fields.includes(named.slice(5)))
      core.setField(named.slice(5));
  }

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

  function layout() {
    const width = canvas.parentElement.clientWidth;
    const stacked = width < 640;
    const byColor = arrange() === "farbe";
    const sectionKey = byColor ? colorKey() : "gliederung";
    const sectionOf = core.dim(sectionKey).values;
    const blocks = [];
    let unit = 0;
    for (const [index, name] of SOURCES.entries()) {
      const units = [];
      let size = 0;
      for (; unit < total && source[unit] === index; unit++) {
        size++;
        if (!compact() || selected[unit]) units.push(unit);
      }
      if (byColor) units.sort((a, b) => sectionOf[a] - sectionOf[b] || a - b);
      // A pulled-together selection gives its width to the sources it holds.
      if (units.length || !compact()) blocks.push({ index, name, size, units });
    }
    // The largest cell that keeps the map on one screen; a phone reads a texture.
    const room = Math.max(360, window.innerHeight - 190);
    let height = 0;
    for (const size of stacked ? [2] : [14, 12, 10, 8, 7, 6, 5, 4, 3]) {
      height = place(blocks, width, stacked, size, sectionKey);
      if (height <= room) break;
    }
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round((height + 6) * ratio);
    canvas.style.height = height + 6 + "px";
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  }

  function place(blocks, width, stacked, size, sectionKey) {
    pitch = size;
    const gap = stacked ? 0 : 18;
    const byColor = sectionKey !== "gliederung";
    const sectionDim = core.dim(sectionKey);
    const sectionOf = sectionDim.values;
    const shown = blocks.reduce((n, block) => n + block.units.length, 0) || 1;
    const lead = 110;
    const free =
      width - (blocks.length - 1) * gap - blocks.length * lead - (byColor ? 0 : blocks.length * 14);
    cells = new Map();
    labels = [];
    order = [];
    let x = 0;
    let top = 0;
    let height = 0;
    for (const { index, name, size: full, units } of blocks) {
      const inSelection = units.reduce((n, id) => n + selected[id], 0);
      const gutter = byColor || !index ? 0 : 14;
      const columns = stacked
        ? Math.floor((width - gutter) / pitch)
        : Math.ceil(lead / pitch) +
          Math.max(0, Math.floor(((free / pitch) * units.length) / shown));
      const perSection = new Map();
      for (const id of units) perSection.set(sectionOf[id], (perSection.get(sectionOf[id]) || 0) + 1);
      const left = Math.ceil((x + gutter) / pitch) * pitch;
      let y = top;
      labels.push(
        { text: name, x: left, y: y + 11, strong: true, zoom: [["quelle", index]] },
        {
          text:
            inSelection === full
              ? count.format(full)
              : count.format(inSelection) + " von " + count.format(full),
          x: left,
          y: y + 25,
        },
      );
      y += 34;
      let column = 0;
      let previous = null;
      for (const id of units) {
        const section = sectionOf[id];
        if (section !== previous) {
          if (column) y += pitch;
          column = 0;
          const zoom = [
            ["quelle", index],
            [sectionKey, section],
          ];
          // A print section gets its name once it is tall enough to carry a line.
          if (byColor || !index || perSection.get(section) >= columns * 3) {
            y += previous === null ? 0 : 6;
            labels.push({ text: sectionDim.cats[section].label, x: left, y: y + 9, zoom });
            y += 14;
          } else {
            y += previous === null ? 0 : 2;
            // A section of one or two rows would print its letter over the last one.
            if (!labels.at(-1).small || y + 8 - labels.at(-1).y >= 10)
              labels.push({
                text: data.print.part[local(id)],
                x: left - 13,
                y: y + 8,
                small: true,
                zoom,
              });
          }
          y = Math.ceil(y / pitch) * pitch;
          previous = section;
        }
        xs[id] = left + column * pitch;
        ys[id] = y;
        cells.set((y / pitch) * 4096 + xs[id] / pitch, id);
        if (selected[id]) order.push(id);
        if (++column === columns) {
          column = 0;
          y += pitch;
        }
      }
      const bottom = y + (column ? pitch : 0);
      if (stacked) {
        top = bottom + 16;
        height = bottom;
      } else {
        x = left + columns * pitch + gap;
        height = Math.max(height, bottom);
      }
    }
    return height;
  }

  function draw() {
    const style = getComputedStyle(document.documentElement);
    const ink = style.getPropertyValue("--ink").trim();
    const muted = style.getPropertyValue("--muted").trim();
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const { cats, values } = colorDim();
    const size = Math.max(pitch - 1, 2);
    for (const dimmed of [true, false]) {
      ctx.globalAlpha = dimmed ? 0.22 : 1;
      for (const id of cells.values()) {
        if (Boolean(selected[id]) === dimmed) continue;
        ctx.fillStyle = cats[values[id]].color;
        ctx.fillRect(xs[id], ys[id], size, size);
      }
    }
    ctx.globalAlpha = 1;
    ctx.textBaseline = "alphabetic";
    for (const label of labels) {
      ctx.fillStyle = label.strong ? ink : muted;
      ctx.font =
        (label.strong ? "600 13px" : label.small ? "10px" : "11px") +
        ' "Source Sans 3", "Segoe UI", sans-serif';
      ctx.fillText(label.text, label.x, label.y);
      label.width = ctx.measureText(label.text).width;
    }
    const unit = page.unit;
    if (unit !== null && cells.get((ys[unit] / pitch) * 4096 + xs[unit] / pitch) === unit) {
      const x = xs[unit];
      const y = ys[unit];
      ctx.fillStyle = "#fff";
      ctx.fillRect(x - 4, y - 4, size + 8, size + 8);
      ctx.fillStyle = cats[values[unit]].color;
      ctx.fillRect(x - 2, y - 2, size + 4, size + 4);
      ctx.lineWidth = 2;
      ctx.strokeStyle = ink;
      ctx.strokeRect(x - 4, y - 4, size + 8, size + 8);
    }
    // The canvas has no text for assistive technology; the selection size does.
    const [wiki, print] = core.size();
    $("holdings-size").textContent =
      "Auswahl: " + core.units(wiki, 0) + ", " + core.units(print, 1);
  }

  function drawTools() {
    const tint = $("tint");
    const value = colorChoice();
    const labelOf = (key) =>
      key === "feld" ? "Feld " + core.fieldLabel(core.field) : core.dim(key).label;
    if ([...tint.options].map((o) => o.text).join() !== COLORS.map(labelOf).join())
      tint.replaceChildren(...COLORS.map((key) => new Option(labelOf(key), key)));
    tint.value = value;
    $("compact-label").hidden = !chosen();
    $("compact").checked = compact();
    for (const mode of ["quelle", "farbe"])
      $("arrange-" + mode).setAttribute("aria-pressed", String(arrange() === mode));
    $("list-sort").value = sorting();
  }

  // Publications per Wiki page come from works.json, which loads only for a
  // sorting that needs it.
  function sortKey(unit) {
    const row = page.works?.byPage.get(isWiki(unit) ? data.wiki.id[unit] : null);
    if (!row) return [-1, -1];
    const span = row.first === null ? 0 : row.last - row.first + 1;
    return sorting() === "spanne" ? [span, row.pubs] : [row.pubs, span];
  }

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
    layout();
    draw();
    drawTools();
    drawList();
  }

  function hit(event) {
    const box = canvas.getBoundingClientRect();
    const x = Math.floor((event.clientX - box.left) / pitch);
    const y = Math.floor((event.clientY - box.top) / pitch);
    return cells.get(y * 4096 + x);
  }

  canvas.addEventListener("pointermove", (event) => {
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
  canvas.addEventListener("pointerleave", () => (tip.hidden = true));

  function labelAt(event) {
    const box = canvas.getBoundingClientRect();
    const x = event.clientX - box.left;
    const y = event.clientY - box.top;
    return labels.find(
      (label) =>
        label.zoom &&
        x >= label.x - 2 &&
        x <= label.x + (label.width || 0) + 2 &&
        y >= label.y - 11 &&
        y <= label.y + 3,
    );
  }
  // A label of the map zooms into its source or section: it sets the criteria
  // and pulls the selection together, which the filter column can do as well.
  function zoom(label) {
    page.listed = LISTED;
    core.batch(() => {
      for (const [key, cat] of label.zoom) core.setChosen(key, [cat]);
      core.setView("auswahl", "zusammen");
    });
    canvas.focus({ preventScroll: true });
  }

  // Dragging a rectangle with the mouse selects the units under it.
  const brush = node("div", undefined, "holdings-brush");
  brush.hidden = true;
  canvas.parentElement.append(brush);
  let drag = null;
  let dragged = false;
  canvas.addEventListener("pointerdown", (event) => {
    if (event.pointerType === "touch" || event.button !== 0) return;
    const box = canvas.getBoundingClientRect();
    drag = { x: event.clientX - box.left, y: event.clientY - box.top };
    dragged = false;
  });
  canvas.addEventListener("pointermove", (event) => {
    canvas.style.cursor = labelAt(event) ? "pointer" : "";
    if (!drag) return;
    const box = canvas.getBoundingClientRect();
    const x = event.clientX - box.left;
    const y = event.clientY - box.top;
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
    const box = canvas.getBoundingClientRect();
    const x = event.clientX - box.left;
    const y = event.clientY - box.top;
    const range = new Set();
    for (const id of cells.values()) {
      const cx = xs[id] + pitch / 2;
      const cy = ys[id] + pitch / 2;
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
    const unit = hit(event);
    if (unit !== undefined) return select(unit, true);
    const label = labelAt(event);
    if (label) zoom(label);
  });
  canvas.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[
      event.key
    ];
    if (!step || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    if (page.unit === null) {
      if (order.length) select(order[0]);
      return;
    }
    let x = xs[page.unit] / pitch;
    let y = ys[page.unit] / pitch;
    for (let tries = 0; tries < 600; tries++) {
      x += step[0];
      y += step[1];
      const unit = cells.get(y * 4096 + x);
      if (unit !== undefined) return select(unit);
    }
  });

  async function select(unit, reveal) {
    page.unit = unit;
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
      button.onclick = () => {
        hits.hidden = true;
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
  for (const mode of ["quelle", "farbe"])
    $("arrange-" + mode).onclick = () => core.setView("ordnung", mode === "farbe" ? "farbe" : null);
  $("tint").onchange = () => core.setView("farbe", $("tint").value === "typ" ? null : $("tint").value);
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

  mountFilterColumn(core, { groups: GROUPS, colorKey, colored: "swatch", heads: true });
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
    detail.relink();
  }).observe(canvas.parentElement);
  const wanted = core.fromKey(new URLSearchParams(location.search).get("einheit"));
  if (wanted !== undefined) select(wanted, false);
}
