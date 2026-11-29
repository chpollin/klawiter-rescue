// Holdings page: one cell per Wiki page and print object. Criteria combine
// across dimensions, and every count keeps Wiki pages and print objects apart.
import {
  count,
  dimensions,
  fold,
  fieldLabel,
  node,
  SOURCES,
  unitHelpers,
} from "./unit-model.js";
import { createUnitDetail } from "./unit-detail.js";

const $ = (id) => document.getElementById(id);

load();

async function load() {
  try {
    const response = await fetch("cells.json");
    if (!response.ok) throw new Error(response.status);
    init(await response.json());
  } catch {
    $("holdings-status").textContent =
      "Die Bestandskarte konnte nicht geladen werden.";
  }
}

function init(data) {
  const wikiCount = data.wiki.id.length;
  const total = wikiCount + data.print.id.length;
  const dims = dimensions(data, total, wikiCount);
  const params = new URLSearchParams(location.search);
  const view = {
    color: "typ",
    range: null,
    field: data.fields.includes(params.get("merkmal"))
      ? params.get("merkmal")
      : "Verlag",
    arrange: params.get("ordnung") === "farbe" ? "farbe" : "quelle",
    compact: params.get("auswahl") === "zusammen",
    filters: new Map(),
    unit: null,
    listed: 12,
  };
  if (dims.get(params.get("farbe"))?.cats[0].color)
    view.color = params.get("farbe");
  for (const item of params.getAll("k")) {
    const [key, values] = item.split(":");
    const dim = dims.get(key);
    const chosen = (values || "")
      .split(".")
      .map(Number)
      .filter((cat) => Number.isInteger(cat) && dim?.cats[cat]);
    if (chosen.length) view.filters.set(key, new Set(chosen));
  }

  const canvas = $("holdings-map");
  const ctx = canvas.getContext("2d");
  const tip = $("holdings-tip");
  const source = dims.get("quelle").values;
  const xs = new Int16Array(total);
  const ys = new Int16Array(total);
  const selected = new Uint8Array(total);
  let cells = new Map();
  let order = [];
  let pitch = 4;
  let labels = [];
  let searchIndex = null;
  const helpers = unitHelpers(data, dims);
  const {
    isWiki,
    local,
    title: unitTitle,
    meta: unitMeta,
    place: unitPlace,
    year: unitYear,
  } = helpers;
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
  const colorDim = () => dims.get(view.color);
  const facets = () => [
    dims.get("quelle"),
    dims.get("abgleich"),
    dims.get("zeit"),
    dims.get("typ"),
    dims.get("feld-" + view.field),
    dims.get("text"),
    dims.get("gliederung"),
  ];

  function passes(unit, except) {
    if (view.range && !view.range.has(unit)) return false;
    for (const [key, chosen] of view.filters)
      if (key !== except && !chosen.has(dims.get(key).values[unit])) return false;
    return true;
  }

  function layout() {
    const width = canvas.parentElement.clientWidth;
    const stacked = width < 640;
    const byColor = view.arrange === "farbe";
    const sectionKey = byColor ? view.color : "gliederung";
    const sectionOf = dims.get(sectionKey).values;
    const blocks = [];
    let unit = 0;
    for (const [index, name] of SOURCES.entries()) {
      const units = [];
      let size = 0;
      for (; unit < total && source[unit] === index; unit++) {
        size++;
        if (!view.compact || selected[unit]) units.push(unit);
      }
      if (byColor) units.sort((a, b) => sectionOf[a] - sectionOf[b] || a - b);
      // A pulled-together selection gives its width to the sources it holds.
      if (units.length || !view.compact) blocks.push({ index, name, size, units });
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
    const sectionDim = dims.get(sectionKey);
    const sectionOf = sectionDim.values;
    const shown = blocks.reduce((n, block) => n + block.units.length, 0) || 1;
    const lead = 110;
    const free =
      width -
      (blocks.length - 1) * gap -
      blocks.length * lead -
      (byColor ? 0 : blocks.length * 14);
    cells = new Map();
    labels = [];
    order = [];
    let x = 0;
    let top = 0;
    let height = 0;
    for (const { index, name, size: full, units } of blocks) {
      const chosen = units.reduce((n, id) => n + selected[id], 0);
      const gutter = byColor || !index ? 0 : 14;
      const columns = stacked
        ? Math.floor((width - gutter) / pitch)
        : Math.ceil(lead / pitch) +
          Math.max(0, Math.floor(((free / pitch) * units.length) / shown));
      const perSection = new Map();
      for (const id of units)
        perSection.set(sectionOf[id], (perSection.get(sectionOf[id]) || 0) + 1);
      const size = full;
      const left = Math.ceil((x + gutter) / pitch) * pitch;
      let y = top;
      labels.push(
        {
          text: name,
          x: left,
          y: y + 11,
          strong: true,
          zoom: [["quelle", index]],
        },
        {
          text:
            chosen === size
              ? count.format(size)
              : count.format(chosen) + " von " + count.format(size),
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
            labels.push({
              text: sectionDim.cats[section].label,
              x: left,
              y: y + 9,
              zoom,
            });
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
    if (view.unit !== null && cells.get((ys[view.unit] / pitch) * 4096 + xs[view.unit] / pitch) === view.unit) {
      const x = xs[view.unit];
      const y = ys[view.unit];
      ctx.fillStyle = "#fff";
      ctx.fillRect(x - 4, y - 4, size + 8, size + 8);
      ctx.fillStyle = cats[values[view.unit]].color;
      ctx.fillRect(x - 2, y - 2, size + 4, size + 4);
      ctx.lineWidth = 2;
      ctx.strokeStyle = ink;
      ctx.strokeRect(x - 4, y - 4, size + 8, size + 8);
    }
  }

  function toggle(key, cat) {
    const chosen = view.filters.get(key) || new Set();
    if (chosen.has(cat)) chosen.delete(cat);
    else chosen.add(cat);
    if (chosen.size) view.filters.set(key, chosen);
    else view.filters.delete(key);
    view.listed = 12;
    refresh(key + "-" + cat);
  }

  function drawFacets() {
    const box = $("facets");
    box.replaceChildren();
    for (const dim of facets()) {
      const base = dim.cats.map(() => [0, 0]);
      const now = dim.cats.map(() => [0, 0]);
      const sums = [0, 0];
      for (let unit = 0; unit < total; unit++) {
        const side = isWiki(unit) ? 0 : 1;
        base[dim.values[unit]][side]++;
        if (!passes(unit, dim.key)) continue;
        now[dim.values[unit]][side]++;
        sums[side]++;
      }
      const section = node("section", undefined, "facet");
      const head = node("div", undefined, "facet-head");
      // The source rows name themselves under the column header.
      if (dim.key !== "quelle") head.append(node("h2", dim.field ? "Feld" : dim.label));
      if (dim.field) {
        const pick = node("select");
        pick.setAttribute("aria-label", "Feld wählen");
        for (const field of data.fields)
          pick.add(new Option(fieldLabel(field), field, false, field === view.field));
        pick.onchange = () => {
          if (view.color === dim.key) view.color = "feld-" + pick.value;
          view.field = pick.value;
          refresh();
        };
        head.append(pick);
      }
      if (head.childElementCount) section.append(head);
      const table = node("table");
      const chosen = view.filters.get(dim.key);
      for (const [cat, { label, color }] of dim.cats.entries()) {
        if (!base[cat][0] && !base[cat][1]) continue;
        const row = table.insertRow();
        if (dim.key === "typ" && !base[cat][0] && base[cat - 1]?.[0])
          row.className = "split";
        const name = node("th");
        name.scope = "row";
        const button = node("button", label);
        button.type = "button";
        button.id = dim.key + "-" + cat;
        button.setAttribute("aria-pressed", String(Boolean(chosen?.has(cat))));
        if (view.color === dim.key) button.style.setProperty("--fill", color);
        button.onclick = () => toggle(dim.key, cat);
        name.append(button);
        row.append(name);
        for (const side of [0, 1]) {
          const cell = row.insertCell();
          if (!base[cat][side]) continue;
          cell.textContent = count.format(now[cat][side]);
          cell.style.setProperty(
            "--share",
            (sums[side] ? (100 * now[cat][side]) / sums[side] : 0) + "%",
          );
        }
      }
      section.append(table);
      box.append(section);
    }
  }

  function drawCriteria() {
    const box = $("criteria");
    box.replaceChildren();
    for (const [key, chosen] of view.filters) {
      const dim = dims.get(key);
      const chip = node("button");
      chip.type = "button";
      chip.append(
        node("span", (dim.field ? "Feld " : "") + dim.label + ": "),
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
      chip.setAttribute("aria-label", dim.label + " als Kriterium entfernen");
      chip.onclick = () => {
        view.filters.delete(key);
        view.listed = 12;
        refresh("holdings-search");
      };
      box.append(chip);
    }
    if (view.range) {
      const chip = node("button");
      chip.type = "button";
      chip.append(
        node("span", "Bereich: "),
        node("strong", count.format(view.range.size) + " Einheiten"),
        node("span", " ×"),
      );
      chip.lastChild.setAttribute("aria-hidden", "true");
      chip.setAttribute("aria-label", "Bereich als Kriterium entfernen");
      chip.onclick = () => {
        view.range = null;
        refresh("holdings-search");
      };
      box.append(chip);
    }
    $("criteria-clear").hidden = view.filters.size + (view.range ? 1 : 0) < 2;
    const tint = $("tint");
    tint.replaceChildren();
    for (const dim of facets())
      if (dim.cats[0].color)
        tint.add(
          new Option(
            (dim.field ? "Feld " : "") + dim.label,
            dim.key,
            false,
            dim.key === view.color,
          ),
        );
    $("compact-label").hidden = !view.filters.size && !view.range;
    for (const id of ["arrange-quelle", "arrange-farbe"])
      $(id).setAttribute("aria-pressed", String(id.endsWith(view.arrange)));
    $("compact").checked = view.compact;
  }

  function drawList() {
    const box = $("unit-list");
    box.replaceChildren();
    // The list repeats the map until something is chosen.
    box.parentElement.hidden =
      !view.filters.size && !view.range && view.unit === null;
    $("list-more").hidden = order.length <= view.listed;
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
    const sources = new Set(order.map((unit) => source[unit]));
    const columns = ["Titel oder Adresse", "Gliederung", "Jahr", "Druckabgleich"];
    if (sources.size > 1) columns.splice(1, 0, "Quelle");
    const table = node("table");
    const head = table.createTHead().insertRow();
    for (const label of columns) {
      const th = node("th", label);
      th.scope = "col";
      head.append(th);
    }
    const body = table.createTBody();
    const match = dims.get("abgleich");
    for (const unit of order.slice(0, view.listed)) {
      const row = body.insertRow();
      const name = node("th");
      name.scope = "row";
      const button = node("button", unitTitle(unit));
      button.type = "button";
      button.setAttribute("aria-current", String(unit === view.unit));
      button.onclick = () => select(unit, true);
      name.append(button);
      row.append(name);
      if (sources.size > 1) row.insertCell().textContent = SOURCES[source[unit]];
      row.insertCell().textContent = unitPlace(unit);
      row.insertCell().textContent = unitYear(unit) ?? "";
      row.insertCell().textContent = match.cats[match.values[unit]].label;
    }
    box.append(table);
  }

  function persist() {
    const url = new URL(location.href);
    for (const key of ["farbe", "merkmal", "ordnung", "auswahl", "k", "einheit"])
      url.searchParams.delete(key);
    if (view.color !== "typ") url.searchParams.set("farbe", view.color);
    if (view.field !== "Verlag") url.searchParams.set("merkmal", view.field);
    if (view.arrange === "farbe") url.searchParams.set("ordnung", "farbe");
    if (view.compact) url.searchParams.set("auswahl", "zusammen");
    for (const [key, chosen] of view.filters)
      url.searchParams.append("k", key + ":" + [...chosen].join("."));
    if (view.unit !== null)
      url.searchParams.set(
        "einheit",
        isWiki(view.unit)
          ? "w" + data.wiki.id[view.unit]
          : "p" + data.print.id[local(view.unit)],
      );
    history.replaceState(null, "", url);
  }

  function refresh(focusId) {
    if (!view.filters.size && !view.range) view.compact = false;
    for (let unit = 0; unit < total; unit++) selected[unit] = passes(unit) ? 1 : 0;
    layout();
    drawFacets();
    drawCriteria();
    draw();
    drawList();
    persist();
    if (focusId) $(focusId)?.focus({ preventScroll: true });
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
    const left = Math.min(
      event.clientX - box.left + 12,
      box.width - tip.offsetWidth - 4,
    );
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
  // and pulls the selection together, which the criteria column can do as well.
  function zoom(label) {
    for (const [key, cat] of label.zoom) view.filters.set(key, new Set([cat]));
    view.compact = true;
    view.listed = 12;
    refresh("holdings-map");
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
    view.range = range;
    view.listed = 12;
    refresh("holdings-map");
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
    const step = {
      ArrowLeft: [-1, 0],
      ArrowRight: [1, 0],
      ArrowUp: [0, -1],
      ArrowDown: [0, 1],
    }[event.key];
    if (!step || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    if (view.unit === null) {
      if (order.length) select(order[0]);
      return;
    }
    let x = xs[view.unit] / pitch;
    let y = ys[view.unit] / pitch;
    for (let tries = 0; tries < 600; tries++) {
      x += step[0];
      y += step[1];
      const unit = cells.get(y * 4096 + x);
      if (unit !== undefined) return select(unit);
    }
  });

  async function select(unit, reveal) {
    view.unit = unit;
    draw();
    drawList();
    persist();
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
    searchIndex ||= Array.from({ length: total }, (_, unit) =>
      fold(unitTitle(unit)),
    );
    let found = 0;
    for (let unit = 0; unit < total && found < 8; unit++) {
      if (!searchIndex[unit].includes(query)) continue;
      found++;
      const item = node("li");
      const button = node("button");
      button.type = "button";
      button.append(
        node("strong", unitTitle(unit)),
        node("span", unitMeta(unit)),
      );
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
      if (!order.length) return;
      const at = order.indexOf(view.unit);
      select(order[(Math.max(at, 0) + delta + order.length) % order.length]);
    };
  $("criteria-clear").onclick = () => {
    view.filters.clear();
    view.range = null;
    view.listed = 12;
    refresh("holdings-search");
  };
  for (const mode of ["quelle", "farbe"])
    $("arrange-" + mode).onclick = () => {
      view.arrange = mode;
      refresh("arrange-" + mode);
    };
  $("tint").onchange = () => {
    view.color = $("tint").value;
    refresh("tint");
  };
  $("compact").onchange = () => {
    view.compact = $("compact").checked;
    refresh("compact");
  };
  $("list-more").onclick = () => {
    view.listed += 50;
    drawList();
  };
  $("list-export").onclick = () => {
    const match = dims.get("abgleich");
    const quote = (value) => '"' + String(value ?? "").replaceAll('"', '""') + '"';
    const rows = [
      ["Quelle", "Kennung", "Gliederung", "Titel", "Jahr", "Druckabgleich"],
      ...order.map((unit) => [
        SOURCES[source[unit]],
        isWiki(unit) ? data.wiki.id[unit] : data.print.id[local(unit)],
        unitPlace(unit),
        isWiki(unit) ? data.wiki.title[unit] : data.print.title[local(unit)],
        unitYear(unit),
        match.cats[match.values[unit]].label,
      ]),
    ];
    const blob = new Blob(
      ["﻿" + rows.map((row) => row.map(quote).join(";")).join("\r\n")],
      { type: "text/csv" },
    );
    const link = node("a");
    link.href = URL.createObjectURL(blob);
    link.download = "klawiter-auswahl.csv";
    link.click();
    URL.revokeObjectURL(link.href);
  };

  $("holdings-status").hidden = true;
  $("holdings-body").hidden = false;
  refresh();
  let lastWidth = canvas.parentElement.clientWidth;
  new ResizeObserver(() => {
    const width = canvas.parentElement.clientWidth;
    if (width === lastWidth) return;
    lastWidth = width;
    layout();
    draw();
    detail.relink();
  }).observe(canvas.parentElement);
  const wanted = helpers.fromKey(params.get("einheit"));
  if (wanted !== undefined) select(wanted, false);
}
