"use strict";
const methods = {
  regex: "Regelbasiert",
  llm: "LLM-Ergänzung",
  "rule-gap": "Regellücke",
  missing: "Fehlend",
  unknown: "Undokumentiert",
  unmatched: "Wertstände abweichend",
};
const sources = {
  passage: "Textstelle",
  "category-markup": "Wiki-Kategorie",
  repeated: "Mehrere Textstellen",
  "not-verbatim": "Kein wörtlicher Treffer",
  "not-displayed": "Im Lesetext ausgeblendet",
  "page-title": "Seitentitel",
  none: "Ohne Feldnachweis",
};
let mode = "fields",
  mergeData,
  mergeRequest,
  mergeLimit = 25;
function option(select, value, label) {
  select.add(new Option(label, value));
}
function choices(select, items) {
  select.replaceChildren();
  for (const [key, label] of items) option(select, key, label);
}
function nfmt(n) {
  return n.toLocaleString("de");
}
function metric(n, label, total) {
  const item = element("div");
  item.append(element("strong", nfmt(n)), element("span", label));
  if (total !== undefined) item.append(element("small", "von " + nfmt(total)));
  return item;
}
function updateMetrics() {
  const pages = db.pages.filter((p) => p.kind === kind),
    defined = pages.filter((p) => p.values[field]);
  const proof = defined.filter((p) =>
    ["passage", "category-markup"].includes(p.profiles[field].source),
  );
  const known = defined.filter((p) =>
    ["regex", "llm"].includes(p.profiles[field].method),
  );
  $("metrics").replaceChildren(
    metric(defined.length, "Seiten mit RDF-Wert", pages.length),
    metric(known.length, "Verfahren zugeordnet", defined.length),
    metric(proof.length, "Textstelle oder Kategorie", defined.length),
    metric(
      defined.filter((p) => p.profiles[field].method === "llm").length,
      "LLM-Ergänzung",
      defined.length,
    ),
  );
}
function profileFilters() {
  const pages = db.pages.filter(
    (p) => p.kind === kind && Boolean(p.values[field]) !== $("missing").checked,
  );
  for (const [id, labels] of [
    ["method", methods],
    ["source", sources],
  ]) {
    const selected = $(id).value;
    const counts = new Map();
    for (const p of pages) {
      const key = p.profiles[field][id];
      counts.set(key, (counts.get(key) || 0) + 1);
    }
    choices($(id), [
      ["", "Alle"],
      ...Array.from(counts, ([key, n]) => [
        key,
        (labels[key] || key) + " (" + nfmt(n) + ")",
      ]),
    ]);
    if (counts.has(selected)) $(id).value = selected;
  }
}
function resultTable(rows) {
  const t = element("table");
  t.className = "readings";
  const head = t.createTHead().insertRow();
  for (const label of ["Wiki-Seite", "Feldwert", "Verfahren", "Quellenbezug"])
    head.append(element("th", label));
  const body = t.createTBody();
  for (const p of rows) {
    const row = body.insertRow(),
      v = p.profiles[field];
    row.insertCell().append(action(p.title + " / " + p.id, () => show(p)));
    row.insertCell().textContent = v.labels.join(", ") || "—";
    row.insertCell().textContent = methods[v.method] || v.method;
    row.insertCell().textContent = sources[v.source] || v.source;
  }
  return t;
}
function setMode(next) {
  mode = next;
  for (const tab of ["fields", "model", "merge"])
    $("tab-" + tab).setAttribute("aria-pressed", String(tab === mode));
  $("fieldView").hidden = mode !== "fields";
  $("mergeView").hidden = mode !== "merge";
  $("detail").hidden = true;
  $("summary").textContent =
    mode === "fields"
      ? "Wiki-RDF und Feldnachweise / " +
        nfmt(db.pages.length) +
        " Inhaltsseiten"
      : mode === "model"
        ? "Übersetzungsrolle / Wiki-Eintrag, Expression und Beleg"
        : "Konkordanz / vorgeschlagene Ausgabenidentität";
  if (mode === "model") {
    const p = db.pages.find((p) => db.aliases.wiki[p.iri]);
    if (p) {
      selectCell(p.kind, "Übersetzer", false);
      show(p);
    }
  }
  if (mode === "fields")
    selectCell(
      $("kindChoice").value || "edition-page",
      $("fieldChoice").value || "Sprache",
      false,
    );
  if (mode === "merge") loadMerge();
  keepView();
}
function keepView() {
  if (!db) return;
  const u = new URL(location.href);
  u.hash = "";
  u.search = "";
  const settings =
    mode === "fields"
      ? {
          kind,
          field,
          q: $("search").value,
          method: $("method").value,
          source: $("source").value,
          empty: $("missing").checked ? "1" : "",
        }
      : mode === "merge"
        ? { group: $("multiplicity").value, q: $("mergeSearch").value }
        : {};
  u.searchParams.set("view", mode);
  for (const [k, v] of Object.entries(settings))
    if (v) u.searchParams.set(k, v);
  history.replaceState(null, "", u);
}
async function loadMerge() {
  try {
    if (!mergeRequest)
      mergeRequest = fetch("concordance.json").then((r) => {
        if (!r.ok) throw Error(r.status);
        return r.json();
      });
    mergeData = await mergeRequest;
    if (mode !== "merge") return;
    const rows = mergeData.groups,
      found = rows.filter((r) => r.targets);
    $("mergeMetrics").replaceChildren(
      metric(rows.length, "Druckobjekte"),
      metric(found.length, "Mit Vorschlag", rows.length),
      metric(
        found.filter((r) => r.targets > 1).length,
        "Mehrere Wiki-Ziele",
        found.length,
      ),
    );
    mergeList();
  } catch (e) {
    mergeRequest = null;
    $("mergeCount").textContent =
      "Konkordanz konnte nicht geladen werden: " + e.message;
  }
}
function mergeList() {
  if (!mergeData) return;
  const q = fold($("mergeSearch").value.trim()),
    group = $("multiplicity").value;
  const found = mergeData.groups.filter(
    (r) =>
      (group === "all" ||
        (group === "many" && r.targets > 1) ||
        (group === "one" && r.targets === 1) ||
        (group === "zero" && !r.targets)) &&
      (!q ||
        fold(r.id + " " + r.title).includes(q) ||
        r.claims.some((c) =>
          fold(c.target + " " + (titles.get(c.page) || "")).includes(q),
        )),
  );
  $("mergeCount").textContent = nfmt(found.length) + " Druckobjekte";
  $("mergeRows").replaceChildren(
    ...found
      .slice(0, mergeLimit)
      .map((r) =>
        action(
          (r.title ? r.title + " / " : "") +
            r.id +
            "  /  " +
            r.targets +
            " Wiki-Ziele",
          () => compare(r),
        ),
      ),
  );
  $("mergeMore").hidden = found.length <= mergeLimit;
  keepView();
}
function proposalNotebook(group, claim) {
  const pane = element("details");
  pane.append(element("summary", "Beurteilung dokumentieren"));
  const previous = element("ul");
  function refresh() {
    previous.replaceChildren(
      ...notes()
        .filter((n) => n.proposal === claim.id)
        .map((n) => element("li", n.text + " / " + n.time.slice(0, 10))),
    );
  }
  const label = element("label", "Begründung zum Vorschlag");
  const input = element("textarea");
  const status = element("p");
  status.setAttribute("role", "status");
  input.maxLength = 8000;
  label.append(input);
  pane.addEventListener("toggle", () => {
    if (pane.open) {
      try {
        refresh();
      } catch {
        status.textContent = "Lokale Notizen nicht lesbar.";
      }
    }
  });
  pane.append(
    previous,
    label,
    action("Beobachtung speichern", () => {
      const text = input.value.trim();
      if (!text) {
        input.focus();
        return;
      }
      const entry = {
        id: crypto.randomUUID(),
        time: new Date().toISOString(),
        text,
        proposal: claim.id,
        printObject: group.id,
        target: claim.target,
        rule: claim.rule,
        observedStatus: claim.status,
        concordanceSha256: mergeData.hash,
      };
      try {
        localStorage.setItem(notesPrefix + entry.id, JSON.stringify(entry));
        refresh();
        input.value = "";
        status.textContent = "Lokal als Beobachtung gespeichert.";
      } catch {
        status.textContent = "Speichern fehlgeschlagen.";
      }
    }),
    action("Notizen als JSON", () => $("download").click()),
    status,
  );
  return pane;
}
function compare(r) {
  const box = $("comparison");
  box.hidden = false;
  const h = element("h2", (r.title || "Druckobjekt") + " / " + r.id);
  h.tabIndex = -1;
  box.replaceChildren(h);
  if (!r.claims.length)
    box.append(
      element(
        "p",
        "Kein Vorschlag für dieselbe Ausgabe in diesem Konkordanzstand.",
      ),
    );
  for (const c of r.claims) {
    const article = element("article");
    article.append(
      element(
        "h3",
        (titles.get(c.page) || "Wiki-Seite " + c.page) + " / " + c.target,
      ),
      element("p", c.status + " / " + c.rule),
      element("blockquote", c.line || "Keine Trefferzeile protokolliert."),
    );
    if (c.titleLine)
      article.append(element("p", "Titelzeile im Wiki: " + c.titleLine));
    part(
      "Vorschlag und Vergleichsmerkmale",
      [c.id, c.target, ...c.fields, ...c.tokens].join("\n"),
      article,
    );
    article.append(proposalNotebook(r, c));
    box.append(article);
  }
  h.focus();
}
const titles = new Map();
function initResearch() {
  const params = new URLSearchParams(location.search),
    direct = location.hash === "#529";
  db.pages.forEach((p) => titles.set(p.id, p.title));
  choices($("kindChoice"), Object.entries(kinds));
  choices(
    $("fieldChoice"),
    Object.keys(db.fields).map((f) => [f, f]),
  );
  $("kindChoice").value = Object.hasOwn(kinds, params.get("kind"))
    ? params.get("kind")
    : "edition-page";
  $("fieldChoice").value = Object.hasOwn(db.fields, params.get("field"))
    ? params.get("field")
    : "Sprache";
  const initial = direct ? "model" : params.get("view");
  if (["zero", "one", "many", "all"].includes(params.get("group")))
    $("multiplicity").value = params.get("group");
  $("mergeSearch").value = initial === "merge" ? params.get("q") || "" : "";
  setMode(["merge", "model"].includes(initial) ? initial : "fields");
  if (mode === "fields") {
    $("missing").checked = params.get("empty") === "1";
    profileFilters();
    for (const id of ["method", "source"])
      if (Array.from($(id).options).some((o) => o.value === params.get(id)))
        $(id).value = params.get(id);
    $("search").value = params.get("q") || "";
    list();
  }
}
for (const tab of ["fields", "model", "merge"])
  $("tab-" + tab).onclick = () => {
    if (db) setMode(tab);
  };
for (const id of ["kindChoice", "fieldChoice"])
  $(id).onchange = () =>
    selectCell($("kindChoice").value, $("fieldChoice").value, false);
for (const id of ["method", "source"]) $(id).onchange = refilter;
$("mergeMore").onclick = () => {
  mergeLimit += 25;
  mergeList();
};
function resetMerge() {
  mergeLimit = 25;
  $("comparison").hidden = true;
  mergeList();
}
$("multiplicity").onchange = resetMerge;
$("mergeSearch").oninput = resetMerge;
