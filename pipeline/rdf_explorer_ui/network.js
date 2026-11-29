// Proposal network: connected components over print objects and Wiki targets.
// The matrix partitions the components by shape and by what they hold on the
// Wiki side; components, print objects and targets are counted apart.
const $ = (id) => document.getElementById(id);
const count = new Intl.NumberFormat("de");
const UNITS = {
  komponenten: ["components", "Komponente", "Komponenten"],
  druckobjekte: ["print", "Druckobjekt", "Druckobjekte"],
  ziele: ["targets", "Wiki-Ziel", "Wiki-Ziele"],
};
const SHAPES = [
  ["Ein Wiki-Ziel", "1 Druckobjekt"],
  ["Ein Wiki-Ziel", "Mehrere Druckobjekte"],
  ["Mehrere Wiki-Ziele", "1 Druckobjekt"],
  ["Mehrere Wiki-Ziele", "Mehrere Druckobjekte"],
];
const STATES = [
  "Eine Publikation",
  "Eine Seite insgesamt",
  "Seite und eine ihrer Publikationen",
  "Mehrere Publikationen einer Seite",
  "Mehrere Wiki-Seiten",
];
const VOLUMES = { I: "Hauptband", A1: "Addendum I", A2: "Addendum II" };
const FIELDS = {
  place: "Ort",
  publisher: "Verlag",
  extent: "Umfang",
  translator: "Übersetzer",
};
// A component above either bound opens page by page instead of all at once.
const LARGE_PAGES = 6;
const LARGE_PRINT = 60;
const NEIGHBOURS = 10;
const LIST_STEP = 5;
const EDGE_STEP = 15;

function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
const plural = (n, [, one, many]) =>
  count.format(n) + " " + (n === 1 ? one : many);
const lowerFirst = (text) => text[0].toLowerCase() + text.slice(1);
const shapeText = (index) =>
  SHAPES[index][1] + ", " + lowerFirst(SHAPES[index][0]);

load();

async function load() {
  try {
    const response = await fetch("network.json");
    if (!response.ok) throw new Error(response.status);
    init(await response.json());
  } catch {
    $("net-status").textContent =
      "Das Vorschlagsnetz konnte nicht geladen werden.";
  }
}

function init(data) {
  const printCount = data.print.id.length;
  const targetCount = data.targets.iri.length;
  const componentOf = { print: new Int32Array(printCount), targets: new Int32Array(targetCount) };
  data.components.forEach((c, index) => {
    for (const p of c.print) componentOf.print[p] = index;
    for (const t of c.targets) componentOf.targets[t] = index;
  });
  const edgesOf = { print: new Map(), targets: new Map() };
  for (const edge of data.edges) {
    for (const [side, key] of [
      ["print", edge[0]],
      ["targets", edge[1]],
    ]) {
      if (!edgesOf[side].has(key)) edgesOf[side].set(key, []);
      edgesOf[side].get(key).push(edge);
    }
  }
  const byId = new Map(data.components.map((c, index) => [c.id, index]));
  const printIndex = new Map(data.print.id.map((id, index) => [id, index]));
  const targetIndex = new Map(data.targets.iri.map((iri, index) => [iri, index]));

  const params = new URLSearchParams(location.search);
  const pickIndex = (value, length) => {
    const n = Number(value);
    return value !== null && Number.isInteger(n) && n >= 0 && n < length ? n : null;
  };
  const view = {
    unit: UNITS[params.get("zaehlen")] ? params.get("zaehlen") : "komponenten",
    shape: pickIndex(params.get("form"), SHAPES.length),
    state: pickIndex(params.get("ziele"), STATES.length),
    component: null,
    expanded: [],
    listed: LIST_STEP,
    edges: EDGE_STEP,
  };
  // A print object identifier opens the component that holds it.
  const wanted = params.get("komponente");
  if (wanted !== null) {
    const index = byId.get(wanted) ?? componentOf.print[printIndex.get(wanted)];
    if (printIndex.has(wanted) || byId.has(wanted)) view.component = index;
  }
  if (view.component !== null)
    view.expanded = (params.get("seiten") || "")
      .split(".")
      .map(Number)
      .filter((page) => data.components[view.component].pages.includes(page));

  const unitKey = () => UNITS[view.unit][0];
  const sizeOf = (c) => ({ components: 1, print: c.print.length, targets: c.targets.length })[unitKey()];
  const selected = () =>
    data.components.filter(
      (c) =>
        (view.shape === null || data.shapes[view.shape] === c.shape) &&
        (view.state === null || data.states[view.state] === c.state),
    );
  const pageTitle = (page) => data.pages[page]?.title ?? "Wiki-Seite " + page;
  const volumeOf = (id) => VOLUMES[id.split("/")[0]] ?? "";
  const targetLabel = (t) => {
    const iri = data.targets.iri[t];
    if (iri.startsWith("klawiter:entry/")) return "Seite insgesamt";
    const pub = data.pages[data.targets.page[t]]?.publications.find(([id]) => id === iri);
    return pub?.[1] || iri.replace(/^klawiter:publication\//, "");
  };
  const fieldText = (evidence) =>
    evidence
      .map(([fields]) => data.fieldSets[fields].map((f) => FIELDS[f] ?? f).join(", "))
      .join(" oder ");
  const ruleText = (evidence) =>
    [...new Set(evidence.map(([, rule]) => data.rules[rule]))].join(", ");
  const bestand = (kind, key) =>
    "bestand.html?einheit=" + encodeURIComponent(kind + key);

  function href(change) {
    const next = { ...view, ...change };
    const url = new URLSearchParams();
    if (next.unit !== "komponenten") url.set("zaehlen", next.unit);
    if (next.shape !== null) url.set("form", next.shape);
    if (next.state !== null) url.set("ziele", next.state);
    if (next.component !== null) {
      url.set("komponente", data.components[next.component].id);
      if (next.expanded.length) url.set("seiten", next.expanded.join("."));
    }
    const query = url.toString();
    return location.pathname + (query ? "?" + query : "");
  }
  function go(change, focusId) {
    Object.assign(view, change);
    history.replaceState(null, "", href({}));
    render();
    if (focusId) $(focusId)?.focus({ preventScroll: true });
  }
  // Links carry the full state, so they open in a new tab as well.
  function stateLink(text, change, id) {
    const link = node("a", text);
    link.href = href(change);
    if (id) link.id = id;
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;
      event.preventDefault();
      go(change, id);
    });
    return link;
  }

  function drawCaption() {
    const total = data.components.length;
    $("net-caption").textContent =
      plural(total, UNITS.komponenten) + ", also durch Vorschläge verbundene Gruppen," +
      " aus " +
      count.format(printCount) +
      " Druckobjekten und " +
      count.format(targetCount) +
      " Wiki-Zielen";
    $("net-outside").textContent =
      plural(data.inventory - printCount, UNITS.druckobjekte) +
      " ohne Vorschlag stehen außerhalb des Netzes. Alle Vorschläge sind unbestätigt.";
    $("net-unit").value = view.unit;
    const shape = $("net-shape");
    shape.replaceChildren(new Option("Alle Formen", ""));
    SHAPES.forEach((_, index) =>
      shape.add(new Option(shapeText(index), index, false, index === view.shape)),
    );
  }

  function drawMatrix() {
    const table = $("net-matrix");
    table.replaceChildren();
    const counts = data.counts[unitKey()];
    const cell = (s, shape) => counts[data.states[s]][data.shapes[shape]];
    const rowTotal = (s) => data.shapes.reduce((n, _, shape) => n + cell(s, shape), 0);
    const colTotal = (shape) => data.states.reduce((n, _, s) => n + cell(s, shape), 0);
    const total = data.states.reduce((n, _, s) => n + rowTotal(s), 0);
    let largest = 1;
    for (let s = 0; s < STATES.length; s++)
      for (let shape = 0; shape < SHAPES.length; shape++)
        largest = Math.max(largest, cell(s, shape));
    table.classList.toggle("one-shape", view.shape !== null);

    const head = table.createTHead();
    const groups = head.insertRow();
    groups.className = "net-groups";
    groups.append(node("td"));
    for (const label of ["Ein Wiki-Ziel", "Mehrere Wiki-Ziele"]) {
      const th = node("th", label);
      th.colSpan = 2;
      th.scope = "colgroup";
      groups.append(th);
    }
    groups.append(node("td"));
    const shapes = head.insertRow();
    const corner = node("th", "Die Wiki-Ziele sind", "net-corner");
    corner.scope = "col";
    shapes.append(corner);
    SHAPES.forEach(([targets, prints], shape) => {
      const th = node("th");
      th.scope = "col";
      th.dataset.shape = shape;
      if (shape === view.shape) th.dataset.current = "";
      const link = stateLink("", { shape: shape === view.shape ? null : shape, listed: LIST_STEP }, "net-shape-" + shape);
      link.append(node("span", targets + ", ", "net-inline-group"), prints);
      if (shape === view.shape) link.setAttribute("aria-current", "true");
      th.append(link);
      shapes.append(th);
    });
    const sum = node("th", "Zusammen");
    sum.scope = "col";
    shapes.append(sum);

    const body = table.createTBody();
    STATES.forEach((label, s) => {
      const row = body.insertRow();
      const th = node("th");
      th.scope = "row";
      const link = stateLink(label, { state: s === view.state ? null : s, listed: LIST_STEP }, "net-state-" + s);
      if (s === view.state) link.setAttribute("aria-current", "true");
      th.append(link);
      row.append(th);
      SHAPES.forEach((_, shape) => {
        const td = row.insertCell();
        td.dataset.shape = shape;
        if (shape === view.shape) td.dataset.current = "";
        const n = cell(s, shape);
        if (!n) return;
        const current = s === view.state && shape === view.shape;
        const link = stateLink(
          count.format(n),
          current ? { state: null, shape: null, listed: LIST_STEP } : { state: s, shape, listed: LIST_STEP },
          "net-cell-" + s + "-" + shape,
        );
        link.className = "cell net-cell";
        const strength = 8 + Math.round((82 * n) / largest);
        link.style.setProperty("--tile", `color-mix(in srgb, var(--accent) ${strength}%, #f4eee9)`);
        if (strength > 48) link.classList.add("dark");
        if (current) link.setAttribute("aria-current", "true");
        link.setAttribute(
          "aria-label",
          plural(n, UNITS[view.unit]) + ": " + SHAPES[shape].join(", ") + ", " + label,
        );
        td.append(link);
      });
      row.insertCell().textContent = count.format(rowTotal(s));
      row.lastChild.className = "net-total";
    });
    const foot = table.createTFoot().insertRow();
    const label = node("th", "Zusammen");
    label.scope = "row";
    foot.append(label);
    SHAPES.forEach((_, shape) => {
      const td = foot.insertCell();
      td.dataset.shape = shape;
      if (shape === view.shape) td.dataset.current = "";
      td.textContent = count.format(colTotal(shape));
    });
    foot.insertCell().textContent = count.format(total);
  }

  function componentName(c) {
    const weight = new Map();
    for (const t of c.targets) {
      const page = data.targets.page[t];
      weight.set(page, (weight.get(page) || 0) + (edgesOf.targets.get(t)?.length || 0));
    }
    const [first] = [...weight].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0];
    const rest = c.pages.length - 1;
    return pageTitle(first) + (rest ? " und " + plural(rest, [, "weitere Seite", "weitere Seiten"]) : "");
  }
  // The two marks cut across the Wiki-side classes; name them where the class does not.
  function marks(c) {
    const found = [];
    if (c.pageTarget && !["page", "page-and-publication"].includes(c.state))
      found.push("mit Ziel ganze Seite");
    if (c.competing && c.state !== "competing")
      found.push("mit konkurrierenden Publikationen einer Seite");
    return found;
  }
  function componentMeta(c) {
    return [
      plural(c.print.length, UNITS.druckobjekte),
      plural(c.targets.length, UNITS.ziele),
      ...marks(c),
    ].join(", ");
  }

  function drawList() {
    const list = selected().sort((a, b) => sizeOf(b) - sizeOf(a) || b.print.length - a.print.length || (a.id < b.id ? -1 : 1));
    const scope = [
      view.shape === null ? null : shapeText(view.shape),
      view.state === null ? null : lowerFirst(STATES[view.state]),
    ].filter(Boolean);
    $("net-list-title").textContent =
      plural(list.length, UNITS.komponenten) + (scope.length ? ": " + scope.join(", ") : "");
    const box = $("net-components");
    box.replaceChildren();
    for (const c of list.slice(0, view.listed)) {
      const index = data.components.indexOf(c);
      const item = node("li");
      const link = stateLink("", { component: index, expanded: [] }, "net-c-" + index);
      link.append(node("span", componentName(c), "net-name"), node("span", componentMeta(c), "net-meta"));
      if (index === view.component) link.setAttribute("aria-current", "true");
      item.append(link);
      box.append(item);
    }
    $("net-more").hidden = list.length <= view.listed;
  }

  let relink = () => {};
  let highlight = () => {};
  // The drawing element persists, so its listeners are bound once.
  const keyOf = (event) => {
    const key = event.target.closest?.("[data-key]")?.dataset.key;
    return key && key[0] !== "w" ? key : null;
  };
  $("net-drawing").addEventListener("pointerover", (event) => {
    const key = keyOf(event);
    if (key) highlight(key);
  });
  $("net-drawing").addEventListener("pointerleave", () => highlight(null));
  $("net-drawing").addEventListener("focusin", (event) => highlight(keyOf(event)));

  function drawComponent() {
    const panel = $("net-component");
    relink = () => {};
    highlight = () => {};
    if (view.component === null) {
      panel.hidden = true;
      return;
    }
    panel.hidden = false;
    const c = data.components[view.component];
    const large = c.pages.length > LARGE_PAGES || c.print.length > LARGE_PRINT;
    const members = new Set(c.targets);
    const printsOfPage = new Map();
    for (const t of c.targets) {
      const page = data.targets.page[t];
      if (!printsOfPage.has(page)) printsOfPage.set(page, new Set());
      for (const [p] of edgesOf.targets.get(t) || []) printsOfPage.get(page).add(p);
    }
    const bySize = [...printsOfPage].sort((a, b) => b[1].size - a[1].size || a[0] - b[0]).map(([page]) => page);
    if (!large) view.expanded = [];
    else if (!view.expanded.length) view.expanded = [bySize[0]];
    const open = large ? bySize.filter((page) => view.expanded.includes(page)) : bySize;

    $("net-component-title").textContent = componentName(c);
    $("net-component-meta").textContent =
      plural(c.print.length, UNITS.druckobjekte) +
      ", " +
      plural(c.targets.length, UNITS.ziele) +
      " auf " +
      plural(c.pages.length, [, "Wiki-Seite", "Wiki-Seiten"]) +
      ". " +
      [
        shapeText(data.shapes.indexOf(c.shape)),
        lowerFirst(STATES[data.states.indexOf(c.state)]),
        ...marks(c),
      ].join(", ") +
      ".";

    $("net-large").hidden = !large;
    if (large) {
      const pick = $("net-expand");
      pick.replaceChildren(new Option("Seite wählen", ""));
      for (const page of bySize)
        if (!open.includes(page))
          pick.add(new Option(pageTitle(page) + " (" + plural(printsOfPage.get(page).size, UNITS.druckobjekte) + ")", page));
      $("net-shown").textContent =
        count.format(open.length) + " von " + plural(c.pages.length, [, "Seite", "Seiten"]) + " aufgeklappt";
    }

    // Right side: open pages with all their publications, then neighbour pages.
    const right = [];
    for (const page of open) {
      const publications = data.pages[page]?.publications ?? [];
      const entries = publications.map(([iri]) => targetIndex.get(iri) ?? iri);
      const whole = targetIndex.get("klawiter:entry/" + page);
      if (whole !== undefined) entries.push(whole);
      for (const t of c.targets)
        if (data.targets.page[t] === page && !entries.includes(t)) entries.push(t);
      right.push({ page, entries });
    }
    const shownPrints = new Set();
    for (const page of open) for (const p of printsOfPage.get(page)) shownPrints.add(p);
    const neighbours = new Map();
    if (large)
      for (const p of shownPrints)
        for (const [, t] of edgesOf.print.get(p))
          if (!open.includes(data.targets.page[t])) {
            const page = data.targets.page[t];
            if (!neighbours.has(page)) neighbours.set(page, new Set());
            neighbours.get(page).add(p);
          }
    const shownNeighbours = [...neighbours]
      .sort((a, b) => b[1].size - a[1].size || a[0] - b[0])
      .slice(0, NEIGHBOURS);

    const drawing = $("net-drawing");
    drawing.replaceChildren();
    const leftColumn = node("div", undefined, "net-side net-prints");
    const rightColumn = node("div", undefined, "net-side");
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("aria-hidden", "true");
    const legend = node("p", "gestrichelt: vorgeschlagen", "net-legend");
    if (large)
      $("net-shown").textContent +=
        ", " + plural(shownPrints.size, UNITS.druckobjekte) + " gezeigt";

    const rightList = node("ul");
    const rowOf = new Map();
    let row = 0;
    for (const { page, entries } of right) {
      const group = node("li", undefined, "net-page");
      const head = node("div", undefined, "net-page-head");
      const title = node("a", pageTitle(page));
      title.href = bestand("w", page);
      title.dataset.key = "w" + page;
      head.append(title);
      if (large) {
        const close = node("button", "Zuklappen");
        close.type = "button";
        close.disabled = open.length === 1;
        close.onclick = () => go({ expanded: view.expanded.filter((p) => p !== page) }, "net-expand");
        head.append(close);
      }
      group.append(head);
      const targets = node("ul");
      for (const entry of entries) {
        const li = node("li");
        if (typeof entry === "number" && members.has(entry)) {
          const link = node("a", targetLabel(entry), "net-node");
          link.href = bestand("w", page);
          link.dataset.key = "t" + entry;
          rowOf.set("t" + entry, row++);
          li.append(link);
        } else if (typeof entry === "number") {
          const other = componentOf.targets[entry];
          li.className = "net-outside";
          li.append(stateLink(targetLabel(entry) + ", in anderer Komponente", { component: other, expanded: [] }));
        } else {
          const pub = data.pages[page].publications.find(([iri]) => iri === entry);
          li.className = "net-outside";
          li.append(node("span", (pub?.[1] || entry) + ", ohne Vorschlag"));
        }
        targets.append(li);
      }
      group.append(targets);
      rightList.append(group);
    }
    for (const [page, prints] of shownNeighbours) {
      const li = node("li", undefined, "net-neighbour");
      const button = node("button");
      button.type = "button";
      button.dataset.key = "n" + page;
      button.append(
        node("span", pageTitle(page)),
        node("span", plural(prints.size, UNITS.druckobjekte) + " der gezeigten auch hierher vorgeschlagen, aufklappen", "net-meta"),
      );
      button.onclick = () => go({ expanded: [...view.expanded, page] }, "net-expand");
      rowOf.set("n" + page, row++);
      li.append(button);
      rightList.append(li);
    }
    if (neighbours.size > shownNeighbours.length)
      rightList.append(
        node(
          "li",
          "Weitere " + plural(neighbours.size - shownNeighbours.length, [, "Seite", "Seiten"]) + " über die Seitenwahl",
          "net-rest",
        ),
      );
    rightColumn.append(rightList);

    // Left side ordered by the mean row of its targets, which keeps lines short.
    const lines = [];
    for (const p of shownPrints)
      for (const edge of edgesOf.print.get(p)) {
        const t = edge[1];
        const page = data.targets.page[t];
        if (open.includes(page)) lines.push({ from: "p" + p, to: "t" + t, edge });
        else if (rowOf.has("n" + page)) lines.push({ from: "p" + p, to: "n" + page, aggregate: true });
      }
    const unique = new Map(lines.map((line) => [line.from + ">" + line.to, line]));
    const centre = new Map();
    for (const line of unique.values()) {
      const at = centre.get(line.from) || [0, 0];
      centre.set(line.from, [at[0] + rowOf.get(line.to), at[1] + 1]);
    }
    const leftOrder = [...shownPrints].sort((a, b) => {
      const [sa, na] = centre.get("p" + a) || [0, 1];
      const [sb, nb] = centre.get("p" + b) || [0, 1];
      return sa / na - sb / nb || (data.print.id[a] < data.print.id[b] ? -1 : 1);
    });
    const leftList = node("ul");
    for (const p of leftOrder) {
      const li = node("li");
      const link = node("a", undefined, "net-node");
      const id = data.print.id[p];
      link.href = bestand("p", id);
      link.dataset.key = "p" + p;
      link.title = volumeOf(id);
      link.append(node("strong", id), node("span", data.print.title[p] || "ohne gelesenen Titel"));
      li.append(link);
      leftList.append(li);
    }
    leftColumn.append(leftList);
    const middle = node("div", undefined, "net-middle");
    middle.append(svg);
    drawing.append(legend, leftColumn, middle, rightColumn);

    const keyed = (key) => drawing.querySelector(`[data-key="${CSS.escape(key)}"]`);
    relink = () => {
      svg.replaceChildren();
      const frame = svg.getBoundingClientRect();
      for (const line of unique.values()) {
        const from = keyed(line.from)?.getBoundingClientRect();
        const to = keyed(line.to)?.getBoundingClientRect();
        if (!from || !to) continue;
        const y1 = from.top + from.height / 2 - frame.top;
        const y2 = to.top + Math.min(to.height / 2, 14) - frame.top;
        const w = frame.width;
        const path = document.createElementNS(svg.namespaceURI, "path");
        path.setAttribute("d", `M0 ${y1} C${w / 2} ${y1} ${w / 2} ${y2} ${w} ${y2}`);
        path.dataset.from = line.from;
        path.dataset.to = line.to;
        if (line.aggregate) path.classList.add("aggregate");
        svg.append(path);
      }
    };
    relink();

    function focusNode(key) {
      drawing.classList.toggle("focused", Boolean(key));
      for (const path of svg.children)
        path.classList.toggle("on", path.dataset.from === key || path.dataset.to === key);
      for (const el of drawing.querySelectorAll(".near")) el.classList.remove("near");
      if (!key) {
        $("net-focus").textContent = "";
        return;
      }
      for (const path of svg.querySelectorAll(".on"))
        keyed(path.dataset.from === key ? path.dataset.to : path.dataset.from)?.classList.add("near");
      $("net-focus").textContent = describe(key);
    }
    function describe(key) {
      const kind = key[0];
      const index = Number(key.slice(1));
      if (kind === "p") {
        const parts = edgesOf.print.get(index).map(([, t, evidence]) =>
          pageTitle(data.targets.page[t]) + ", " + targetLabel(t) + " (" + fieldText(evidence) + ")",
        );
        return data.print.id[index] + " ist vorgeschlagen für " + parts.join("; ") + ".";
      }
      if (kind === "t") {
        const parts = edgesOf.targets.get(index).map(([p, , evidence]) => data.print.id[p] + " (" + fieldText(evidence) + ")");
        return targetLabel(index) + " hat Vorschläge von " + parts.join("; ") + ".";
      }
      if (kind === "n") return pageTitle(index) + ": " + plural(neighbours.get(index).size, UNITS.druckobjekte) + " dieser Ansicht sind auch hierher vorgeschlagen.";
      return "";
    }
    highlight = focusNode;

    drawEdges([...unique.values()].filter((line) => line.edge));
  }

  function drawEdges(lines) {
    const table = $("net-edges");
    table.replaceChildren();
    const head = table.createTHead().insertRow();
    for (const label of ["Druckobjekt", "Wiki-Ziel", "Übereinstimmende Felder", "Regel"]) {
      const th = node("th", label);
      th.scope = "col";
      head.append(th);
    }
    const body = table.createTBody();
    for (const { edge } of lines.slice(0, view.edges)) {
      const [p, t, evidence] = edge;
      const row = body.insertRow();
      row.insertCell().textContent = data.print.id[p];
      row.insertCell().textContent = pageTitle(data.targets.page[t]) + ", " + targetLabel(t);
      // The p07 rule requires title and year before it compares a further field.
      const base = evidence.every(([, rule]) => data.rules[rule].includes("title-year"));
      row.insertCell().textContent = (base ? "Titel, Jahr und " : "") + fieldText(evidence);
      row.insertCell().textContent = ruleText(evidence);
    }
    $("net-edges-more").hidden = lines.length <= view.edges;
  }

  function render() {
    drawCaption();
    drawMatrix();
    drawList();
    drawComponent();
  }

  $("net-unit").onchange = () => go({ unit: $("net-unit").value }, "net-unit");
  $("net-shape").onchange = () =>
    go({ shape: pickIndex($("net-shape").value || null, SHAPES.length), listed: LIST_STEP }, "net-shape");
  $("net-expand").onchange = () => {
    const page = Number($("net-expand").value);
    if (page) go({ expanded: [...view.expanded, page] }, "net-expand");
  };
  $("net-more").onclick = () => {
    view.listed += 25;
    drawList();
  };
  $("net-edges-more").onclick = () => {
    view.edges += 50;
    drawComponent();
  };

  $("net-status").hidden = true;
  $("net-body").hidden = false;
  render();
  let lastWidth = $("net-drawing").clientWidth;
  new ResizeObserver(() => {
    const width = $("net-drawing").clientWidth;
    if (width === lastWidth) return;
    lastWidth = width;
    relink();
  }).observe($("net-drawing"));
}
