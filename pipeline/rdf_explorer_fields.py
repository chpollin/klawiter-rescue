"""Prebuild the field route of the local explorer (felder.html).

The unit is the pair of one Wiki content page of the explorer and one of its
six fields. Every pair receives exactly one route through four stages, each
read from an existing artifact:

- origin: the producer of the value (rule, LLM) or the kind of gap (gap by
  rule, empty in the source), from the method of the explorer's field profile
  and the projection's `_provenance`;
- evidence: the kind of field evidence the profile joined to the value;
- review: the projection's `review.fieldStates` for the field;
- TEI: whether `data/output/tei/klawiter-all.xml` holds a value for the field
  in a biblStruct the page describes, and whether it is literally the flat
  value.

A literally equal TEI value can come two ways: the biblStruct built from the
flat record carries the value with the record's producer in @resp (an LLM
value keeps `#app-llm`), or a publication of the layer gives the same value
by its own rule. `teiLlm` lists per field the pages whose equal value the TEI
marks `#app-llm`, so the explorer keeps an LLM value visible as one there.

Presence in the flat RDF is no stage of its own: the explorer reads a value
from the flat graph, so a pair has an RDF value exactly when its origin is a
producer. The print records are left out because they give no comparable
route (no LLM producer, no gap kind, no review state per field).

Data flow: rdf_explorer.build passes the model, the projection rows and the
snapshot folder; build() writes fields.json and copies the vendored d3 and
d3-sankey files the page draws with.
"""

import json
import shutil
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import curation_case_529 as case
from rdf_explorer_cells import KINDS
from rdf_explorer_evidence import FIELD_KEYS

TEI = case.ROOT / "data/output/tei/klawiter-all.xml"
VENDOR = ("d3.v7.min.js", "d3-sankey.min.js")
NS = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"

# Category keys per stage, in drawing order. The labels live in fields.js.
ORIGINS = ["regex", "llm", "rule-gap", "missing", "other"]
EVIDENCE = [
    "passage",
    "category-markup",
    "page-title",
    "repeated",
    "not-verbatim",
    "not-displayed",
    "none",
    "no-value",
]
REVIEWS = ["not-reviewed", "proposed", "contested", "confirmed"]
TEI_STATES = ["same", "different", "added", "absent", "no-publication"]
LLM_RESP = "#app-llm"
# Field states of the projection that count as a decision of a person or rule.
CONFIRMED = {"confirmed", "approved"}


def _tei_nodes(element: ET.Element, field: str) -> list[tuple[str, str | None]]:
    """The values one TEI biblStruct gives for a field, in the form the flat
    value has, each with the @resp of the element that carries it."""
    if field == "Jahr":
        pairs = [(d.get("when"), d) for d in element.iter(NS + "date")]
    elif field == "Sprache":
        pairs = [(t.get("mainLang"), t) for t in element.iter(NS + "textLang")]
    elif field == "Seitenzahl":
        pairs = [
            (m.get("quantity") or (m.text or "").strip(), m)
            for m in element.iter(NS + "measure")
        ]
    else:
        if field == "Übersetzer":
            nodes = [n for n in element.iter() if n.get("role") == "translator"]
        else:
            tag = {"Verlag": "publisher", "Ort": "pubPlace"}[field]
            nodes = list(element.iter(NS + tag))
        pairs = [((n.text or "").strip(), n) for n in nodes]
    return [(value, node.get("resp")) for value, node in pairs if value]


def _tei_values(element: ET.Element, field: str) -> list[str]:
    """The values one TEI biblStruct gives for a field, in the form the flat value has."""
    return [value for value, _ in _tei_nodes(element, field)]


def read_tei(path: Path = TEI) -> dict[int, dict]:
    """Per Wiki page: its biblStructs' @corresp and the TEI values per field.

    A page's publications are those its source entry `describes`; an author
    page's person is no biblStruct and gives no field value.
    """
    if not path.is_file():
        raise FileNotFoundError(f"{path} is missing; run pipeline/export_tei.py")
    root = ET.parse(path).getroot()
    structs = {
        el.get(XML_ID): el for el in root.iter(NS + "biblStruct") if el.get(XML_ID)
    }
    sources = {
        int(el.get(XML_ID).removeprefix("src-wiki-"))
        for el in root.iter(NS + "bibl")
        if el.get("type") == "wikiPage"
    }
    pages = {
        page: {"corresp": set(), "values": defaultdict(set), "llm": defaultdict(set)}
        for page in sources
    }
    for relation in root.iter(NS + "relation"):
        if relation.get("name") != "describes":
            continue
        page = int(relation.get("active").removeprefix("#src-wiki-"))
        struct = structs.get(relation.get("passive").removeprefix("#"))
        if struct is None:
            continue
        pages[page]["corresp"].add(struct.get("corresp"))
        for field in FIELD_KEYS:
            for value, resp in _tei_nodes(struct, field):
                pages[page]["values"][field].add(value)
                if resp == LLM_RESP:
                    pages[page]["llm"][field].add(value)
    return pages


def _review(row: dict, key: str) -> int:
    states = (row.get("review") or {}).get("fieldStates") or {}
    state = states.get(key) or (
        states.get("language") if key == "languageCode" else None
    )
    if state is None:
        return REVIEWS.index("not-reviewed")
    if state in CONFIRMED:
        return REVIEWS.index("confirmed")
    if state not in REVIEWS:
        raise ValueError(f"Unknown field state {state!r} on page {row['sourcePageId']}")
    return REVIEWS.index(state)


def route(model: dict, projection: dict, tei: dict[int, dict]) -> dict:
    """One code per page and field: origin, evidence, review and TEI digits."""
    pages = sorted(model["pages"], key=lambda p: (KINDS.index(p["kind"]), p["id"]))
    codes = {field: [] for field in FIELD_KEYS}
    tei_llm = {field: [] for field in FIELD_KEYS}
    checks = {"teiCompared": 0, "teiDiffering": 0, "teiMissingPages": 0}
    for page in pages:
        row = projection[page["id"]]
        entry = tei.get(page["id"])
        if entry is None:
            checks["teiMissingPages"] += 1
            entry = {"corresp": set(), "values": {}, "llm": {}}
        # A biblStruct carrying the page's own @id is built from the flat record,
        # so its values must equal the projection's; a difference marks a stale export.
        from_record = row.get("@id") in entry["corresp"]
        for field, key in FIELD_KEYS.items():
            profile = page["profiles"][field]
            exported = entry["values"].get(field, set())
            if field in page["values"]:
                method = profile["method"]
                origin = ORIGINS.index(
                    method if method in ("regex", "llm") else "other"
                )
                evidence = EVIDENCE.index(
                    profile["source"] if profile["source"] in EVIDENCE else "none"
                )
                flat = str(row.get(key))
                if not entry["corresp"]:
                    state = "no-publication"
                elif flat in exported:
                    state = "same"
                    if flat in entry["llm"].get(field, set()):
                        tei_llm[field].append(len(codes[field]))
                else:
                    state = "different" if exported else "absent"
                if from_record:
                    checks["teiCompared"] += 1
                    checks["teiDiffering"] += state != "same"
            else:
                gap = (row.get("_provenance") or {}).get(key)
                origin = ORIGINS.index("rule-gap" if gap == "rule-gap" else "missing")
                evidence = EVIDENCE.index("no-value")
                if not entry["corresp"]:
                    state = "no-publication"
                else:
                    state = "added" if exported else "absent"
            codes[field].append(
                origin * 1000
                + evidence * 100
                + _review(row, key) * 10
                + TEI_STATES.index(state)
            )
    return dict(
        fields=list(FIELD_KEYS),
        kinds=KINDS,
        stages=dict(origin=ORIGINS, evidence=EVIDENCE, review=REVIEWS, tei=TEI_STATES),
        pages=dict(
            id=[p["id"] for p in pages],
            title=[p["title"] for p in pages],
            kind=[KINDS.index(p["kind"]) for p in pages],
        ),
        codes=codes,
        teiLlm=tei_llm,
        checks=checks,
    )


def decode(code: int) -> tuple[int, int, int, int]:
    return code // 1000, code // 100 % 10, code // 10 % 10, code % 10


def build(model: dict, concordance: dict, projection: dict, output: Path) -> dict:
    """Write fields.json and the vendored drawing libraries into the snapshot folder."""
    data = route(model, projection, read_tei())
    (output / "fields.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    vendor = output / "vendor"
    vendor.mkdir(exist_ok=True)
    for name in VENDOR:
        shutil.copyfile(case.ROOT / "docs/vendor" / name, vendor / name)
    return data
