// Field route page: every pair of one Wiki page and one field takes exactly
// one path through four stages, so the widths of each column add up to the
// pairs in the selection. Links keep the colour of the pair's origin, and an
// LLM value is drawn hatched so that it never looks stronger than a rule value.
const $ = (id) => document.getElementById(id);
const count = new Intl.NumberFormat("de");
const SVG = "http://www.w3.org/2000/svg";
const KINDS = {
  "edition-page": "Ausgabenseiten",
  "work-hub": "Werkübersichten",
  "author-page": "Autorenseiten",
  other: "Sonstige Seiten",
  undetermined: "Unbestimmte Seitenfunktion",
};
const STAGES = [
  {
    key: "origin",
    title: "Erzeugung",
    cats: {
      regex: ["Regel", "Eine Regel hat den Wert aus dem Eintrag gelesen."],
      llm: [
        "LLM-Ergänzung",
        "Ein Sprachmodell hat eine Lücke der Regeln gefüllt. Der Wert stammt aus einem eingefrorenen Lauf und ist nicht geprüft.",
      ],
      "rule-gap": [
        "Lücke nach Regel",
        "Eine Regel hat das Feld bewusst leer gelassen.",
      ],
      missing: [
        "Leer in der Quelle",
        "Der Eintrag nennt für dieses Feld nichts.",
      ],
      other: ["Verfahren offen", "Für den Wert ist kein Verfahren verzeichnet."],
    },
  },
  {
    key: "evidence",
    title: "Beleg",
    cats: {
      passage: [
        "Textstelle",
        "Der Wert ist an einer Stelle des Eintrags verortet.",
      ],
      "category-markup": [
        "Wiki-Kategorie",
        "Der Wert stammt aus einer Kategorie der Seite.",
      ],
      "page-title": ["Seitentitel", "Der Wert stammt aus dem Seitentitel."],
      repeated: [
        "Mehrere mögliche Stellen",
        "Der Wert steht mehrfach im Eintrag, die Stelle ist nicht eindeutig.",
      ],
      "not-verbatim": [
        "Kein wörtlicher Treffer",
        "Der Wert steht nicht wörtlich im Eintrag.",
      ],
      "not-displayed": [
        "Im Lesetext ausgeblendet",
        "Die Stelle liegt in einem Teil, den der Lesetext nicht zeigt.",
      ],
      none: ["Ohne Feldnachweis", "Zum Wert ist kein Nachweis verzeichnet."],
      "no-value": ["Kein Wert", "Das Feld ist leer, es gibt nichts zu belegen."],
    },
  },
  {
    key: "review",
    title: "Prüfstand",
    cats: {
      "not-reviewed": [
        "Nicht geprüft",
        "Weder eine Person noch eine exakte Regel hat das Feld geprüft.",
      ],
      proposed: [
        "Vorgeschlagen",
        "Eine Entscheidung liegt nur als Vorschlag vor, etwa von LLM-Agenten. Sie bestätigt nichts.",
      ],
      contested: ["Strittig", "Konkurrierende Lesarten sind offen."],
      confirmed: [
        "Bestätigt",
        "Eine Person oder eine exakte Regel hat den Wert bestätigt.",
      ],
    },
  },
  {
    key: "tei",
    title: "TEI-Export",
    cats: {
      same: [
        "Gleicher Wert",
        "Eine Publikation der Seite trägt im TEI wörtlich diesen Wert.",
      ],
      different: [
        "Anderer Wert",
        "Die Publikationen der Seite tragen im TEI für das Feld nur andere Werte.",
      ],
      added: [
        "Im TEI ergänzt",
        "Das Feld ist im flachen Datensatz leer, die Publikationsschicht der Seite liefert im TEI einen Wert.",
      ],
      absent: [
        "Kein Wert im TEI",
        "Die Seite hat Publikationen im TEI, keine trägt das Feld.",
      ],
      "no-publication": [
        "Seite ohne Publikation",
        "Die Seite gibt im TEI keine Publikation, etwa eine Autorenseite ohne Publikationsschicht. Ihr Feld erreicht den Export nicht.",
      ],
    },
  },
];
// Origin colours match the field states of the holdings page.
const ORIGIN_FILL = {
  regex: "#527c8f",
  llm: "url(#hatch-llm)",
  "rule-gap": "#c4a98f",
  missing: "#ddd3c9",
  other: "#776686",
};
const fieldLabel = (field) => (field === "Seitenzahl" ? "Umfang" : field);
const pairs = (n) => count.format(n) + (n === 1 ? " Paar" : " Paare");
const PAGE_SIZE = 40;

function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
function svg(tag, attrs = {}, parent) {
  const el = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  parent?.append(el);
  return el;
}

load();

async function load() {
  try {
    if (!globalThis.d3?.sankey) throw new Error("d3-sankey missing");
    const response = await fetch("fields.json");
    if (!response.ok) throw new Error(response.status);
    init(await response.json());
  } catch {
    $("route-status").textContent = "Die Feldwege konnten nicht geladen werden.";
  }
}

function init(data) {
  const stageKeys = STAGES.map((stage) => data.stages[stage.key]);
  // Decode every pair once: [page index, field index, origin, evidence, review, tei].
  const units = [];
  for (const [f, field] of data.fields.entries())
    for (const [i, code] of data.codes[field].entries())
      units.push([
        i,
        f,
        Math.floor(code / 1000),
        Math.floor(code / 100) % 10,
        Math.floor(code / 10) % 10,
        code % 10,
      ]);
  const catKey = (col, index) => stageKeys[col][index];
  const label = (col, index) => STAGES[col].cats[catKey(col, index)]?.[0] ?? catKey(col, index);

  // A flow out of the first column is named by its origin already.
  const flowName = ({ col, a, b, origin }) =>
    (col ? label(0, origin) + ": " : "") + label(col, a) + " nach " + label(col + 1, b);

  const params = new URLSearchParams(location.search);
  const state = {
    field: data.fields.includes(params.get("merkmal")) ? params.get("merkmal") : "",
    kind: Object.hasOwn(KINDS, params.get("seite")) ? params.get("seite") : "",
    pick: parsePick(params.get("wahl")),
    listed: PAGE_SIZE,
  };

  const fieldSelect = $("route-field");
  fieldSelect.add(new Option("Alle sechs Felder", ""));
  for (const field of data.fields) fieldSelect.add(new Option(fieldLabel(field), field));
  const kindSelect = $("route-kind");
  kindSelect.add(new Option("Alle Seitenfunktionen", ""));
  for (const kind of data.kinds) kindSelect.add(new Option(KINDS[kind] ?? kind, kind));

  const checks = data.checks;
  if (checks.teiDiffering || checks.teiMissingPages) {
    $("route-warning").hidden = false;
    $("route-warning").textContent =
      "Der TEI-Export passt nicht zum flachen Datensatz: " +
      count.format(checks.teiDiffering) +
      " Werte weichen ab, " +
      count.format(checks.teiMissingPages) +
      " Seiten fehlen. Die Spalte TEI-Export ist vermutlich veraltet.";
  }

  function parsePick(text) {
    const parts = (text || "").split(".").map(Number);
    if (!parts.every(Number.isInteger)) return null;
    if (parts.length === 2 && parts[0] >= 0 && parts[0] < 4) return { col: parts[0], cat: parts[1] };
    if (parts.length === 4 && parts[0] >= 0 && parts[0] < 3)
      return { col: parts[0], a: parts[1], b: parts[2], origin: parts[3] };
    return null;
  }
  const pickKey = (pick) =>
    !pick ? "" : "a" in pick ? [pick.col, pick.a, pick.b, pick.origin].join(".") : pick.col + "." + pick.cat;
  const inPick = (unit, pick) =>
    "a" in pick
      ? unit[2] === pick.origin && unit[2 + pick.col] === pick.a && unit[3 + pick.col] === pick.b
      : unit[2 + pick.col] === pick.cat;

  function scoped() {
    const f = state.field ? data.fields.indexOf(state.field) : -1;
    const k = state.kind ? data.kinds.indexOf(state.kind) : -1;
    return units.filter(
      (unit) => (f < 0 || unit[1] === f) && (k < 0 || data.pages.kind[unit[0]] === k),
    );
  }

  function persist() {
    const url = new URL(location.href);
    for (const key of ["merkmal", "seite", "wahl"]) url.searchParams.delete(key);
    if (state.field) url.searchParams.set("merkmal", state.field);
    if (state.kind) url.searchParams.set("seite", state.kind);
    if (state.pick) url.searchParams.set("wahl", pickKey(state.pick));
    history.replaceState(null, "", url);
  }

  function render(focusKey) {
    fieldSelect.value = state.field;
    kindSelect.value = state.kind;
    const scope = scoped();
    if (state.pick && !scope.some((unit) => inPick(unit, state.pick))) state.pick = null;
    $("route-total").textContent =
      pairs(scope.length) +
      " aus Wiki-Seite und Feld" +
      (state.field ? "" : ", sechs Felder je Seite");
    draw(scope);
    list(scope);
    persist();
    if (focusKey)
      $("route").querySelector('[data-key="' + focusKey + '"]')?.focus({ preventScroll: true });
  }

  function draw(scope) {
    const nodeValue = new Map();
    const linkValue = new Map();
    const picked = new Map();
    for (const unit of scope) {
      const chosen = state.pick && inPick(unit, state.pick);
      for (let col = 0; col < 4; col++) {
        const id = col + "." + unit[2 + col];
        nodeValue.set(id, (nodeValue.get(id) || 0) + 1);
        if (col === 3) break;
        const key = [col, unit[2 + col], unit[3 + col], unit[2]].join(".");
        linkValue.set(key, (linkValue.get(key) || 0) + 1);
        if (chosen) picked.set(key, (picked.get(key) || 0) + 1);
      }
    }
    const host = $("route");
    const width = Math.max(host.parentElement.clientWidth, 680);
    const height = width < 760 ? 420 : 470;
    host.setAttribute("viewBox", "0 0 " + width + " " + height);
    host.setAttribute("width", width);
    host.setAttribute("height", height);
    host.replaceChildren();
    const defs = svg("defs", {}, host);
    const hatch = svg(
      "pattern",
      { id: "hatch-llm", width: 5, height: 5, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" },
      defs,
    );
    svg("rect", { width: 5, height: 5, fill: "#f3e3d2" }, hatch);
    svg("line", { x1: 0, y1: 0, x2: 0, y2: 5, stroke: "#ab6c28", "stroke-width": 2.4 }, hatch);

    const nodes = [...nodeValue.keys()].map((id) => {
      const [col, cat] = id.split(".").map(Number);
      return { id, col, cat };
    });
    const links = [...linkValue].map(([key, value]) => {
      const [col, a, b, origin] = key.split(".").map(Number);
      return { key, source: col + "." + a, target: col + 1 + "." + b, value, origin, col, a, b };
    });
    if (!links.length) {
      svg("text", { x: 8, y: 40, class: "route-empty" }, host).textContent =
        "Für diese Auswahl gibt es keine Paare.";
      return;
    }
    const right = width < 760 ? 150 : 175;
    const layout = d3
      .sankey()
      .nodeId((d) => d.id)
      .nodeAlign((d) => d.col)
      .nodeSort((a, b) => a.cat - b.cat)
      .linkSort((a, b) => a.origin - b.origin)
      .nodeWidth(12)
      .nodePadding(16)
      .extent([
        [2, 30],
        [width - right, height - 6],
      ]);
    const graph = layout({ nodes: nodes.map((d) => ({ ...d })), links: links.map((d) => ({ ...d })) });

    const columns = new Map(graph.nodes.map((d) => [d.col, d.x0]));
    for (const [col, x] of columns) {
      const stage = STAGES[col];
      let title = stage.title;
      if (stage.key === "review" && !nodeValue.has(col + "." + stageKeys[col].indexOf("confirmed")))
        title += ", bestätigt 0";
      svg("text", { x, y: 16, class: "route-column" }, host).textContent = title;
    }

    const path = d3.sankeyLinkHorizontal();
    const flows = svg("g", { class: "flows" }, host);
    const overlay = svg("g", { class: "picked", "aria-hidden": "true" }, host);
    for (const link of graph.links) {
      const origin = catKey(0, link.origin);
      const d = path(link);
      const flow = svg(
        "path",
        {
          d,
          class: "flow" + (origin === "llm" ? " llm" : ""),
          stroke: ORIGIN_FILL[origin],
          "stroke-width": Math.max(1, link.width),
          tabindex: 0,
          role: "button",
          "data-key": link.key,
          "aria-label": flowName(link) + ", " + pairs(link.value),
          "aria-pressed": String(pickKey(state.pick) === link.key),
        },
        flows,
      );
      svg("title", {}, flow).textContent = flow.getAttribute("aria-label");
      const share = picked.get(link.key);
      if (share)
        svg(
          "path",
          {
            d,
            class: "flow-picked",
            stroke: ORIGIN_FILL[origin],
            "stroke-width": Math.max(1.5, (link.width * share) / link.value),
          },
          overlay,
        );
    }
    host.classList.toggle("has-pick", Boolean(state.pick));

    const boxes = svg("g", { class: "nodes" }, host);
    for (const item of graph.nodes) {
      const key = item.col + "." + item.cat;
      const name = label(item.col, item.cat);
      const group = svg("g", { class: "node" }, boxes);
      svg(
        "rect",
        {
          x: item.x0,
          y: item.y0,
          width: item.x1 - item.x0,
          height: Math.max(1, item.y1 - item.y0),
          fill: item.col === 0 ? ORIGIN_FILL[catKey(0, item.cat)] : "#655a55",
          tabindex: 0,
          role: "button",
          "data-key": key,
          "aria-label": STAGES[item.col].title + ": " + name + ", " + pairs(item.value),
          "aria-pressed": String(pickKey(state.pick) === key),
        },
        group,
      );
      const text = svg(
        "text",
        { x: item.x1 + 5, y: (item.y0 + item.y1) / 2, dy: "0.35em", class: "route-label" },
        group,
      );
      text.textContent = name + " " + count.format(item.value);
    }
  }

  function list(scope) {
    const pick = state.pick;
    const table = $("pick-table");
    const body = table.tBodies[0];
    body.replaceChildren();
    $("pick-clear").hidden = !pick;
    if (!pick) {
      $("pick-title").textContent = "Auswahl";
      $("pick-definition").textContent =
        "Einen Knoten oder Fluss wählen, um die Seiten dahinter zu sehen.";
      table.hidden = true;
      $("pick-more").hidden = true;
      return;
    }
    const chosen = scope.filter((unit) => inPick(unit, pick));
    const isLink = "a" in pick;
    const target = isLink ? [pick.col + 1, pick.b] : [pick.col, pick.cat];
    $("pick-title").textContent =
      (isLink
        ? flowName(pick)
        : STAGES[pick.col].title + ": " + label(pick.col, pick.cat)) +
      ", " +
      pairs(chosen.length);
    $("pick-definition").textContent = STAGES[target[0]].cats[catKey(...target)]?.[1] ?? "";
    table.hidden = false;
    table.classList.toggle("one-field", Boolean(state.field));
    for (const unit of chosen.slice(0, state.listed)) {
      const [index, f] = unit;
      const row = body.insertRow();
      const head = node("th");
      head.scope = "row";
      const link = node("a", data.pages.title[index]);
      link.href =
        "bestand.html?einheit=w" +
        data.pages.id[index] +
        "&merkmal=" +
        encodeURIComponent(data.fields[f]);
      head.append(link);
      row.append(head);
      row.insertCell().textContent = fieldLabel(data.fields[f]);
      row.insertCell().textContent = KINDS[data.kinds[data.pages.kind[index]]];
      row.insertCell().textContent = [0, 1, 2, 3].map((col) => label(col, unit[2 + col])).join(" → ");
    }
    $("pick-more").hidden = chosen.length <= state.listed;
    $("pick-more").textContent =
      "Weitere zeigen (" + count.format(chosen.length - Math.min(chosen.length, state.listed)) + ")";
  }

  function choose(key) {
    const pick = parsePick(key);
    state.pick = pick && pickKey(state.pick) !== key ? pick : null;
    state.listed = PAGE_SIZE;
    render(key);
  }

  const host = $("route");
  host.addEventListener("click", (event) => {
    const key = event.target.closest("[data-key]")?.dataset.key;
    if (key) choose(key);
  });
  host.addEventListener("keydown", (event) => {
    const key = event.target.closest("[data-key]")?.dataset.key;
    if (key && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      choose(key);
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && state.pick) {
      const key = pickKey(state.pick);
      state.pick = null;
      render(key);
    }
  });
  fieldSelect.onchange = () => {
    state.field = fieldSelect.value;
    state.listed = PAGE_SIZE;
    render();
  };
  kindSelect.onchange = () => {
    state.kind = kindSelect.value;
    state.listed = PAGE_SIZE;
    render();
  };
  $("pick-more").onclick = () => {
    state.listed += PAGE_SIZE * 5;
    render();
    $("pick-more").focus();
  };
  $("pick-clear").onclick = () => {
    state.pick = null;
    render();
    host.querySelector("[data-key]")?.focus();
  };

  $("route-status").hidden = true;
  $("route-body").hidden = false;
  render();
  let lastWidth = host.parentElement.clientWidth;
  new ResizeObserver(() => {
    const width = host.parentElement.clientWidth;
    if (width === lastWidth) return;
    lastWidth = width;
    draw(scoped());
  }).observe(host.parentElement);
}
