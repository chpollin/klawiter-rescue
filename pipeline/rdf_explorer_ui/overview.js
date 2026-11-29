const params = new URLSearchParams(location.search);
const legacyKeys = [
  "view",
  "page",
  "read",
  "kind",
  "field",
  "q",
  "method",
  "source",
  "empty",
  "group",
  "print",
  "list",
];
if (location.hash === "#529" || legacyKeys.some((key) => params.has(key))) {
  location.replace("entry.html" + location.search + location.hash);
} else {
  load();
}

const kinds = {
  "edition-page": "Ausgabenseiten",
  "work-hub": "Werkübersichten",
  "author-page": "Autorenseiten",
  other: "Sonstige Seiten",
  undetermined: "Unbestimmte Seitenfunktion",
};
const methods = {
  regex: "Regelbasiert",
  llm: "LLM-Ergänzung",
  unknown: "Verfahren offen",
  unmatched: "Abweichender Wertstand",
};
const sources = {
  passage: ["Textstelle", "#306763"],
  "category-markup": ["Wiki-Kategorie", "#6082a7"],
  "page-title": ["Seitentitel", "#576791"],
  repeated: ["Mehrere mögliche Fundstellen", "#ab6c28"],
  "not-verbatim": ["Kein wörtlicher Treffer", "#99516a"],
  "not-displayed": ["Im Lesetext ausgeblendet", "#776686"],
  none: ["Ohne Feldnachweis", "#7b726b"],
};
const groups = {
  zero: "Ohne Vorschlag",
  one: "Ein Zielvorschlag",
  many: "Mehrere Zielvorschläge",
};
const fieldLabel = (field) => (field === "Seitenzahl" ? "Umfang" : field);
const $ = (id) => document.getElementById(id);
const count = new Intl.NumberFormat("de");
const percent = new Intl.NumberFormat("de", {
  style: "percent",
  maximumFractionDigits: 1,
});
const sum = (values) =>
  Object.values(values).reduce((total, n) => total + n, 0);
const fieldCount = (methodsForField) =>
  Object.values(methodsForField).reduce(
    (total, evidence) => total + sum(evidence),
    0,
  );

function node(tag, text) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  return el;
}

async function load() {
  try {
    const response = await fetch("overview.json");
    if (!response.ok) throw new Error(response.status);
    init(await response.json());
  } catch {
    $("loading").textContent = "Bestandsdaten konnten nicht geladen werden.";
  }
}

function init(data) {
  const defaults = { scope: "all", kind: "edition-page", field: "Verlag" };
  const state = { ...defaults };
  if (Object.hasOwn(data.scopes, params.get("druck")))
    state.scope = params.get("druck");
  if (Object.hasOwn(kinds, params.get("seite")))
    state.kind = params.get("seite");
  if (data.fields.includes(params.get("merkmal")))
    state.field = params.get("merkmal");
  if (params.get("skala") === "anteil") $("scale").value = "share";

  const mobileField = $("mobile-field");
  for (const field of data.fields)
    mobileField.add(new Option(fieldLabel(field), field));
  const table = $("coverage");
  const fullMatrix = $("full-matrix");
  fullMatrix.checked = params.get("matrix") === "alle";

  const combinationFilter = $("combination-filter");
  if (["with", "without"].includes(params.get("belegung")))
    combinationFilter.value = params.get("belegung");

  function persist() {
    const url = new URL(location.href);
    for (const key of [
      "druck",
      "seite",
      "merkmal",
      "skala",
      "matrix",
      "belegung",
    ])
      url.searchParams.delete(key);
    if (state.scope !== defaults.scope)
      url.searchParams.set("druck", state.scope);
    if (state.kind !== defaults.kind) url.searchParams.set("seite", state.kind);
    if (state.field !== defaults.field)
      url.searchParams.set("merkmal", state.field);
    if ($("scale").value === "share") url.searchParams.set("skala", "anteil");
    if (fullMatrix.checked) url.searchParams.set("matrix", "alle");
    if (combinationFilter.value !== "all")
      url.searchParams.set("belegung", combinationFilter.value);
    $("reset").disabled = ![
      "druck",
      "seite",
      "merkmal",
      "skala",
      "matrix",
      "belegung",
    ].some((key) => url.searchParams.has(key));
    history.replaceState(null, "", url);
  }

  function render(focusId) {
    const scope = data.scopes[state.scope];
    const scopedTotal = Object.values(scope).reduce(
      (n, section) => n + section.total,
      0,
    );
    const allPages = Object.values(data.scopes.all).reduce(
      (n, section) => n + section.total,
      0,
    );
    $("population").textContent =
      state.scope === "all"
        ? count.format(scopedTotal) + " Wiki-Seiten"
        : count.format(scopedTotal) +
          " von " +
          count.format(allPages) +
          " Wiki-Seiten";

    mobileField.value = state.field;
    table.classList.toggle("full-matrix", fullMatrix.checked);
    $("all-wiki").setAttribute("aria-pressed", String(state.scope === "all"));
    const head = node("thead");
    const headings = head.insertRow();
    for (const label of ["Seitenfunktion", ...data.fields]) {
      const cell = node("th", fieldLabel(label));
      if (label === "Seitenfunktion") cell.className = "row-heading";
      else setColumn(cell, label);
      cell.scope = "col";
      headings.append(cell);
    }
    const body = node("tbody");
    for (const [kind, label] of Object.entries(kinds)) {
      const row = body.insertRow();
      const section = scope[kind];
      const total = section?.total || 0;
      const title = node("th", label + " (" + count.format(total) + ")");
      title.scope = "row";
      row.append(title);
      for (const [index, field] of data.fields.entries()) {
        const n = fieldCount(section?.fields[field] || {});
        const ratio = total ? n / total : 0;
        const button = node("button", total ? percent.format(ratio) : "—");
        button.type = "button";
        button.className = ratio > 0.78 ? "cell dark" : "cell";
        button.id = "cell-" + kind + "-" + index;
        button.disabled = !total;
        button.style.setProperty(
          "--tile",
          "hsl(335 25% " + (96 - 58 * ratio) + "%)",
        );
        button.setAttribute(
          "aria-pressed",
          String(state.kind === kind && state.field === field),
        );
        const spoken =
          label +
          ", " +
          fieldLabel(field) +
          ", " +
          count.format(n) +
          " von " +
          count.format(total);
        button.setAttribute("aria-label", spoken);
        button.onclick = () => {
          state.kind = kind;
          state.field = field;
          render(button.id);
        };
        const cell = row.insertCell();
        setColumn(cell, field);
        cell.append(button);
      }
    }
    table.replaceChildren(head, body);
    drawProvenance(scope[state.kind]);
    drawMatches();
    drawReach();
    drawCombinations(scope[state.kind]);
    persist();
    if (focusId) $(focusId)?.focus({ preventScroll: true });
  }

  function setColumn(cell, field) {
    cell.dataset.column = field;
    cell.toggleAttribute("data-current", state.field === field);
  }

  function drawProvenance(section) {
    const stats = section?.fields[state.field] || {};
    const total = fieldCount(stats);
    $("selection").textContent =
      kinds[state.kind] +
      " / " +
      fieldLabel(state.field) +
      " / " +
      count.format(total) +
      " von " +
      count.format(section?.total || 0) +
      " Wiki-Seiten mit Wert";
    const plot = $("provenance");
    plot.replaceChildren();
    if (!total) {
      plot.append(node("p", "Für diese Auswahl liegen keine Feldwerte vor."));
      return;
    }
    const entries = Object.entries(stats);
    const sharedMax = Math.max(...entries.map(([, evidence]) => sum(evidence)));
    const share = $("scale").value === "share";
    const axis = node("div");
    axis.className = "bar-row axis";
    const ticks = node("span");
    ticks.className = "axis-labels";
    ticks.append(
      node("span", share ? "0 %" : "0"),
      node("span", share ? "100 %" : count.format(sharedMax)),
    );
    axis.append(ticks);
    plot.append(axis);
    for (const [method, evidence] of entries) {
      const row = node("div");
      row.className = "bar-row";
      const methodLabel = methods[method] || method;
      const values = sum(evidence);
      const bar = node("div");
      bar.className = "bar";
      bar.setAttribute("role", "img");
      const label = [];
      const breakdown = node("ul");
      breakdown.className = "legend";
      const evidenceOrder = new Set([
        ...Object.keys(sources),
        ...Object.keys(evidence),
      ]);
      for (const source of evidenceOrder) {
        const n = evidence[source];
        if (!n) continue;
        const [text, color] = sources[source] || [source, "#7b726b"];
        const segment = node("span");
        segment.style.setProperty(
          "--width",
          (100 * n) / (share ? values : sharedMax) + "%",
        );
        segment.style.setProperty("--fill", color);
        segment.title =
          text +
          " / " +
          count.format(n) +
          " (" +
          percent.format(n / values) +
          ")";
        label.push(segment.title);
        const item = node("li", segment.title);
        item.style.setProperty("--fill", color);
        breakdown.append(item);
        bar.append(segment);
      }
      bar.setAttribute("aria-label", methodLabel + ", " + label.join("; "));
      row.append(
        node("span", methodLabel + " (" + count.format(values) + ")"),
        bar,
      );
      plot.append(row, breakdown);
    }
  }

  function drawCombinations(section) {
    const total = section?.total || 0;
    const bit = 1 << data.fields.indexOf(state.field);
    const filter = combinationFilter.value;
    const rows = Object.entries(section?.combinations || {})
      .filter(
        ([mask]) =>
          filter === "all" ||
          Boolean(Number(mask) & bit) === (filter === "with"),
      )
      .sort(
        ([a, countA], [b, countB]) => countB - countA || Number(a) - Number(b),
      );
    const shown = rows.reduce((n, [, pages]) => n + pages, 0);
    const label = fieldLabel(state.field);
    combinationFilter.options[1].text = "Mit " + label;
    combinationFilter.options[2].text = "Ohne " + label;
    $("combination-scope").textContent =
      kinds[state.kind] +
      " / " +
      count.format(shown) +
      " von " +
      count.format(total) +
      " Wiki-Seiten";
    const plot = $("combination-results");
    plot.replaceChildren();
    if (!rows.length) {
      plot.append(node("p", "Keine Wiki-Seiten für diese Auswahl."));
      return;
    }
    const table = node("table");
    table.setAttribute("aria-label", "Exakte Belegung der sechs RDF-Felder");
    const head = table.createTHead().insertRow();
    const shortLabels = {
      Sprache: "Spr.",
      Verlag: "Verl.",
      Übersetzer: "Übers.",
      Seitenzahl: "Umf.",
    };
    for (const field of data.fields) {
      const th = node("th", shortLabels[field] || field);
      th.scope = "col";
      th.setAttribute("aria-label", fieldLabel(field));
      th.classList.toggle("selected-field", field === state.field);
      head.append(th);
    }
    for (const label of ["Seiten", "Anteil"]) {
      const th = node("th", label);
      th.scope = "col";
      if (label === "Anteil")
        th.setAttribute(
          "aria-label",
          "Anteil an allen Seiten dieser Seitenfunktion im Ausschnitt",
        );
      head.append(th);
    }
    const body = table.createTBody();
    for (const [mask, pages] of rows) {
      const row = body.insertRow();
      for (const [index, field] of data.fields.entries()) {
        const present = Boolean(Number(mask) & (1 << index));
        const cell = row.insertCell();
        cell.className = "dot";
        cell.classList.toggle("selected-field", field === state.field);
        cell.setAttribute("aria-label", present ? "Belegt" : "Leer");
        const mark = node("span", present ? "●" : "·");
        mark.setAttribute("aria-hidden", "true");
        cell.append(mark);
      }
      const share = node("td", percent.format(pages / total));
      share.className = "combination-share";
      share.style.setProperty("--share", (100 * pages) / total + "%");
      row.append(node("td", count.format(pages)), share);
    }
    plot.append(table);
  }

  function drawReach() {
    const all = data.scopes.all;
    const labels = [
      "Ohne Vorschlag",
      "Nur Ein-Ziel-Gruppe",
      "Nur Mehrziel-Gruppe",
      "Beide Gruppen",
    ];
    const colors = ["#e2d9d1", "#527c8f", "#9a5b75", "#604a75"];
    const list = $("reach");
    list.replaceChildren();
    for (const [kind, label] of Object.entries(kinds)) {
      const section = all[kind];
      if (!section?.total) continue;
      const button = node("button");
      button.id = "reach-" + kind;
      button.type = "button";
      button.className = "reach-row";
      button.setAttribute("aria-pressed", String(kind === state.kind));
      const bar = node("span");
      bar.className = "bar";
      bar.setAttribute("aria-hidden", "true");
      const reach = section.printReach;
      for (const [index, n] of reach.entries()) {
        const segment = node("span");
        segment.style.setProperty("--fill", colors[index]);
        segment.style.setProperty("--width", (100 * n) / section.total + "%");
        bar.append(segment);
      }
      button.append(
        node("span", label + " (" + count.format(section.total) + ")"),
        bar,
      );
      button.onclick = () => {
        state.kind = kind;
        render(button.id);
      };
      list.append(button);
    }
    const selected = all[state.kind];
    const counts = $("reach-counts");
    counts.replaceChildren();
    if (!selected?.total) return;
    for (const [index, n] of selected.printReach.entries()) {
      const row = node("div");
      row.style.setProperty("--fill", colors[index]);
      row.append(
        node("dt", labels[index]),
        node(
          "dd",
          count.format(n) + " / " + percent.format(n / selected.total),
        ),
      );
      counts.append(row);
    }
    counts.setAttribute(
      "aria-label",
      kinds[state.kind] +
        ", alle " +
        count.format(selected.total) +
        " Wiki-Seiten",
    );
  }

  function drawMatches() {
    const total = sum(data.printCounts);
    $("print-total").textContent = count.format(total) + " Druckobjekte";
    const buttons = $("matches");
    buttons.replaceChildren();
    for (const [key, label] of Object.entries(groups)) {
      const n = data.printCounts[key];
      const button = node(key === "zero" ? "div" : "button");
      button.id = "match-" + key;
      button.className = "bar-row match";

      const bar = node("span");
      bar.className = "bar";
      bar.setAttribute("aria-hidden", "true");
      const segment = node("span");
      segment.style.setProperty("--fill", "#85516a");
      segment.style.setProperty(
        "--width",
        (total ? (n / total) * 100 : 0) + "%",
      );
      bar.append(segment);
      button.append(node("span", label), bar, node("strong", count.format(n)));
      if (key !== "zero") {
        button.type = "button";
        button.setAttribute("aria-pressed", String(state.scope === key));
        button.setAttribute(
          "aria-label",
          label + ", " + count.format(n) + " Druckobjekte",
        );
        button.onclick = () => {
          state.scope = state.scope === key ? "all" : key;
          render(button.id);
        };
      }
      buttons.append(button);
    }
  }

  $("all-wiki").onclick = () => {
    state.scope = "all";
    render();
  };
  mobileField.onchange = () => {
    state.field = mobileField.value;
    render();
  };
  fullMatrix.onchange = () => render();
  $("reset").onclick = () => {
    Object.assign(state, defaults);
    $("scale").value = "count";
    fullMatrix.checked = false;
    combinationFilter.value = "all";
    render("all-wiki");
  };
  combinationFilter.onchange = () => {
    drawCombinations(data.scopes[state.scope][state.kind]);
    persist();
  };
  $("scale").onchange = () => {
    drawProvenance(data.scopes[state.scope][state.kind]);
    persist();
  };
  render();
  $("loading").hidden = true;
  $("charts").hidden = false;
}
