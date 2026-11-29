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
function selectCell(k, f, close = true) {
  kind = k;
  field = f;
  active = null;
  limit = 30;
  $("kindChoice").value = kind;
  $("fieldChoice").value = field;
  if (close) {
    $("missing").checked = false;
    toggleOverview(false);
    document.body.classList.remove("reading");
  }
  profileFilters();
  list();
  if (close) {
    $("search").focus();
  }
}
function matrix() {
  const table = element("table"),
    head = table.createTHead().insertRow();
  for (const title of ["Seitenfunktion", ...Object.keys(db.fields)]) {
    const th = element("th", title);
    th.scope = "col";
    head.append(th);
  }
  const body = table.createTBody();
  for (const [k, label] of Object.entries(kinds)) {
    const pages = db.pages.filter((p) => p.kind === k),
      row = body.insertRow();
    const th = element(
      "th",
      label + " (" + pages.length.toLocaleString("de") + ")",
    );
    th.scope = "row";
    row.append(th);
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
function list(preferredId) {
  const needle = fold($("search").value.trim());
  const rows = db.pages.filter((page) => {
    if (kind && page.kind !== kind) return false;
    const v = page.profiles[field];
    if (
      v &&
      (Boolean(page.values[field]) === $("missing").checked ||
        ($("method").value && v.method !== $("method").value) ||
        ($("source").value && v.source !== $("source").value))
    )
      return false;
    return !needle || searchIndex.get(page.id).includes(needle);
  });
  const exact = rows.findIndex((page) => String(page.id) === needle);
  if (exact > 0) rows.unshift(rows.splice(exact, 1)[0]);
  const selected =
    preferredId !== undefined
      ? rows.find((p) => p.id === preferredId)
      : exact >= 0
        ? rows[0]
        : rows.find((p) => p === active) || rows[0];
  for (const button of $("matrix").querySelectorAll("button")) {
    button.setAttribute(
      "aria-pressed",
      String(button.dataset.kind === kind && button.dataset.field === field),
    );
  }
  const context = [
    kinds[kind],
    field,
    $("method").selectedOptions[0]?.value && methods[$("method").value],
    $("source").value && sources[$("source").value],
    $("missing").checked && "ohne Wert",
  ].filter(Boolean);
  $("count").textContent =
    rows.length.toLocaleString("de") +
    " Treffer" +
    (context.length ? " / " + context.join(", ") : "");
  if (preferredId !== undefined && !selected)
    $("count").textContent += " / Verlinkter Eintrag hier nicht gefunden";
  const visible = rows.slice(0, limit);
  if (selected && !visible.includes(selected)) visible.unshift(selected);
  $("results").replaceChildren(
    ...visible.map((page) => {
      const button = action(page.title, () => show(page, field || "Verlag"));
      button.dataset.page = page.id;
      if (page === selected) button.setAttribute("aria-current", "true");
      button.append(element("small", "Wiki " + page.id));
      return button;
    }),
  );
  $("more").hidden = rows.length <= limit;
  if (selected) {
    if (selected !== active || $("detail").hidden)
      show(
        selected,
        selected === active && readField ? readField : field || "Verlag",
        false,
      );
  } else {
    active = null;
    $("detail").hidden = true;
    document.body.classList.remove("reading");
  }
  updateMetrics();
  const scope = kind
    ? "?seite <" + db.kindProperty + '> "' + kind + '" .'
    : "?seite <" + db.kindProperty + "> ?funktion .";
  const condition = !field
    ? ""
    : $("missing").checked
      ? "FILTER NOT EXISTS { ?seite <" + db.fields[field] + "> ?wert }"
      : "?seite <" + db.fields[field] + "> ?wert .";
  $("query").textContent =
    "Seitenfunktion und Feldbelegung\nSELECT DISTINCT ?seite WHERE {\n  " +
    scope +
    "\n  " +
    condition +
    "\n}\nWiki-RDF SHA-256: " +
    db.flatHash +
    "\nFeldnachweise SHA-256: " +
    db.projectionHash;
  keepView();
}
function part(label, txt, parent) {
  const d = element("details");
  d.append(element("summary", label), element("pre", txt));
  parent.append(d);
  return d;
}
let readField;
const languageNames = new Intl.DisplayNames(["de"], { type: "language" });
function fieldValue(name, labels) {
  if (!labels.length) return "Kein Wert im Wiki-RDF";
  return labels
    .map((value) => {
      if (name !== "Sprache") return value;
      try {
        return languageNames.of(value) || value;
      } catch {
        return value;
      }
    })
    .join(", ");
}
function excerpt(text, start, end) {
  const quote = element("blockquote");
  const chars = Array.from(text);
  if (
    Number.isInteger(start) &&
    start >= 0 &&
    end > start &&
    end <= chars.length
  ) {
    quote.append(
      document.createTextNode(chars.slice(0, start).join("")),
      element("mark", chars.slice(start, end).join("")),
      document.createTextNode(chars.slice(end).join("")),
    );
  } else quote.textContent = text;
  return quote;
}
function spanWith(name, value) {
  const span = element("span", value);
  span.className = name;
  return span;
}
function printComparison(p) {
  const comparison = element("details");
  comparison.className = "print-match";
  const heading = element("summary");
  const wiki = db.witnesses.find((w) => w.iri === db.aliases.wiki[p.iri]);
  const print = db.witnesses.find((w) => w !== wiki);
  const place = print.label
    .split(" / ")[0]
    .replace("PDF-Seite ", "S. ")
    .replace("ab Zeile ", "Z. ");
  heading.append(
    spanWith("field-name", "Druckbeleg"),
    spanWith("field-value", place),
    spanWith(
      "match-status",
      db.status === "proposed" ? "Zuordnung offen" : db.status,
    ),
  );
  comparison.append(heading);
  const pair = element("div");
  pair.className = "witness-pair";
  for (const w of [wiki, print]) {
    const figure = element("figure");
    const start = Array.from(w.text.slice(0, w.text.indexOf(w.passage))).length;
    figure.append(
      element("figcaption", w === print ? place : "Wiki " + p.id),
      excerpt(w.text, start, start + Array.from(w.passage).length),
    );
    pair.append(figure);
  }
  comparison.append(
    pair,
    element(
      "p",
      "Titel und Jahr stimmen laut Regel " +
        db.rule +
        " überein. Weitere übereinstimmende Werte: " +
        db.comparedTokens.join(", ") +
        ".",
    ),
  );
  const details = part(
    "RDF und Fundstellen",
    [
      p.iri + " → " + db.aliases.wiki[p.iri],
      db.proposal,
      db.predicate,
      ...db.matched,
      ...db.witnesses.flatMap((w) => [w.label, w.triples]),
    ].join("\n"),
    comparison,
  );
  const turtle = element("a", "Turtle herunterladen");
  turtle.href = "case-529.ttl";
  turtle.download = "case-529.ttl";
  details.append(turtle);
  const legacyId = Object.keys(db.aliases.print).find(
    (key) => db.aliases.print[key] === print.iri,
  );
  if (legacyId) {
    const link = element("a", "Zuordnung prüfen");
    link.href =
      "?" +
      new URLSearchParams({
        view: "merge",
        group: "all",
        q: legacyId.split("/print/").pop(),
      });
    comparison.append(link);
  }
  return comparison;
}
function show(p, selectedField = field, focus = true) {
  const journal = $("journal"),
    box = $("record");
  const initial = Object.hasOwn(db.fields, selectedField)
    ? selectedField
    : "Verlag";
  active = p;
  readField = initial;
  $("detail").hidden = false;
  if (focus) document.body.classList.add("reading");
  $("title").textContent = p.title;
  $("pageId").textContent = "Wiki " + p.id;
  for (const item of $("results").querySelectorAll("[data-page]")) {
    if (item.dataset.page === String(p.id))
      item.setAttribute("aria-current", "true");
    else item.removeAttribute("aria-current");
  }
  box.replaceChildren();
  for (const name of Object.keys(db.fields)) {
    const row = element("details");
    row.className = "field-row";
    row.dataset.field = name;
    const head = element("summary"),
      profile = p.profiles[name];
    const value = spanWith("field-value", fieldValue(name, profile.labels));
    if (!profile.labels.length) value.classList.add("missing");
    head.append(spanWith("field-name", name), value);
    const body = element("div");
    body.className = "field-evidence";
    const meta = element(
      "small",
      [
        methods[profile.method] || profile.method,
        sources[profile.source] || profile.source,
      ].join(" / "),
    );
    meta.className = "field-meta";
    body.append(meta);
    if (profile.excerpt) {
      const range = /^(\d+)–(\d+)$/.exec(profile.locator);
      const start = range ? Math.min(45, Number(range[1])) : -1;
      const end = range ? start + Number(range[2]) - Number(range[1]) : -1;
      const wiki = db.witnesses.find((w) => w.iri === db.aliases.wiki[p.iri]);
      const offset = wiki && range ? wiki.text.indexOf(profile.excerpt) : -1;
      if (offset >= 0) {
        const prefix = Array.from(wiki.text.slice(0, offset)).length;
        body.append(excerpt(wiki.text, prefix + start, prefix + end));
      } else {
        const quote = excerpt(profile.excerpt, start, end);
        if (range && Number(range[1]) > start) {
          const leading = quote.firstChild;
          if (leading?.nodeType === Node.TEXT_NODE)
            leading.textContent =
              "… " + leading.textContent.replace(/^\S*\s+/, "");
        }
        body.append(quote);
      }
    } else if (db.aliases.wiki[p.iri] && !profile.labels.length) {
      const wiki = db.witnesses.find((w) => w.iri === db.aliases.wiki[p.iri]);
      body.append(
        element("small", "Wiki-Text"),
        element("blockquote", wiki.text),
      );
    }
    const triples = (p.values[name] || []).map(
      (v) => "<" + p.iri + "> <" + db.fields[name] + "> " + v + " .",
    );
    if (!triples.length)
      triples.push(
        "Kein Tripel mit diesem Prädikat im Wiki-RDF.",
        db.fields[name],
      );
    if (profile.locator)
      triples.push("Wiki-Fundstelle: Zeichen " + profile.locator);
    part("RDF ansehen", triples.join("\n"), body).className = "rdf-evidence";
    row.append(head, body);
    box.append(row);
    function activate() {
      for (const other of box.querySelectorAll(".field-row[open]")) {
        if (other !== row) other.open = false;
      }
      readField = name;
      journal.open = false;
      body.append(journal);
      bindDraft($("memo"), [
        p.iri,
        db.fields[name],
        db.flatHash,
        db.projectionHash,
      ]);
      $("saved").textContent = "";
      renderNotes();
      keepView();
    }
    if (name === initial) {
      row.open = true;
      activate();
    }
    row.addEventListener("toggle", () => {
      if (row.open && row.isConnected && !body.contains(journal)) activate();
    });
  }
  if (db.aliases.wiki[p.iri]) box.append(printComparison(p));
  relatedPrint(p, box);
  if (focus) $("title").focus({ preventScroll: true });
}
const notesPrefix = "klawiter-rdf-note/v1/";
// Drafts follow the field or proposal within this tab and this data revision.
const draftFallback = new Map();
function bindDraft(input, identity) {
  const key = "klawiter-rdf-draft/v1/" + JSON.stringify(identity);
  let value;
  try {
    value = sessionStorage.getItem(key);
  } catch {
    // Storage can be disabled for localhost. Keep edits during navigation.
  }
  input.value = draftFallback.get(key) ?? value ?? "";
  input.oninput = () => {
    if (input.value) draftFallback.set(key, input.value);
    else draftFallback.delete(key);
    try {
      if (input.value) sessionStorage.setItem(key, input.value);
      else sessionStorage.removeItem(key);
    } catch {
      // Keep an empty override if an earlier persisted draft cannot be cleared.
      draftFallback.set(key, input.value);
    }
  };
}
function clearDraft(input) {
  input.value = "";
  input.oninput();
}
function saveNote(text, context) {
  const entry = {
    id: crypto.randomUUID(),
    time: new Date().toISOString(),
    text,
    ...context,
  };
  localStorage.setItem(notesPrefix + entry.id, JSON.stringify(entry));
}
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
        .filter(
          (n) => n.page === active.iri && n.property === db.fields[readField],
        )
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
    page: active.iri,
    property: db.fields[readField],
    graph: "data/output/klawiter.jsonld",
    sha256: db.flatHash,
    fieldEvidenceSha256: db.projectionHash,
  };
  if (db.aliases.wiki[active.iri])
    Object.assign(record, {
      witness: db.aliases.wiki[active.iri],
      curationSha256: db.caseHash,
    });
  try {
    saveNote(text, record);
    clearDraft($("memo"));
    renderNotes();
    $("saved").textContent = "Mapping-Notiz lokal gespeichert.";
  } catch {
    $("saved").textContent =
      "Speichern fehlgeschlagen. Der Text bleibt im Eingabefeld.";
  }
});
function exportNotes(status) {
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
    status.textContent = "Notizexport fehlgeschlagen.";
  }
}
$("download").onclick = () => exportNotes($("saved"));
function refilter() {
  limit = 30;
  list();
}
$("search").oninput = refilter;
$("missing").onchange = () => {
  profileFilters();
  refilter();
};
$("more").onclick = () => {
  limit += 30;
  list();
};
window.addEventListener("DOMContentLoaded", () =>
  fetch("explorer.json")
    .then((r) => {
      if (!r.ok) throw Error(r.status);
      return r.json();
    })
    .then((data) => {
      db = data;
      matrix();
      initResearch();
    })
    .catch((e) => {
      $("summary").textContent =
        "RDF-Auswertung konnte nicht geladen werden: " + e.message;
    }),
);
