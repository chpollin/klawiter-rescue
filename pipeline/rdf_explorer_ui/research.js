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
let chosenPrint, requestedPrint, restoreList;
let mode = "fields",
  mergeData,
  mergeRequest,
  mergeLimit = 25;
function choices(select, items) {
  select.replaceChildren();
  for (const [key, label] of items) select.add(new Option(label, key));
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
  $("metrics").hidden = !field;
  if (!field) return;
  const pages = db.pages.filter((p) => !kind || p.kind === kind),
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
  for (const id of ["method", "source", "missing"]) $(id).disabled = !field;
  if (!field) {
    $("missing").checked = false;
    for (const id of ["method", "source"]) choices($(id), [["", "Alle"]]);
    return;
  }
  const pages = db.pages.filter(
    (p) =>
      (!kind || p.kind === kind) &&
      Boolean(p.values[field]) !== $("missing").checked,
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
function setMode(next, preferred) {
  mode = next;
  $("collection").value = next;
  $("fieldView").hidden = $("wikiAnalysis").hidden = next !== "fields";
  $("mergeView").hidden = $("printAnalysis").hidden = next !== "merge";
  $("detail").hidden = $("comparison").hidden = true;
  document.body.classList.remove("reading");
  if (mode === "fields") list(preferred);
  else loadMerge();
}
function keepView() {
  const u = new URL(location.href);
  u.hash = u.search = "";
  const settings =
    mode === "merge"
      ? {
          view: mode,
          group: $("multiplicity").value,
          q: $("mergeSearch").value,
          print: chosenPrint?.id || requestedPrint,
        }
      : {
          kind,
          field,
          q: $("search").value,
          method: $("method").value,
          source: $("source").value,
          empty: $("missing").checked ? "1" : "",
          page: active?.id,
          read: active ? readField : "",
        };
  for (const [k, v] of Object.entries(settings))
    if (v) u.searchParams.set(k, v);
  if (
    !document.body.classList.contains("reading") &&
    matchMedia("(max-width: 46rem)").matches
  )
    u.searchParams.set("list", "1");
  history.replaceState(null, "", u);
}
function inventory() {
  if (!mergeRequest) {
    mergeRequest = fetch("concordance.json")
      .then(async (response) => {
        if (!response.ok) throw Error(response.status);
        const data = await response.json();
        mergeData = data;
        return data;
      })
      .catch((error) => {
        mergeRequest = null;
        throw error;
      });
  }
  return mergeRequest;
}
function relatedPrint(page, box) {
  const indices = db.printGroupsByPage[page.id] || [];
  const pilot = Boolean(db.aliases.wiki[page.iri]);
  if (!indices.length) {
    if (!pilot)
      box.append(element("small", "Kein Zuordnungsvorschlag zum Druck"));
    return;
  }
  const host = pilot ? box.querySelector(".print-match") : element("details");
  if (!pilot) {
    host.className = "print-match";
    host.append(element("summary", "Druckbelege (" + indices.length + ")"));
    box.append(host);
  }
  const content = element("div");
  host.append(content);
  async function populate() {
    if (!host.open) return;
    host.removeEventListener("toggle", populate);
    content.textContent = "Vorschläge werden geladen …";
    try {
      const data = await inventory();
      if (!host.isConnected) return;
      content.replaceChildren();
      for (const index of indices) {
        const group = data.groups[index];
        for (const claim of group.claims.filter((c) => c.page === page.id)) {
          if (!pilot) {
            const link = element("a", group.id + " / " + claim.status);
            link.href =
              "?" +
              new URLSearchParams({
                view: "merge",
                group: "all",
                q: group.id,
                print: group.id,
              });
            content.append(link);
          }
          const note = proposalNotebook(group, claim);
          note.dataset.claim = claim.id;
          if (!pilot)
            note.querySelector("summary").textContent += " / " + claim.target;
          content.append(note);
        }
      }
    } catch {
      content.replaceChildren(action("Druckabgleich erneut laden", populate));
    }
  }
  host.addEventListener("toggle", populate);
}
async function loadMerge() {
  try {
    await inventory();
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
  const direct = requestedPrint && found.find((r) => r.id === requestedPrint);
  const exact = q && found.find((r) => fold(r.id) === q);
  const selected = requestedPrint
    ? direct
    : exact || (found.includes(chosenPrint) && chosenPrint) || found[0];
  const visible = found.slice(0, mergeLimit);
  if (selected && !visible.includes(selected)) visible.unshift(selected);
  $("mergeRows").replaceChildren(
    ...visible.map((r) => {
      const button = action(r.title || r.id, () => compare(r));
      button.dataset.print = r.id;
      button.setAttribute("aria-current", String(chosenPrint === r));
      button.append(
        element(
          "small",
          (r.title ? r.id + " / " : "") + r.targets + " Wiki-Ziele",
        ),
      );
      return button;
    }),
  );
  $("mergeMore").hidden = found.length <= mergeLimit;
  if (selected) compare(selected, Boolean(direct) && !restoreList);
  else {
    chosenPrint = null;
    if (requestedPrint)
      $("mergeCount").textContent +=
        " / Verlinkter Druckbeleg hier nicht gefunden";
    $("comparison").hidden = true;
    keepView();
  }
}
function proposalNotebook(group, claim) {
  const pane = element("details");
  pane.append(element("summary", "Beurteilung dokumentieren"));
  const previous = element("ul");
  function refresh() {
    previous.replaceChildren(
      ...notes()
        .filter((n) => !n.property && n.proposal === claim.id)
        .map((n) => element("li", n.text + " / " + n.time.slice(0, 10))),
    );
  }
  const label = element("label", "Begründung zum Vorschlag");
  const input = element("textarea");
  const status = element("p");
  status.setAttribute("role", "status");
  input.maxLength = 8000;
  bindDraft(input, [claim.id, mergeData.hash]);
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
        proposal: claim.id,
        printObject: group.id,
        target: claim.target,
        rule: claim.rule,
        observedStatus: claim.status,
        concordanceSha256: mergeData.hash,
      };
      try {
        saveNote(text, entry);
        clearDraft(input);
        refresh();
        status.textContent = "Lokal als Beobachtung gespeichert.";
      } catch {
        status.textContent = "Speichern fehlgeschlagen.";
      }
    }),
    action("Notizen als JSON", () => exportNotes(status)),
    status,
  );
  return pane;
}
function compare(r, focus = true) {
  requestedPrint = null;
  chosenPrint = r;
  if (focus) document.body.classList.add("reading");
  keepView();
  for (const button of $("mergeRows").querySelectorAll("button"))
    button.setAttribute("aria-current", String(button.dataset.print === r.id));
  const box = $("comparison");
  box.hidden = false;
  const h = element("h2", (r.title || "Druckobjekt") + " / " + r.id);
  h.tabIndex = -1;
  const back = action("Zurück zur Trefferliste", backToResults);
  back.dataset.back = "";
  box.replaceChildren(back, h);
  if (!r.claims.length)
    box.append(
      element(
        "p",
        "Kein Vorschlag für dieselbe Ausgabe in diesem Konkordanzstand.",
      ),
    );
  for (const c of r.claims) {
    const article = element("article");
    const title = element("h3");
    const link = element("a", titles.get(c.page) || "Wiki " + c.page);
    link.href = "?" + new URLSearchParams({ page: c.page, read: "Jahr" });
    title.append(link);
    const status = c.status === "proposed" ? "Zuordnung offen" : c.status;
    article.append(
      title,
      element("small", status + " / Wiki " + c.page),
      element("blockquote", c.line || "Keine Trefferzeile protokolliert."),
    );
    part(
      "Abgleichbegründung",
      [
        c.titleLine,
        c.rule,
        c.fields.join(", "),
        c.tokens.join(", "),
        c.id,
        c.target,
      ]
        .filter(Boolean)
        .join("\n"),
      article,
    );
    article.append(proposalNotebook(r, c));
    box.append(article);
  }
  if (focus) h.focus();
}
const titles = new Map();
const searchIndex = new Map();
function toggleOverview(open) {
  $("overview").hidden = !open;
  $("overviewToggle").setAttribute("aria-expanded", String(open));
}
function backToResults() {
  document.body.classList.remove("reading");
  keepView();
  const selected = $(mode === "merge" ? "mergeRows" : "results").querySelector(
    "[aria-current=true]",
  );
  (selected || $(mode === "merge" ? "mergeSearch" : "search")).focus();
}
function initResearch() {
  const params = new URLSearchParams(location.search);
  for (const p of db.pages) {
    titles.set(p.id, p.title);
    searchIndex.set(
      p.id,
      fold(
        [
          p.title,
          p.id,
          p.profiles.Sprache.labels.length
            ? fieldValue("Sprache", p.profiles.Sprache.labels)
            : "",
          ...Object.values(p.profiles).flatMap((v) => v.labels),
        ].join(" "),
      ),
    );
  }
  choices($("kindChoice"), [["", "Alle"], ...Object.entries(kinds)]);
  choices($("fieldChoice"), [
    ["", "Alle"],
    ...Object.keys(db.fields).map((f) => [f, f]),
  ]);
  kind = Object.hasOwn(kinds, params.get("kind")) ? params.get("kind") : "";
  field = Object.hasOwn(db.fields, params.get("field"))
    ? params.get("field")
    : "";
  $("kindChoice").value = kind;
  $("fieldChoice").value = field;
  $("missing").checked = !!field && params.get("empty") === "1";
  profileFilters();
  for (const id of ["method", "source"])
    if (Array.from($(id).options).some((o) => o.value === params.get(id)))
      $(id).value = params.get(id);
  const merge = params.get("view") === "merge";
  $(merge ? "mergeSearch" : "search").value = params.get("q") || "";
  if (["zero", "one", "many", "all"].includes(params.get("group")))
    $("multiplicity").value = params.get("group");
  const totals = db.editionCounts;
  $("editionCounts").textContent =
    nfmt(totals.works) +
    " Werke, " +
    nfmt(totals.editions) +
    " modellierte Ausgaben, davon " +
    totals.confirmedEditions +
    " bestätigt und " +
    totals.contestedEditions +
    " strittig (Werk-Ausgaben-Export).";
  $("workspace").hidden = false;
  $("overviewToggle").disabled = false;
  $("summary").hidden = true;
  requestedPrint = params.get("print");
  restoreList = params.get("list") === "1";
  limit = 30;
  const pilot = params.get("view") === "model" || location.hash === "#529";
  const pageKey = params.get("page");
  const requestedPage =
    pageKey === null
      ? undefined
      : db.pages.find(
          (p) =>
            String(p.id) === pageKey ||
            p.iri === pageKey ||
            db.aliases.wiki[p.iri] === pageKey,
        );
  const initialId =
    pageKey !== null
      ? (requestedPage?.id ?? null)
      : pilot || !params.size
        ? 529
        : undefined;
  setMode(merge ? "merge" : "fields", initialId);
  if (!merge && pageKey !== null && !active) {
    const url = new URL(location.href);
    url.searchParams.set("page", pageKey);
    history.replaceState(null, "", url);
  }
  if (!merge && active && (params.has("page") || pilot || params.has("read"))) {
    document.body.classList.toggle("reading", !restoreList);
    show(
      active,
      Object.hasOwn(db.fields, params.get("read"))
        ? params.get("read")
        : pilot
          ? "Übersetzer"
          : field || "Verlag",
      false,
    );
  }
}
$("overviewToggle").onclick = () => toggleOverview($("overview").hidden);
$("back").onclick = backToResults;
$("collection").onchange = () => setMode($("collection").value);
$("reset").onclick = () => {
  $("search").value = "";
  selectCell("", "");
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
  requestedPrint = null;
  chosenPrint = null;
  document.body.classList.remove("reading");
  mergeLimit = 25;
  $("comparison").hidden = true;
  mergeList();
}
$("multiplicity").onchange = resetMerge;
$("mergeSearch").oninput = resetMerge;
