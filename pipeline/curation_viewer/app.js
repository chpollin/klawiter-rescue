const el = (id) => document.getElementById(id);
const fields = new Map([
  ["title", "Titel"], ["year", "Jahr"], ["location", "Ort"], ["publisher", "Verlag"],
  ["translator", "Übersetzerangabe"], ["language", "Sprache"], ["languageCode", "Sprachcode"],
  ["pageCount", "Umfang"], ["imprints[0].year", "Jahr"], ["imprints[0].place", "Ort"],
  ["imprints[0].publisher", "Verlag"], ["persons[0].name", "Übersetzerangabe"],
  ["inherited.language", "Sprache"], ["extent.parts[0].text", "Umfang"],
]);
const witnessIds = ["wiki", "one", "two"];
const witnessLabels = ["Wiki", "PDF 147", "PDF 564"];
const statusLabels = {
  "not-reviewed": "Offen", proposed: "Vorgeschlagen", confirmed: "Bestätigt",
  contested: "Offen gehalten", rejected: "Verworfen",
};
const teiTags = {
  title: "title", year: "date", location: "pubPlace", publisher: "publisher",
  translator: "persName", language: "textLang", languageCode: "textLang", pageCount: "measure",
};
const teiNamespace = "http://www.tei-c.org/ns/1.0";
let state;

const nodes = () => state.graph["@graph"];
const lookup = (id) => nodes().find((node) => node["@id"] === id);
const isField = (node) => Array.isArray(node["@type"]) && node["@type"].includes("rdf:Statement");
const sourceIndex = (id) => id.startsWith("case:wiki-") ? 0 : id.startsWith("case:print-1-") ? 1 : 2;
const sourceLabel = (node) => node["@type"] === "case:IdentityClaim"
  ? "Zuordnung"
  : witnessLabels[sourceIndex(node["@id"])];
const label = (node) => node["@type"] === "case:IdentityClaim"
  ? (node["@id"] === "case:claim-1" ? "PDF 147 ↔ Wiki" : "PDF 564 ↔ Wiki")
  : fields.get(node.field);
const allTargets = () => nodes().filter((node) => isField(node) || node["@type"] === "case:IdentityClaim");

function printRecords(tag) {
  const graph = nodes().find((node) => node["@id"].endsWith("print-native-" + tag))["@graph"];
  const object = graph.find((node) => node.type === "kp:PrintObject");
  return { entry: graph.find((node) => node.id === object.entry), graph };
}

function appendPassage(element, text, selector) {
  const characters = Array.from(text);
  const start = selector?.["oa:start"];
  const end = selector?.["oa:end"];
  const exact = selector?.["oa:exact"];
  if (!exact || characters.slice(start, end).join("") !== exact) {
    element.append(text);
    return;
  }
  const mark = document.createElement("mark");
  mark.textContent = exact;
  element.append(characters.slice(0, start).join(""), mark, characters.slice(end).join(""));
}

function showPassage(element, witness, evidence) {
  const selector = evidence?.["oa:hasSelector"];
  const source = evidence?.["oa:hasSource"]?.["@id"];
  const record = witness.graph?.find((node) =>
    source === "https://chpollin.github.io/klawiter-rescue/print/" + node.id);
  element.replaceChildren();
  appendPassage(element, witness.entry.text,
    record === witness.entry || !witness.graph ? selector : null);
  if (record && record !== witness.entry) {
    const note = document.createElement("small");
    note.append("Beleg aus Überschrift. ");
    appendPassage(note, record.text, selector);
    element.append(document.createElement("br"), note);
  } else if (evidence?.sourcePart) {
    const note = document.createElement("small");
    note.textContent = "Bezug im Wiki: " + evidence.sourcePart;
    element.append(document.createElement("br"), note);
  }
}

function showSelection() {
  const target = lookup(el("target").value);
  const identity = target["@type"] === "case:IdentityClaim";
  el("decision-title").textContent = identity
    ? "Zuordnung " + label(target)
    : sourceLabel(target) + ": " + label(target);
  const witnesses = [{ entry: lookup("case:wiki-revision-4392") }, printRecords(1), printRecords(2)];
  const textIds = ["wiki-text", "print-one", "print-two"];
  const predicate = target["rdf:predicate"]?.["@id"];
  witnessIds.forEach((id, index) => {
    const comparison = el("value-" + id);
    if (identity) {
      const linked = target["@id"] === "case:claim-1" ? 1 : 2;
      comparison.textContent = index === linked || index === 0 ? statusLabels[target.status] : "";
      showPassage(el(textIds[index]), witnesses[index]);
      return;
    }
    const candidates = allTargets().filter((n) =>
      isField(n) && n["rdf:predicate"]["@id"] === predicate && sourceIndex(n["@id"]) === index);
    const item = index === sourceIndex(target["@id"]) ? target : candidates[0];
    const evidence = item?.evidence;
    const passage = Array.isArray(evidence) ? evidence[0] : evidence;
    const status = document.createElement("span");
    status.className = "field-status";
    status.textContent = ", " + statusLabels[item?.status];
    comparison.replaceChildren(...(item ? [String(item["rdf:object"]), status] : ["Kein vergleichbarer Wert"]));
    showPassage(el(textIds[index]), witnesses[index], passage);
  });
  const options = identity
    ? [["confirm", "Gleiche Publikation"], ["reject", "Andere Publikation"], ["open", "Offen halten"]]
    : [["confirm", "Bestätigen"], ["correct", "Korrigieren"], ["open", "Offen halten"]];
  el("actions").replaceChildren(...options.map(([value, text], index) => {
    const label = document.createElement("label");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "action";
    radio.value = value;
    radio.checked = index === 0;
    label.append(radio, text);
    return label;
  }));
  el("value").value = identity ? "" : target["rdf:object"];
  el("reason").value = "";
  formState();
}

function formState() {
  const correct = el("decision").querySelector("input[name=action]:checked")?.value === "correct";
  el("replacement").hidden = !correct;
  el("value").required = correct;
  el("reason").required = correct;
}

async function showExports() {
  if (!state || !el("evidence").open) return;
  const revision = state.revision;
  const last = nodes().find((n) => n["@id"] === "case:review-" + revision);
  el("empty").hidden = Boolean(last);
  el("changes").hidden = !last;
  if (!last) return;
  const target = lookup(last.snapshot.target);
  el("json-view").textContent = JSON.stringify({ decision: last, statement: target }, null, 2);
  el("tei-view").textContent = "TEI wird geladen …";
  try {
    const xml = await fetch(el("tei-download").href);
    if (!xml.ok) throw new Error();
    const parsed = new DOMParser().parseFromString(await xml.text(), "application/xml");
    const change = parsed.getElementsByTagNameNS(teiNamespace, "change")[0];
    if (!change) throw new Error();
    const serialize = (node) => new XMLSerializer().serializeToString(node);
    const bibliography = parsed.getElementsByTagNameNS(teiNamespace, "biblStruct")[0];
    const field = last.snapshot.target.startsWith("case:wiki-")
      ? bibliography?.getElementsByTagNameNS(teiNamespace, teiTags[target.field])[0]
      : null;
    if (state.revision === revision) {
      el("tei-view").textContent = [change, field].filter(Boolean).map(serialize).join("\n\n");
    }
  } catch {
    if (state.revision === revision) {
      el("tei-view").textContent = "TEI konnte nicht geladen werden. Lade den Prüfstand neu.";
    }
  }
}

function render(next) {
  const previous = el("target").value;
  state = next;
  const groups = new Map();
  for (const target of allTargets()) {
    const source = sourceLabel(target);
    if (!groups.has(source)) {
      const group = document.createElement("optgroup");
      group.label = source;
      groups.set(source, group);
    }
    const choice = isField(target) ? source + ": " + label(target) : label(target);
    groups.get(source).append(new Option(choice, target["@id"]));
  }
  el("target").replaceChildren(...groups.values());
  el("target").value = lookup(previous) ? previous : "case:wiki-pageCount";
  el("work").hidden = false;
  el("loading").hidden = true;
  el("reload").hidden = true;
  el("json-download").href = "/export/entry-212.jsonld?revision=" + state.revision;
  el("tei-download").href = "/export/entry-212.xml?revision=" + state.revision;
  showSelection();
  showExports();
}

async function load() {
  el("loading").hidden = false;
  el("loading").textContent = "Quellen und Prüfstand werden geladen.";
  el("work").hidden = true;
  el("reload").hidden = true;
  try {
    const response = await fetch("/api/state");
    if (!response.ok) throw new Error();
    render(await response.json());
  } catch {
    el("loading").textContent = "Der lokale Prüfstand ist gerade nicht erreichbar.";
    el("reload").hidden = false;
  }
}

function message(text, failed = false) {
  el("message").textContent = text;
  el("message").classList.toggle("error", failed);
}

el("target").addEventListener("change", () => { message(""); showSelection(); });
el("actions").addEventListener("change", formState);
el("reload").addEventListener("click", load);
el("evidence").addEventListener("toggle", showExports);
for (const image of document.querySelectorAll(".image img")) {
  const fallback = () => {
    image.parentElement.hidden = true;
    image.parentElement.nextElementSibling.hidden = false;
  };
  image.addEventListener("error", fallback);
  if (image.complete && !image.naturalWidth) fallback();
}
el("decision").addEventListener("submit", async (event) => {
  event.preventDefault();
  const prior = lookup(el("target").value);
  const action = el("decision").querySelector("input[name=action]:checked").value;
  el("save").disabled = true;
  el("target").disabled = true;
  message("Speichert …");
  try {
    const response = await fetch("/api/decisions", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        base: state.base, revision: state.revision, target: prior["@id"], action,
        reviewer: el("reviewer").value, value: action === "correct" ? el("value").value : "",
        reason: el("reason").value,
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    render(result);
    message(label(prior) + " gespeichert. Prüfstand " + result.revision + ".");
  } catch (error) {
    message(error.message || "Speichern fehlgeschlagen.", true);
  } finally {
    el("save").disabled = false;
    el("target").disabled = false;
  }
});
load();
