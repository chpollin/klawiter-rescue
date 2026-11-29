"use strict";
const $ = (id) => document.getElementById(id);
const kinds = {
  "edition-page": "Ausgabenseite",
  "work-hub": "Werkübersicht",
  "author-page": "Autorenseite",
  other: "Sonstige Funktion",
  undetermined: "Unbestimmte Funktion",
};
let db, field, kind, active, limit;
function element(tag, value) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  return node;
}
function action(label, fn) {
  const button = element("button", label);
  button.type = "button";
  button.addEventListener("click", fn);
  return button;
}
function fold(text) {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase("de");
}
function selectCell(k, f, focus = true) {
  kind = k;
  field = f;
  active = null;
  limit = 30;
  $("detail").hidden = true;
  $("slice").hidden = false;
  $("search").value = "";
  $("missing").checked = false;
  $("selection").textContent = kinds[k] + " / " + f;
  for (const b of $("matrix").querySelectorAll("button"))
    b.setAttribute(
      "aria-pressed",
      String(b.dataset.kind === k && b.dataset.field === f),
    );
  list();
  if (focus) $("selection").focus();
}
function matrix() {
  const table = element("table"),
    head = table.createTHead().insertRow();
  for (const title of ["Seitenfunktion", ...Object.keys(db.fields)])
    head.append(element("th", title));
  const body = table.createTBody();
  for (const [k, label] of Object.entries(kinds)) {
    const pages = db.pages.filter((p) => p.kind === k),
      row = body.insertRow();
    row.append(
      element("th", label + " (" + pages.length.toLocaleString("de") + ")"),
    );
    for (const f of Object.keys(db.fields)) {
      const n = pages.filter((p) => p.values[f]).length;
      const ratio = pages.length ? n / pages.length : 0;
      const b = action(
        (100 * ratio).toLocaleString("de", { maximumFractionDigits: 1 }) + " %",
        () => selectCell(k, f),
      );
      b.dataset.kind = k;
      b.dataset.field = f;
      b.setAttribute("aria-pressed", "false");
      b.setAttribute(
        "aria-label",
        label + ", " + f + ": " + n + " von " + pages.length,
      );
      b.title = b.getAttribute("aria-label");
      b.style.backgroundColor = "hsl(342 24% " + (96 - ratio * 57) + "%)";
      b.style.color = ratio > 0.64 ? "white" : "#23171e";
      row.insertCell().append(b);
    }
  }
  $("matrix").replaceChildren(table);
}
function list() {
  const absent = $("missing").checked,
    needle = fold($("search").value.trim());
  const set = db.pages.filter(
    (p) => p.kind === kind && Boolean(p.values[field]) !== absent,
  );
  const visible = set.filter(
    (p) => fold(p.title).includes(needle) || String(p.id).includes(needle),
  );
  $("count").textContent =
    visible.length.toLocaleString("de") +
    " Treffer" +
    (needle ? " von " + set.length.toLocaleString("de") : "");
  $("results").replaceChildren(
    ...visible
      .slice(0, limit)
      .map((p) => action(p.title + "  /  " + p.id, () => show(p))),
  );
  $("more").hidden = visible.length <= limit;
  const pred = "<" + db.fields[field] + ">";
  const condition = absent
    ? "FILTER NOT EXISTS { ?seite " + pred + " ?wert }"
    : "?seite " + pred + " ?wert .";
  $("query").textContent =
    "SELECT DISTINCT ?seite WHERE {\n  ?seite <" +
    db.kindProperty +
    '> "' +
    kind +
    '" .\n  ' +
    condition +
    "\n}\n\nWiki: data/output/klawiter.jsonld\nSHA-256: " +
    db.flatHash;
}
function part(label, txt, parent) {
  const d = element("details");
  d.append(element("summary", label), element("pre", txt));
  parent.append(d);
  return d;
}
function show(p) {
  active = p;
  $("detail").hidden = false;
  $("title").textContent = p.title + " / " + p.id;
  const box = $("record");
  box.replaceChildren(element("h3", "Wiki-RDF / " + field));
  const vals = p.values[field] || [];
  box.append(
    element(
      "pre",
      vals.length
        ? vals
            .map(
              (v) => "<" + p.iri + "> <" + db.fields[field] + "> " + v + " .",
            )
            .join("\n")
        : "Kein Tripel mit diesem Prädikat im Wiki-Export.",
    ),
  );
  if (db.aliases.wiki[p.iri]) {
    box.append(element("h3", "Zuordnung der Ressourcen"));
    box.append(element("pre", p.iri + "\n→ " + db.aliases.wiki[p.iri]));
    for (const w of db.witnesses) {
      box.append(
        element(
          "h3",
          "Übersetzungsnachweis / " +
            (w.iri === db.aliases.wiki[p.iri] ? "Wiki" : "Druck"),
        ),
      );
      box.append(element("p", w.label));
      const quote = element("blockquote");
      const index = w.text.indexOf(w.passage);
      quote.append(
        document.createTextNode(w.text.slice(0, index)),
        element("mark", w.passage),
        document.createTextNode(w.text.slice(index + w.passage.length)),
      );
      box.append(quote);
      part("RDF-Pfad und Quellennachweis", w.triples, box);
    }
    box.append(element("h3", "Ausgabenabgleich / " + db.status));
    box.append(
      element(
        "p",
        "Die Regel " +
          db.rule +
          " schlägt vor, dass beide Quellen dieselbe Ausgabe beschreiben.",
      ),
    );
    part(
      "Vorschlags-IRI, Beziehung und verglichene Properties",
      [db.proposal, db.predicate, ...db.matched].join("\n"),
      box,
    );
    box.append(
      element(
        "p",
        "Verglichene Merkmale laut Konkordanz: " + db.comparedTokens.join(", "),
      ),
    );
    const link = element("a", "Kurationsgraph als Turtle");
    link.href = "case-529.ttl";
    link.download = "case-529.ttl";
    box.append(link);
  } else {
    box.append(
      element(
        "p",
        "Für diese Seite ist kein lokaler Wiki-Druck-Beleggraph eingebunden.",
      ),
    );
  }
  $("memo").value = "";
  $("saved").textContent = "";
  renderNotes();
  $("title").focus();
}
const notesPrefix = "klawiter-rdf-note/v1/";
function notes() {
  return Object.keys(localStorage)
    .filter((k) => k.startsWith(notesPrefix))
    .map((k) => JSON.parse(localStorage.getItem(k)))
    .sort((a, b) => a.time.localeCompare(b.time));
}
function renderNotes() {
  try {
    $("notes").replaceChildren(
      ...notes()
        .filter((n) => n.page === active.iri && n.property === db.fields[field])
        .map((n) => element("li", n.text + " / " + n.time.slice(0, 10))),
    );
  } catch {
    $("saved").textContent = "Lokaler Notizspeicher nicht lesbar.";
  }
}
$("note").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = $("memo").value.trim();
  if (!active || !text) return;
  const record = {
    id: crypto.randomUUID(),
    time: new Date().toISOString(),
    text,
    page: active.iri,
    property: db.fields[field],
    graph: "data/output/klawiter.jsonld",
    sha256: db.flatHash,
  };
  if (db.aliases.wiki[active.iri])
    Object.assign(record, {
      witness: db.aliases.wiki[active.iri],
      proposal: db.proposal,
      curationSha256: db.caseHash,
    });
  try {
    localStorage.setItem(notesPrefix + record.id, JSON.stringify(record));
    $("memo").value = "";
    renderNotes();
    $("saved").textContent = "Mapping-Notiz lokal gespeichert.";
  } catch {
    $("saved").textContent =
      "Speichern fehlgeschlagen. Der Text bleibt im Eingabefeld.";
  }
});
$("download").onclick = () => {
  try {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(notes(), null, 2)], {
        type: "application/json",
      }),
    );
    const a = element("a");
    a.href = url;
    a.download = "klawiter-mapping-notizen.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  } catch {
    $("saved").textContent = "Notizexport fehlgeschlagen.";
  }
};
function refilter() {
  limit = 30;
  active = null;
  $("detail").hidden = true;
  list();
}
$("search").oninput = refilter;
$("missing").onchange = refilter;
$("more").onclick = () => {
  limit += 30;
  list();
};
fetch("explorer.json")
  .then((r) => {
    if (!r.ok) throw Error(r.status);
    return r.json();
  })
  .then((data) => {
    db = data;
    matrix();
    $("summary").textContent =
      db.pages.length.toLocaleString("de") +
      " Inhaltsseiten / Anteil mit Feldwert";
    if (location.hash === "#529") {
      const p = db.pages.find((row) => db.aliases.wiki[row.iri]);
      if (p) {
        selectCell(p.kind, "Übersetzer", false);
        $("search").value = String(p.id);
        list();
        show(p);
      }
    }
  })
  .catch((e) => {
    $("summary").textContent =
      "RDF-Auswertung konnte nicht geladen werden: " + e.message;
  });
