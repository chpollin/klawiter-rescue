// Holdings page: one cell per Wiki page and print object. Criteria combine
// across dimensions, and every count keeps Wiki pages and print objects apart.
const $ = (id) => document.getElementById(id);
const count = new Intl.NumberFormat("de");
const SOURCES = ["Wiki-Seiten", "Hauptband", "Addendum I", "Addendum II"];
const KINDS = [
  "Ausgabenseiten",
  "Werkübersichten",
  "Autorenseiten",
  "Sonstige Seiten",
  "Unbestimmte Seitenfunktion",
];
const SECTIONS = "ABCDEFGHIJKLMNOPQR".split("");
const PERIODS = [
  ["Vor 1920", 1919],
  ["1920–1949", 1949],
  ["1950–1979", 1979],
  ["1980–1999", 1999],
  ["Ab 2000", Infinity],
];
const WIKI_TYPES = {
  "secondary-literature": "Sekundärliteratur",
  fiction: "Erzählende Prosa",
  essay: "Essay",
  "historical-study": "Historische Studie",
  poetry: "Lyrik",
};
const PRINT_TYPES = {
  collection_contribution: "Beitrag in Sammelwerk",
  periodical_contribution: "Beitrag in Periodikum",
  book_edition: "Buchausgabe",
  holding: "Bestandsnachweis",
  reference: "Verweis",
  "": "Ohne gelesenen Typ",
};
const PALETTE = [
  "#527c8f",
  "#ab6c28",
  "#306763",
  "#9a5b75",
  "#604a75",
  "#8a8f3c",
  "#576791",
  "#b05d4a",
  "#8c8279",
];
const FIELD_NAMES = {
  year: "Jahr",
  yearRaw: "Jahr",
  allYears: "Weitere Jahre",
  title: "Titel",
  subtitle: "Untertitel",
  originalTitle: "Originaltitel",
  imprint: "Impressum",
  imprints: "Impressum",
  publisher: "Verlag",
  places: "Ort",
  location: "Ort",
  allLocations: "Weitere Orte",
  extent: "Umfang",
  pageCount: "Umfang",
  editionStatement: "Ausgabebezeichnung",
  edition_notes: "Auflagenvermerk",
  series: "Reihe",
  seriesVolume: "Reihenband",
  credits: "Beteiligte",
  persons: "Beteiligte",
  translator: "Übersetzer",
  contributions: "Beiträge",
  contents: "Inhalt",
  contentItems: "Inhalt",
  language: "Sprache",
  note: "Anmerkung",
  notes: "Anmerkung",
  references: "Verweise",
  hosts: "Trägerwerk",
  periodicals: "Zeitschrift",
  informants: "Gewährsleute",
  holdings: "Bestandsnachweis",
  work_refs: "Werkverweis",
  relation: "Beziehung",
  container: "Trägerwerk",
  online: "Online",
};
const fieldLabel = (field) => (field === "Seitenzahl" ? "Umfang" : field);

function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
const fold = (text) =>
  text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/ß/g, "ss");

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

function dimensions(data, total, wikiCount) {
  const wiki = data.wiki;
  const print = data.print;
  const fill = (pick) => {
    const values = new Uint8Array(total);
    for (let unit = 0; unit < total; unit++)
      values[unit] = pick(unit < wikiCount, unit < wikiCount ? unit : unit - wikiCount);
    return values;
  };
  const cats = (labels, colors) =>
    labels.map((label, index) => ({ label, color: colors?.[index] }));
  const period = (year) =>
    year === null ? 5 : PERIODS.findIndex(([, end]) => year <= end);
  const typeLabels = [
    ...Object.values(WIKI_TYPES),
    "Weitere Wiki-Typen",
    ...Object.values(PRINT_TYPES),
    "Weitere Drucktypen",
  ];
  const wikiKeys = Object.keys(WIKI_TYPES);
  const printKeys = Object.keys(PRINT_TYPES);
  const list = [
    {
      key: "quelle",
      label: "Quelle",
      cats: cats(SOURCES, ["#604a75", "#527c8f", "#ab6c28", "#306763"]),
      values: fill((isWiki, i) => (isWiki ? 0 : 1 + print.volume[i])),
    },
    {
      key: "abgleich",
      label: "Druckabgleich",
      cats: cats(
        ["Ohne Vorschlag", "Ein Ziel", "Mehrere Ziele", "Ein und mehrere Ziele"],
        ["#e2d9d1", "#527c8f", "#9a5b75", "#604a75"],
      ),
      values: fill((isWiki, i) =>
        isWiki ? wiki.reach[i] : Math.min(print.targets[i], 2),
      ),
    },
    {
      key: "zeit",
      label: "Zeitraum",
      cats: cats(
        [...PERIODS.map(([label]) => label), "Ohne Jahr"],
        ["#d3e3e0", "#a5c6c1", "#73a39d", "#467d77", "#27544f", "#cfc9c3"],
      ),
      values: fill((isWiki, i) => period((isWiki ? wiki : print).year[i])),
    },
    {
      key: "typ",
      label: "Typ",
      cats: cats(typeLabels, [
        ...PALETTE.slice(0, wikiKeys.length + 1),
        ...PALETTE.slice(0, printKeys.length - 1),
        "#cfc9c3",
        PALETTE[8],
      ]),
      values: fill((isWiki, i) => {
        if (isWiki) {
          const at = wikiKeys.indexOf(wiki.type[i]);
          return at < 0 ? wikiKeys.length : at;
        }
        const at = printKeys.indexOf(print.type[i]);
        return wikiKeys.length + 1 + (at < 0 ? printKeys.length : at);
      }),
    },
    ...data.fields.map((field) => ({
      key: "feld-" + field,
      field,
      label: fieldLabel(field),
      cats: cats(
        [
          "Leer",
          "Lücke nach Regel",
          "Regelbasiert",
          "LLM-Ergänzung",
          "Verfahren offen",
          "Im Druck kein Feld",
        ],
        ["#ddd3c9", "#c4a98f", "#527c8f", "#ab6c28", "#776686", "#f1ece5"],
      ),
      values: fill((isWiki, i) => (isWiki ? wiki : print).fields[field][i]),
    })),
    {
      key: "text",
      label: "Text ohne gelesenen Wert",
      cats: cats(
        ["0–19 %", "20–39 %", "40–59 %", "60–79 %", "80–100 %", "Ohne Text"],
        ["#eadfe3", "#d3b9c3", "#b68b9c", "#955f75", "#6c3a50", "#cfc9c3"],
      ),
      values: fill((isWiki, i) => {
        const share = (isWiki ? wiki : print).unread[i];
        return share < 0 ? 5 : Math.min(4, Math.floor(share / 20));
      }),
    },
    {
      key: "gliederung",
      label: "Gliederung",
      cats: cats([...KINDS, ...SECTIONS.map((letter) => "Sektion " + letter)]),
      values: fill((isWiki, i) =>
        isWiki ? wiki.kind[i] : KINDS.length + SECTIONS.indexOf(print.part[i]),
      ),
    },
  ];
  return new Map(list.map((dim) => [dim.key, dim]));
}

function init(data) {
  const wikiCount = data.wiki.id.length;
  const total = wikiCount + data.print.id.length;
  const dims = dimensions(data, total, wikiCount);
  const params = new URLSearchParams(location.search);
  const view = {
    color: "abgleich",
    field: data.fields.includes(params.get("merkmal"))
      ? params.get("merkmal")
      : "Verlag",
    arrange: params.get("ordnung") === "farbe" ? "farbe" : "quelle",
    compact: params.get("auswahl") === "zusammen",
    filters: new Map(),
    unit: null,
    activeField: null,
    slice: null,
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
  let relink = () => {};
  const shards = new Map();
  const printIndex = new Map(data.print.id.map((id, i) => [id, i]));
  const wikiIndex = new Map(data.wiki.id.map((id, i) => [id, i]));
  const isWiki = (unit) => unit < wikiCount;
  const local = (unit) => (isWiki(unit) ? unit : unit - wikiCount);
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
    for (const [key, chosen] of view.filters)
      if (key !== except && !chosen.has(dims.get(key).values[unit])) return false;
    return true;
  }
  function unitTitle(unit) {
    const i = local(unit);
    if (isWiki(unit)) return data.wiki.title[i];
    return (
      [data.print.address[i], data.print.title[i]].filter(Boolean).join(", ") ||
      "Druckobjekt ohne gelesenen Titel"
    );
  }
  const unitPlace = (unit) =>
    dims.get("gliederung").cats[dims.get("gliederung").values[unit]].label;
  const unitYear = (unit) =>
    (isWiki(unit) ? data.wiki : data.print).year[local(unit)];
  function unitMeta(unit) {
    return isWiki(unit)
      ? "Wiki-Seite " + data.wiki.id[unit] + ", " + unitPlace(unit)
      : SOURCES[source[unit]] + ", " + unitPlace(unit);
  }

  function layout() {
    const width = canvas.parentElement.clientWidth;
    const stacked = width < 640;
    // On a phone the map is a texture to read, so cells shrink to keep it on two screens.
    pitch = width >= 1700 ? 5 : width >= 1200 ? 4 : stacked ? 2 : 3;
    const gap = stacked ? 0 : 18;
    const byColor = view.arrange === "farbe";
    const sectionOf = (byColor ? colorDim() : dims.get("gliederung")).values;
    const free = width - 3 * gap - (byColor ? 0 : 3 * 14);
    cells = new Map();
    labels = [];
    order = [];
    let x = 0;
    let top = 0;
    let height = 0;
    let unit = 0;
    for (const [index, name] of SOURCES.entries()) {
      const units = [];
      let size = 0;
      for (; unit < total && source[unit] === index; unit++) {
        size++;
        if (!view.compact || selected[unit]) units.push(unit);
      }
      if (byColor) units.sort((a, b) => sectionOf[a] - sectionOf[b] || a - b);
      const chosen = units.reduce((n, id) => n + selected[id], 0);
      const gutter = byColor || !index ? 0 : 14;
      const columns = stacked
        ? Math.floor((width - gutter) / pitch)
        : Math.max(12, Math.floor(((free / pitch) * size) / total));
      const left = Math.ceil((x + gutter) / pitch) * pitch;
      let y = top;
      labels.push(
        { text: name, x: left, y: y + 11, strong: true },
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
          if (byColor || !index) {
            y += previous === null ? 0 : 6;
            const cat = (byColor ? colorDim() : dims.get("gliederung")).cats[
              section
            ];
            labels.push({ text: cat.label, x: left, y: y + 9 });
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
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round((height + 6) * ratio);
    canvas.style.height = height + 6 + "px";
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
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
    $("criteria-clear").hidden = view.filters.size < 2;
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
    $("compact-label").hidden = !view.filters.size;
    for (const id of ["arrange-quelle", "arrange-farbe"])
      $(id).setAttribute("aria-pressed", String(id.endsWith(view.arrange)));
    $("compact").checked = view.compact;
  }

  function drawList() {
    const box = $("unit-list");
    box.replaceChildren();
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
    if (view.color !== "abgleich") url.searchParams.set("farbe", view.color);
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
    if (!view.filters.size) view.compact = false;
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
  canvas.addEventListener("click", (event) => {
    const unit = hit(event);
    if (unit !== undefined) select(unit, true);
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

  async function detail(unit) {
    const i = local(unit);
    const name =
      (isWiki(unit) ? "wiki-" : "print-") + Math.floor(i / data.shard);
    if (!shards.has(name))
      shards.set(
        name,
        fetch("detail/" + name + ".json").then((response) => {
          if (!response.ok) throw new Error(response.status);
          return response.json();
        }),
      );
    return (await shards.get(name))[i % data.shard];
  }

  async function select(unit, reveal) {
    view.unit = unit;
    view.activeField = null;
    view.slice = null;
    draw();
    drawList();
    persist();
    const panel = $("unit");
    $("unit-title").textContent = unitTitle(unit);
    $("unit-meta").textContent = unitMeta(unit);
    const link = $("unit-open");
    link.hidden = !isWiki(unit);
    if (isWiki(unit)) link.href = "entry.html?page=" + data.wiki.id[unit];
    panel.hidden = false;
    try {
      const record = await detail(unit);
      if (view.unit !== unit) return;
      if (!isWiki(unit))
        $("unit-meta").textContent =
          unitMeta(unit) + ", PDF-Seite " + record.pdfPage;
      drawText(record);
      drawLinks(unit, record);
    } catch {
      $("unit-text").textContent = "Der Quelltext konnte nicht geladen werden.";
      $("unit-fields").replaceChildren();
      $("unit-links").replaceChildren();
    }
    if (reveal) panel.scrollIntoView({ block: "nearest", behavior: "auto" });
  }

  function drawText(record) {
    const text = record.text;
    const spans = record.spans;
    const chips = $("unit-fields");
    chips.replaceChildren();
    const box = $("unit-text");
    box.replaceChildren();
    if (!text) {
      box.textContent = "Für diese Einheit liegt kein Quelltext vor.";
      return;
    }
    const totals = new Map();
    for (const [, , field] of spans) {
      const name = FIELD_NAMES[field] || field;
      totals.set(name, (totals.get(name) || 0) + 1);
    }
    for (const [name, n] of totals) {
      const chip = node("button", name + " " + n);
      chip.type = "button";
      chip.setAttribute("aria-pressed", String(view.activeField === name));
      chip.onclick = () => {
        view.activeField = view.activeField === name ? null : name;
        drawText(record);
      };
      chips.append(chip);
    }
    // The shortest value wins a character, so a publisher inside an imprint stays visible.
    const owner = new Int32Array(text.length).fill(-1);
    const byLength = spans
      .map((_, index) => index)
      .sort(
        (a, b) => spans[b][1] - spans[b][0] - (spans[a][1] - spans[a][0]),
      );
    for (const index of byLength)
      owner.fill(index, spans[index][0], spans[index][1]);
    const [from, to] = view.slice || [-1, -1];
    let start = 0;
    let first = null;
    for (let i = 1; i <= text.length; i++) {
      if (
        i < text.length &&
        owner[i] === owner[start] &&
        i !== from &&
        i !== to
      )
        continue;
      const span = owner[start] < 0 ? null : spans[owner[start]];
      const el = node(span ? "mark" : "span", text.slice(start, i));
      if (span) {
        const name = FIELD_NAMES[span[2]] || span[2];
        el.title = name;
        if (name === view.activeField) el.className = "active";
      }
      if (start >= from && start < to) {
        el.classList.add("in-slice");
        first ||= el;
      }
      box.append(el);
      start = i;
    }
    box.scrollTop = first ? first.offsetTop - box.offsetTop - 8 : 0;
  }

  function targetLabel(target) {
    const match = /publication\/\d+-(\d{4})/.exec(target);
    return match ? match[1] : "Seite insgesamt";
  }

  function drawLinks(unit, record) {
    const box = $("unit-links");
    box.replaceChildren();
    relink = () => {};
    const left = [];
    const right = [];
    const proposals = record.proposals;
    if (isWiki(unit)) {
      for (const pub of record.publications)
        left.push({
          key: pub.id,
          text: [pub.year, pub.label].filter(Boolean).join(", "),
          act: () => {
            view.slice = Number.isInteger(pub.start)
              ? [pub.start, pub.end]
              : null;
            drawText(record);
          },
        });
      if (proposals.some((p) => !left.some((item) => item.key === p.target)))
        left.push({ key: "page", text: "Seite insgesamt" });
    } else {
      for (const target of new Set(proposals.map((p) => p.target))) {
        const page = proposals.find((p) => p.target === target).page;
        const index = wikiIndex.get(page);
        left.push({
          key: target,
          text:
            targetLabel(target) +
            ", " +
            (index === undefined ? "Wiki-Seite " + page : data.wiki.title[index]),
          act: index === undefined ? null : () => select(index, false),
        });
      }
    }
    for (const id of new Set(proposals.map((p) => p.print))) {
      const index = printIndex.get(id);
      right.push({
        key: id,
        text: [
          SOURCES[1 + data.print.volume[index]],
          data.print.address[index],
          data.print.year[index],
          data.print.title[index],
        ]
          .filter(Boolean)
          .join(", "),
        act: isWiki(unit) ? () => select(wikiCount + index, false) : null,
      });
    }
    const edges = proposals.map((proposal) => [
      left.some((item) => item.key === proposal.target)
        ? proposal.target
        : "page",
      proposal.print,
    ]);
    if (!proposals.length)
      box.append(
        node(
          "p",
          isWiki(unit)
            ? "Kein Druckobjekt ist für diese Seite vorgeschlagen."
            : "Für dieses Druckobjekt ist kein Wiki-Ziel vorgeschlagen.",
        ),
      );
    if (!left.length) return;
    const grid = node("div", undefined, "links");
    const columns = [
      [
        isWiki(unit) ? "Publikationen der Seite" : "Vorgeschlagene Wiki-Ziele",
        left,
      ],
      [right.length ? "Druckobjekte, vorgeschlagen" : "", right],
    ].map(([heading, items]) => {
      const column = node("div");
      if (heading) column.append(node("p", heading, "links-heading"));
      const list = node("ul");
      for (const item of items) {
        const entry = node("li");
        const control = node(item.act ? "button" : "span", item.text);
        if (item.act) {
          control.type = "button";
          control.onclick = item.act;
        }
        control.dataset.key = item.key;
        entry.append(control);
        list.append(entry);
      }
      column.append(list);
      return column;
    });
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("aria-hidden", "true");
    grid.append(columns[0], svg, columns[1]);
    box.append(grid);
    relink = () => {
      const frame = svg.getBoundingClientRect();
      svg.replaceChildren();
      const unique = [...new Set(edges.map((edge) => edge.join("\n")))];
      for (const [a, b] of unique.map((edge) => edge.split("\n"))) {
        const from = columns[0].querySelector(`[data-key="${CSS.escape(a)}"]`);
        const to = columns[1].querySelector(`[data-key="${CSS.escape(b)}"]`);
        if (!from || !to) continue;
        const fromBox = from.getBoundingClientRect();
        const toBox = to.getBoundingClientRect();
        const line = document.createElementNS(svg.namespaceURI, "line");
        line.setAttribute("x1", 0);
        line.setAttribute("y1", fromBox.top + fromBox.height / 2 - frame.top);
        line.setAttribute("x2", frame.width);
        line.setAttribute("y2", toBox.top + toBox.height / 2 - frame.top);
        svg.append(line);
      }
    };
    relink();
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
    relink();
  }).observe(canvas.parentElement);
  const wanted = params.get("einheit");
  if (wanted) {
    const index =
      wanted[0] === "w"
        ? wikiIndex.get(Number(wanted.slice(1)))
        : printIndex.get(wanted.slice(1));
    if (index !== undefined)
      select(wanted[0] === "w" ? index : wikiCount + index, false);
  }
}
