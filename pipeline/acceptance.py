"""Check the TEI export against the canonical data and write the acceptance report.

Regime: script pipeline. The report feeds the local acceptance view
(`docs/acceptance/`), which shows per milestone of the program
(`knowledge/plan.md`, Program from 2026-10-30) which checks pass, which fields
reach the TEI and how sample records look in source, values and TEI.

Data flow: `export_tei.build()` over every content page, serialised to
`data/output/tei/klawiter-all.xml` (regenerable, not versioned), parsed again
with lxml and checked against `docs/data/klawiter.json` and the publication
layer. The checks recompute what they expect from the canonical data and read
the export only as XML, so that a fault in the exporter is not checked by the
same fault. `check_export()` runs the checks on given bytes without
rebuilding; `run()` gives it the real export with tei_all and a second build,
then lets `pipeline/tei_mutations.py` break copies of the export and checks
each against the profile schema and the invariants. Writes
`docs/local/acceptance.json` (gitignored, local only).

tei_all is the TEI P5 4.12.0 RELAX NG schema, fetched once into
`data/cache/` and pinned by its sha256.

Usage: python -m uv run python pipeline/acceptance.py [--full-mutations]
Exit code 0 when every check that ran passed, 1 otherwise.
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import urllib.request
from collections import Counter
from collections.abc import Callable

import export_tei
import tei_mutations
from lxml import etree

ROOT = export_tei.ROOT
OUT_XML = export_tei.OUT_PUBLIC / "klawiter-all.xml"
REPORT = ROOT / "docs" / "local" / "acceptance.json"
TEI_ALL = ROOT / "data" / "cache" / "tei_all-4.12.0.rng"
TEI_ALL_URL = (
    "https://www.tei-c.org/Vault/P5/4.12.0/xml/tei/custom/schema/relaxng/tei_all.rng"
)
TEI_ALL_SHA = "b0f115095ead2ccc6933aa3365c6f4a82cba3b2ec7eee7f76bb616d7a63b7e48"
PROFILE = ROOT / "docs" / "schema" / "klawiter-tei.rng"
T = "{http://www.tei-c.org/ns/1.0}"
XML_ID = export_tei.XML_ID
MAX_EXAMPLES = 20
SAMPLES = {
    212: "A single publication whose place and publisher came from the language model and whose place a review agent proposed",
    54: "The merged bibliography's first sample; classified as a work hub, its entry describes 31 editions, which the export gives since decision E8",
    3: "An edition page with several publications, each its own biblStruct",
    1605: "An author page, a person with the foreword it cites as contribution",
}
# Representative multi-page sample covering every D1, D2 and authority feature
# so the mutation suite applies and catches all 61 faults in seconds.
MUTATION_PAGES = (
    212,
    3,
    6,
    9,
    11,
    29,
    137,
    336,
    1010,
    1695,
    4939,
    54,
    1605,
    1818,
    4145,
)
# D3 reads the SZD work tree of the branch gams-www-split beside this repository.
SZD_SPLIT = ROOT.parent / "SZD-split"
SZD_HOLDING = "data/Klawiter/"
SZD_KLA = SZD_SPLIT / SZD_HOLDING / "SZDKLA.xml"
SNAPSHOTS = SZD_SPLIT / "local-test-build" / "build-snap"
HARNESS_PAGE = "szd-klawiter"
RANGE = re.compile(r"#string-range\(//\*\[@xml:id='([^']+)'\],(\d+),(\d+)\)")

# The milestones of knowledge/plan.md, Program from 2026-10-30; the plan holds their prose.
PROGRAM = [
    {
        "id": "D1",
        "title": "Faithful export",
        "repos": ["klawiter-rescue"],
        "goal": "Every value that reaches the TEI is the canonical value, with its producer, state and passage; the source text survives unaltered.",
        "verifiedBy": "The checks below over every content page, tei_all, and a mutation suite whose wrong documents must all fail.",
        "acceptedBy": "No acceptance by the operator; the profile questions go to D2.",
    },
    {
        "id": "D2",
        "title": "Complete model",
        "repos": ["klawiter-rescue"],
        "goal": "Record types, contents, translations, reprints and cross references have their TEI shape; nothing is pending.",
        "verifiedBy": "The coverage ledger has no pending field; the D1 checks extended to the new shapes.",
        "acceptedBy": "The operator accepts three sample objects in this view.",
    },
    {
        "id": "D3",
        "title": "SZD page local",
        "repos": ["SZD", "gams-www"],
        "goal": "szd-klawiter.xsl renders the object in the design of Stefan Zweig Digital, with an RDF branch and a menu entry.",
        "verifiedBy": "SZD check_data.py, the local harness (smoke, golden, RDF), screenshots in both languages, an independent review.",
        "acceptedBy": "No acceptance locally; visual acceptance on GAMS Staging.",
    },
    {
        "id": "D4",
        "title": "Staging",
        "repos": ["SZD", "gams-www"],
        "goal": "The object is ingested into GAMS Staging and renders there.",
        "verifiedBy": "Datastreams read back, before-and-after examples.",
        "acceptedBy": "The operator accepts the rendered pages on Staging (VPN).",
    },
    {
        "id": "C1",
        "title": "Curation surface",
        "repos": ["klawiter-rescue"],
        "goal": "A prototype of the review surface in which a person checks values against their passages.",
        "verifiedBy": "Tests, screenshots, an independent review.",
        "acceptedBy": "The operator tries it on real records.",
    },
    {
        "id": "P",
        "title": "Production",
        "repos": ["SZD", "gams-www", "klawiter-rescue"],
        "goal": "The reviewed bibliography in production on Stefan Zweig Digital.",
        "verifiedBy": "D1 to D4 rerun on reviewed data.",
        "acceptedBy": "The operator's order, after the human review round and the identifier scheme.",
    },
]
# The operator's open decisions, content first. Answers given in the chat are
# recorded in DECISIONS by the session and change the state shown in the view.
DECISIONS = ROOT / "pipeline" / "data" / "acceptance-decisions.json"
ACCEPTANCE = [
    {
        "id": "E6",
        "milestone": "D2",
        "question": "Do the sample pages show the publications as Klawiter's entries describe them?",
        "why": "This is the content check no test can make: whether each marked passage is the value beside it.",
        "recommendation": "Look at pages 212 and 3 before answering.",
        "evidence": [
            {
                "page": 212,
                "look": "Each value and its marked passage, and the two values the language model supplied.",
            },
            {
                "page": 3,
                "look": "Whether the page splits into the publications Klawiter lists.",
            },
        ],
    },
    {
        "id": "E8",
        "milestone": "D2",
        "question": "Should pages classified otherwise, whose entry still describes publications, get them in the export?",
        "why": "__N__ pages are not classified as edition pages, yet the publication layer reads publications from them.",
        "recommendation": "Yes: the publication layer reads the entry itself, the page class only sorts pages.",
        "evidence": [
            {
                "page": 54,
                "look": "Classified as a work hub; the publication layer reads 31 editions from its entry, from 1939 to 2020, and none of them reaches the export.",
            }
        ],
    },
    {
        "id": "E3",
        "milestone": "D2",
        "question": "Should an author page become a person with linked contributions, not a publication?",
        "why": "Author pages list what a person wrote about Zweig, such as forewords in others' volumes.",
        "recommendation": "Yes: each listed item is a contribution to a publication, and the page is about its author.",
        "evidence": [
            {
                "page": 1605,
                "look": "An editorial foreword in a 1998 volume, listed under its author.",
            }
        ],
    },
    {
        "id": "E2",
        "milestone": "D3",
        "question": "Should Klawiter get its own menu entry 'Bibliographie' in Stefan Zweig Digital?",
        "why": "The menu links to the external site klawiter.stefanzweig.digital today.",
        "recommendation": "Yes: the bibliography becomes one of the holdings of Stefan Zweig Digital.",
        "evidence": [],
    },
    {
        "id": "E4",
        "milestone": "D3",
        "question": "Should the bibliography enter the search of Stefan Zweig Digital?",
        "why": "The search reads RDF, which needs a branch for the object in the RDF stylesheet.",
        "recommendation": "Yes, built in D3 with the page.",
        "evidence": [],
    },
    {
        "id": "E1",
        "milestone": "D3",
        "question": "Should the local page build on the branch gams-www-split?",
        "why": "The local harness of Stefan Zweig Digital lives there; the local master has diverged from origin.",
        "recommendation": "Yes.",
        "evidence": [],
    },
    {
        "id": "E5",
        "milestone": "D4",
        "question": "Is tei_all the gate until Staging shows how strictly GAMS validates?",
        "why": "Two productive files of Stefan Zweig Digital are invalid against tei_all, so GAMS may validate less strictly.",
        "recommendation": "Yes.",
        "evidence": [],
    },
    {
        "id": "E7",
        "milestone": "P",
        "question": "Does the identifier SZDKLA.<page>.<n> stay provisional until a publication is identified independently of its page?",
        "why": "Identifiers of Stefan Zweig Digital are never reused, so the scheme is fixed before production.",
        "recommendation": "Yes.",
        "evidence": [],
    },
]
# Checks beyond D2; run() measures those it has a function for and marks the rest open.
OPEN_CHECKS = [
    (
        "szd-check-data",
        "D3",
        "SZD data gate passes",
        "check_data.py of the SZD repository accepts data/Klawiter/SZDKLA.xml, and that file is the current export.",
    ),
    (
        "harness-render",
        "D3",
        "The local harness renders the object",
        "szd-klawiter.xsl renders the object with SaxonJS without error, in German and English.",
    ),
    (
        "staging-ingest",
        "D4",
        "Ingest into GAMS Staging",
        "The datastreams on Staging match the local object.",
    ),
    (
        "curation-prototype",
        "C1",
        "The curation prototype records decisions",
        "A trial decision in the prototype reaches the trial log, not the real log.",
    ),
]


class Check:
    def __init__(self, cid: str, milestone: str, title: str, proves: str) -> None:
        self.d = {
            "id": cid,
            "milestone": milestone,
            "title": title,
            "proves": proves,
            "status": "pass",
            "measured": {"checked": 0, "failed": 0},
            "examples": [],
        }

    def ok(self, n: int = 1) -> None:
        self.d["measured"]["checked"] += n

    def fail(self, page: int | None, detail: str) -> None:
        self.d["measured"]["checked"] += 1
        self.d["measured"]["failed"] += 1
        self.d["status"] = "fail"
        if len(self.d["examples"]) < MAX_EXAMPLES:
            self.d["examples"].append({"page": page, "detail": detail})


# The lists of the export that grow with the data, and the items validated at once.
LONG_LISTS = (
    f"{T}standOff/{T}listBibl",
    f"{T}standOff/{T}listPerson",
    f"{T}standOff/{T}listRelation",
    f"{T}text/{T}body/{T}listBibl",
)
PART_ITEMS = 400


def _tei_all() -> etree.RelaxNG:
    if not TEI_ALL.is_file():
        TEI_ALL.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(TEI_ALL_URL, timeout=60) as resp:  # noqa: S310 - fixed https URL
            TEI_ALL.write_bytes(resp.read())
    digest = hashlib.sha256(TEI_ALL.read_bytes()).hexdigest()
    if digest != TEI_ALL_SHA:
        sys.exit(f"{TEI_ALL} has sha256 {digest}, expected {TEI_ALL_SHA}")
    return etree.RelaxNG(etree.parse(str(TEI_ALL)))


def _schema_parts(doc):
    """The document in parts that hold every element once, each complete in itself.

    The validator slows down out of proportion to the length of a list, and the full
    TEI schema took over ten minutes on the whole export. The four long lists hold
    independent items of one kind, so each part takes the next items of every list
    inside the unchanged frame of the document. A list without further items keeps
    its last one, because the schema allows no empty list."""
    frame = copy.deepcopy(doc)
    lists = [
        (el, list(el))
        for path in LONG_LISTS
        for el in frame.iterfind(path)
        if len(el) > PART_ITEMS and len({child.tag for child in el}) == 1
    ]
    longest = max((len(items) for _, items in lists), default=1)
    for start in range(0, longest, PART_ITEMS):
        for el, items in lists:
            el[:] = items[start : start + PART_ITEMS] or items[-1:]
        yield frame


def _schema_check(
    cid: str, title: str, proves: str, schema: etree.RelaxNG, doc
) -> dict:
    c = Check(cid, "D1", title, proves)
    errors = []
    for part in _schema_parts(doc):
        if not schema.validate(part):
            errors += [(err.line, err.message) for err in schema.error_log]
    if not errors:
        c.ok()
    for line, message in errors[:MAX_EXAMPLES]:
        c.fail(None, f"line {line}: {message}")
    return c.d


def _page_of(elem) -> int | None:
    m = re.match(r"(?:src-wiki-|SZDKLA\.)(\d+)", elem.get(XML_ID) or "")
    return int(m.group(1)) if m else None


def _offsets(quote) -> dict[str, tuple[int, int]]:
    """Each seg's start and end in the string value of its quote, in code points."""
    out: dict[str, tuple[int, int]] = {}
    pos = 0

    def walk(el) -> None:
        nonlocal pos
        start = pos
        pos += len(el.text or "")
        for child in el:
            walk(child)
            pos += len(child.tail or "")
        if el.tag == f"{T}seg":
            out[el.get(XML_ID)] = (start, pos)

    walk(quote)
    return out


def _page_of_pointer(ptr: str | None) -> int | None:
    m = re.fullmatch(r"#src-wiki-(\d+)", ptr or "")
    return int(m.group(1)) if m else None


def _value(
    tag: str,
    text: str,
    producer: str,
    state: str,
    evidence: list[dict],
    **attrs: str,
) -> dict:
    """An expected valued element: its key (tag, text, every other attribute) and provenance."""
    return {
        "key": (tag, text, tuple(sorted(attrs.items()))),
        "producer": producer,
        "state": state,
        "evidence": evidence,
    }


def _expected_authority_refs() -> dict[str, dict]:
    """Recompute expected authority URIs independently from the canonical decision files."""
    reconcil = ROOT / "data" / "reconciliation"
    wikidata = "http://www.wikidata.org/entity/"
    szd_work = "https://gams.uni-graz.at/o:szd.werkindex#"

    def is_open(dec: dict) -> bool:
        cur: dict | None = dec
        while cur:
            if cur.get("action") == "unresolved":
                return True
            cur = cur.get("supersedes")
        return False

    locations: dict[str, str] = {}
    loc_path = reconcil / "location-decisions.json"
    if loc_path.is_file():
        for dec in json.loads(loc_path.read_text(encoding="utf-8")).get(
            "decisions", []
        ):
            if (
                dec.get("action") in ("confirm", "correct")
                and dec.get("qid")
                and not is_open(dec)
            ):
                locations[dec["subject"]] = f"{wikidata}{dec['qid']}"

    publishers: dict[str, str] = {}
    persons: dict[str, str] = {}
    ag_path = reconcil / "agent-decisions.json"
    if ag_path.is_file():
        for dec in json.loads(ag_path.read_text(encoding="utf-8")).get("decisions", []):
            if dec.get("action") == "confirm" and dec.get("qid") and not is_open(dec):
                uri = f"{wikidata}{dec['qid']}"
                if dec.get("entityType") == "publisher":
                    publishers[dec["subject"]] = uri
                elif dec.get("entityType") == "person":
                    persons[dec["subject"]] = uri

    works: dict[int, str] = {}
    wk_path = reconcil / "work-decisions.json"
    if wk_path.is_file():
        for dec in json.loads(wk_path.read_text(encoding="utf-8")).get("decisions", []):
            if dec.get("action") == "confirm" and dec.get("szdId") and not is_open(dec):
                sid = str(dec.get("subjectId", ""))
                if sid.startswith("klawiter:work/"):
                    works[int(sid.removeprefix("klawiter:work/"))] = (
                        f"{szd_work}{dec['szdId']}"
                    )

    return {
        "locations": locations,
        "publishers": publishers,
        "persons": persons,
        "works": works,
    }


def _expected_auth_ref(
    tag: str, text: str, state: str, auth: dict[str, dict]
) -> str | None:
    if tag == "pubPlace":
        return auth["locations"].get(text) if state != "contested" else None
    if tag == "publisher":
        return auth["publishers"].get(text)
    if tag == "persName":
        return auth["persons"].get(text)
    return None


def _expected_structs(
    rec: dict,
    publication_layer: Callable[[int], list[dict]] | None = None,
    edition_ids: dict[str, str] | None = None,
    authority_refs: dict[str, dict] | None = None,
) -> list[dict]:
    """The records the canonical data call for on one page, recomputed without the exporter.

    A record is a biblStruct or, on an author page, the page's person, listed
    first. Each has its identifier, element, @corresp, @ana and the valued
    elements it must hold, no more and no fewer; a contribution of an author
    page holds an author link whose @source is the exact category pointer. A producer the data do not record is
    "undeclared", which no application stands for, so that the export
    cannot supply a default unnoticed.
    """
    page = rec["sourcePageId"]
    kind = rec["wikiPageKind"]
    states = (rec.get("review") or {}).get("fieldStates") or {}
    open_claims = export_tei.load_contested_claims()
    auth = authority_refs if authority_refs is not None else _expected_authority_refs()
    layer = (publication_layer or export_tei.load_layer)(page)
    # Decisions E8 and E3 of 2026-10-30: the layer's publications count whatever
    # the page kind; an author page is a person whose contributions they are.
    author = kind == "author-page"
    if not layer and not author:
        if kind != "edition-page":
            return []
        prov, evid = rec.get("_provenance") or {}, rec.get("fieldEvidence") or {}

        def flat(tag: str, field: str, text: str, **attrs: str) -> dict:
            state = states.get(field, "not-reviewed")
            if tag in ("pubPlace", "publisher", "persName") and "ref" not in attrs:
                if ref := _expected_auth_ref(tag, text, state, auth):
                    attrs["ref"] = ref
            return _value(
                tag,
                text,
                prov.get(field, "undeclared"),
                state,
                evid.get(field, []),
                **attrs,
            )

        vals = [flat("title", "title", str(rec.get("title", "")), level="m")]
        if rec.get("translator"):
            name = str(rec["translator"])
            tag = "orgName" if name.startswith("the Editorial ") else "persName"
            attrs = {"role": "translator", "label": "Translated by"}
            if ref := rec.get("translatorRef"):
                attrs["ref"] = ref
            vals.append(flat(tag, "translator", name, **attrs))
        if rec.get("languageCode"):
            vals.append(
                flat(
                    "textLang",
                    "language",
                    str(rec.get("language", "")),
                    mainLang=str(rec["languageCode"]),
                )
            )
        for tag, field in (("pubPlace", "location"), ("publisher", "publisher")):
            if rec.get(field):
                vals.append(flat(tag, field, str(rec[field])))
        if rec.get("year"):
            d_attrs = (
                {"when": str(rec["year"])}
                if export_tei._is_valid_date(rec["year"])
                else {}
            )
            vals.append(flat("date", "year", str(rec["year"]), **d_attrs))
        if rec.get("pageCount"):
            n = str(rec["pageCount"])
            # The notation of the source around the number, read back here
            # without the exporter's rule.
            stated = n
            entry = rec.get("fullBibliographicEntry") or ""
            for ev in evid.get("pageCount") or []:
                at = ev.get("textStart")
                if isinstance(at, int):
                    left = re.search(r"[\divxlcdmIVXLCDM()/]*$", entry[:at]).group()
                    right = re.match(r"[\d()/p]*\.?", entry[at:]).group()
                    if "p" in right:
                        stated = (left if left.endswith("/") else "") + right
                    break
            vals.append(flat("measure", "pageCount", stated, unit="page", quantity=n))
        content_ev = evid.get("contentItems") or []
        for idx, item in enumerate(rec.get("contentItems") or []):
            ev = [content_ev[idx]] if idx < len(content_ev) else []
            vals.append(
                _value(
                    "bibl",
                    item,
                    prov.get("contentItems", "regex"),
                    states.get("contentItems", "not-reviewed"),
                    ev,
                )
            )
        return [
            {
                "id": edition_ids[rec["@id"]]
                if edition_ids is not None
                else f"SZDKLA.{page}.1",
                "tag": "biblStruct",
                "corresp": rec["@id"],
                "ana": None,
                "values": vals,
            }
        ]

    out = []
    person = f"SZDKLA.{page}.person"
    link = None
    if author:
        evid = rec.get("fieldEvidence") or {}
        out.append(
            {
                "id": person,
                "tag": "person",
                "corresp": rec["@id"],
                "ana": None,
                "values": [
                    _value(
                        "persName",
                        str(rec.get("title", "")),
                        (rec.get("_provenance") or {}).get("title", "undeclared"),
                        states.get("title", "not-reviewed"),
                        evid.get("title", []),
                    )
                ],
            }
        )
        # The author link rests on the page-kind rule, which the dataset names
        # without a producer class; it points to the first page category the
        # rule's evidence names, and no review of it is recorded.
        named = {
            ev.get("sourceValue")
            for ev in rec.get("wikiPageKindEvidence") or []
            if ev.get("sourceField") == "categories"
        }
        cat = next(
            (n for n, c in enumerate(rec.get("categories") or [], 1) if c in named),
            None,
        )
        link = _value(
            "author",
            "",
            "regex" if rec.get("wikiPageKindRule") else "undeclared",
            "not-reviewed",
            [],
            ref=f"#{person}",
        )
        link["pointer"] = f"#src-wiki-{page}-cat{cat}" if cat else None
    for i, pub in enumerate(layer, 1):
        prov, spans = pub.get("provenance") or {}, pub.get("valueSpans") or {}
        container = pub.get("container") or {}

        def put(
            tag: str,
            field: str,
            text: str,
            evidence: list[dict] | None = None,
            state_field: str | None = None,
            prov=prov,
            spans=spans,
            **attrs: str,
        ) -> dict:
            # Independent expectation from open reconciliation claims and place
            # readings (exports.md Finding 10), not a copy of string equality.
            sf = state_field or field
            claimed = open_claims.get((page, sf), set())
            if claimed and any(
                (text == c or c in [part.strip() for part in text.split(",")])
                if sf == "location"
                else text == c
                for c in claimed
            ):
                state = "contested"
            elif field == "title" and prov.get("title") == "editor":
                state = "confirmed"
            elif sf in states:
                flat_val = str(rec.get(sf, ""))
                if flat_val == text or (
                    sf == "location"
                    and flat_val
                    and flat_val in [part.strip() for part in text.split(",")]
                ):
                    state = states[sf]
                else:
                    state = "not-reviewed"
            else:
                state = "not-reviewed"
            if tag in ("pubPlace", "publisher", "persName") and "ref" not in attrs:
                if ref := _expected_auth_ref(tag, text, state, auth):
                    attrs["ref"] = ref
            return _value(
                tag,
                text,
                prov.get(field, "undeclared"),
                state,
                spans.get(field, []) if evidence is None else evidence,
                **attrs,
            )

        def piece(name: str, spans=spans) -> list[dict]:
            return [s for s in spans.get("container", []) if s.get("part") == name]

        vals = [dict(link)] if link else []
        if pub.get("title"):
            level = "a" if container else "m"
            vals.append(put("title", "title", pub["title"], level=level))
        if container.get("title"):
            vals.append(put("title", "container", container["title"], piece("title")))
        for name, unit in (("issue", "issue"), ("pages", "page")):
            if container.get(name):
                vals.append(
                    put(
                        "biblScope",
                        "container",
                        container[name],
                        piece(name),
                        unit=unit,
                    )
                )
        for cr in pub.get("credits") or []:
            name = cr.get("name", "")
            vals.append(
                put(
                    "persName",
                    "credits",
                    name,
                    [
                        s
                        for s in spans.get("credits", [])
                        if s.get("part") == "name" and s.get("value") == name
                    ],
                    role=cr.get("role", ""),
                    label=cr.get("creditLabel") or cr.get("role", ""),
                )
            )
        if pub.get("languageCode"):
            vals.append(
                put(
                    "textLang",
                    "language",
                    pub.get("language", ""),
                    mainLang=pub["languageCode"],
                )
            )
        if pub.get("editionStatement"):
            vals.append(put("edition", "editionStatement", pub["editionStatement"]))
        imprints_data = pub.get("imprints") or []
        has_date = pub.get("year") is not None or bool(pub.get("yearRaw"))
        if imprints_data:
            imp_spans = spans.get("imprints") or []
            imp_used: set[int] = set()
            for idx, imp_item in enumerate(imprints_data):
                if imp_item.get("place"):
                    ev = export_tei._pop_span(
                        imp_spans, imp_used, part="place", value=imp_item["place"]
                    )
                    vals.append(
                        put("pubPlace", "imprints", imp_item["place"], ev, "location")
                    )
                if idx == 0 and container.get("place"):
                    vals.append(
                        put("pubPlace", "container", container["place"], piece("place"))
                    )
                if imp_item.get("publisher"):
                    ev = export_tei._pop_span(
                        imp_spans,
                        imp_used,
                        part="publisher",
                        value=imp_item["publisher"],
                    )
                    vals.append(
                        put(
                            "publisher",
                            "imprints",
                            imp_item["publisher"],
                            ev,
                            "publisher",
                        )
                    )
                if idx == 0 and has_date:
                    year = pub.get("year")
                    d_attrs = (
                        {"when": str(year)} if export_tei._is_valid_date(year) else {}
                    )
                    text = str(pub.get("yearRaw") or year)
                    vals.append(put("date", "yearRaw", text, **d_attrs))
        else:
            for pl in pub.get("places") or []:
                ev = [s for s in spans.get("places", []) if s.get("value") == pl]
                vals.append(put("pubPlace", "places", pl, ev, "location"))
            # After the publication's places, in document order: equal keys are
            # matched in order, and a container may name the same place (page 4145).
            if container.get("place"):
                vals.append(
                    put("pubPlace", "container", container["place"], piece("place"))
                )
            if pub.get("publisher"):
                vals.append(put("publisher", "publisher", pub["publisher"]))
            if has_date:
                year = pub.get("year")
                d_attrs = {"when": str(year)} if export_tei._is_valid_date(year) else {}
                text = str(pub.get("yearRaw") or year)
                vals.append(put("date", "yearRaw", text, **d_attrs))
        extent = pub.get("extent") or {}
        if extent.get("raw"):
            ev = [s for s in spans.get("extent", []) if s.get("part") == "raw"]
            qty = (
                {"quantity": str(extent["numbered"])} if extent.get("numbered") else {}
            )
            vals.append(put("measure", "extent", extent["raw"], ev, unit="page", **qty))
        if pub.get("series"):
            vals.append(put("title", "series", pub["series"], level="s"))
            if pub.get("seriesGloss"):
                vals.append(
                    put(
                        "title",
                        "seriesGloss",
                        pub["seriesGloss"],
                        level="s",
                        type="gloss",
                    )
                )
            if pub.get("seriesVolume"):
                vals.append(
                    put(
                        "biblScope",
                        "seriesVolume",
                        str(pub["seriesVolume"]),
                        unit="volume",
                    )
                )
        if pub.get("note"):
            vals.append(put("note", "note", pub["note"], type="editorial"))
        online = pub.get("online") or {}
        if online.get("url"):
            on_ev = [s for s in spans.get("online", []) if s.get("part") == "url"]
            vals.append(
                put(
                    "ref",
                    "online",
                    online.get("note") or online["url"],
                    on_ev,
                    type="online",
                    target=online["url"],
                )
            )
        for flag in pub.get("reviewFlags") or []:
            vals.append(
                _value(
                    "note",
                    flag.get("detail", ""),
                    "regex",
                    "not-reviewed",
                    [],
                    type="reviewFlag",
                    subtype=flag.get("code", ""),
                )
            )
        contrib_spans = spans.get("contributions") or []
        contrib_used: set[int] = set()
        for contrib in pub.get("contributions") or []:
            if contrib.get("title"):
                ev = export_tei._pop_span(
                    contrib_spans, contrib_used, part="title", value=contrib["title"]
                )
                vals.append(
                    put("title", "contributions", contrib["title"], ev, level="a")
                )
            for cr in contrib.get("credits") or []:
                name = cr.get("name", "")
                ev = export_tei._pop_span(
                    contrib_spans, contrib_used, part="credits.name", value=name
                )
                vals.append(
                    put(
                        "persName",
                        "contributions",
                        name,
                        ev,
                        role=cr.get("role", ""),
                        label=cr.get("creditLabel") or cr.get("role", ""),
                    )
                )
            if contrib.get("pages"):
                ev = export_tei._pop_span(
                    contrib_spans, contrib_used, part="pages", value=contrib["pages"]
                )
                vals.append(
                    put(
                        "biblScope",
                        "contributions",
                        contrib["pages"],
                        ev,
                        unit="page",
                    )
                )
            if contrib.get("note"):
                ev = export_tei._pop_span(
                    contrib_spans, contrib_used, part="note", value=contrib["note"]
                )
                vals.append(put("note", "contributions", contrib["note"], ev))
        out.append(
            {
                "id": edition_ids[pub["id"]]
                if edition_ids is not None
                else f"SZDKLA.{page}.{i}",
                "tag": "biblStruct",
                "corresp": pub["id"],
                "ana": f"#{pub['reviewStatus']}" if pub.get("reviewStatus") else None,
                "values": vals,
            }
        )
    return out


def _exported_values(struct) -> list:
    """The valued elements of a biblStruct, each with its key as `_value` builds it."""
    out = []
    for el in struct.iter():
        if not isinstance(el.tag, str) or el.get("resp") is None:
            continue
        attrs = {
            k: v
            for k, v in el.attrib.items()
            if k not in ("resp", "ana", "source", XML_ID)
        }
        parent = el.getparent()
        if parent is not None and parent.tag == f"{T}respStmt":
            label = parent.find(f"{T}resp")
            attrs["label"] = label.text if label is not None else None
        key = (etree.QName(el).localname, el.text or "", tuple(sorted(attrs.items())))
        out.append((key, el))
    return out


def _located(evidence: list[dict]) -> tuple[int, int] | None:
    return next(
        (
            (e["textStart"], e["textEnd"])
            for e in evidence
            if isinstance(e.get("textStart"), int) and isinstance(e.get("textEnd"), int)
        ),
        None,
    )


@dataclasses.dataclass
class Checked:
    """The checks of one export and what the report reads besides them."""

    checks: list[dict]
    doc: etree._Element | None = None
    coverage: list[dict] = dataclasses.field(default_factory=list)
    values: Counter = dataclasses.field(default_factory=Counter)
    structs: dict = dataclasses.field(default_factory=dict)
    seg_pos: dict = dataclasses.field(default_factory=dict)


def _profile() -> etree.RelaxNG:
    return etree.RelaxNG(etree.parse(str(PROFILE)))


def check_export(
    raw: bytes,
    records: dict[int, dict],
    *,
    profile: etree.RelaxNG | None = None,
    tei_all: etree.RelaxNG | None = None,
    rebuilt: bytes | None = None,
    meta: dict | None = None,
    publication_layer: Callable[[int], list[dict]] | None = None,
    edition_ids: dict[str, str] | None = None,
) -> Checked:
    """Run the checks on the bytes of an export of `records`, without rebuilding it.

    tei_all, the determinism check, the profile schema and the header check
    (`meta`, the dataset's `_meta`) run only when their input is given, so that the mutation suite can check many wrong documents
    against the profile schema and the invariants in reasonable time.
    """
    checks: list[dict] = []

    c = Check(
        "well-formed",
        "D1",
        "The export is well-formed XML",
        "An XML parser reads the whole export without error.",
    )
    try:
        doc = etree.fromstring(raw)
        c.ok()
    except etree.XMLSyntaxError as exc:
        c.fail(None, str(exc))
        return Checked(checks=[c.d])
    checks.append(c.d)
    if tei_all is not None:
        checks.append(
            _schema_check(
                "tei-all",
                "The export is valid TEI",
                "The export validates against tei_all of TEI P5 4.12.0.",
                tei_all,
                doc,
            )
        )

    if rebuilt is not None:
        c = Check(
            "deterministic",
            "D1",
            "The export is reproducible",
            "Two runs over the same data give the same bytes.",
        )
        c.ok() if rebuilt == raw else c.fail(None, "two builds differ")
        checks.append(c.d)

    ids = Counter(el.get(XML_ID) for el in doc.iter() if el.get(XML_ID))
    by_id = {el.get(XML_ID): el for el in doc.iter() if el.get(XML_ID)}
    c = Check("ids-unique", "D1", "Identifiers are unique", "No xml:id occurs twice.")
    for ident, n in ids.items():
        c.ok() if n == 1 else c.fail(
            _page_of(by_id[ident]), f"{ident} occurs {n} times"
        )
    checks.append(c.d)

    header = doc.find(f"{T}teiHeader")
    c = Check(
        "header-title",
        "D1",
        "The object's title comes first",
        "The first title in the header, which the Dublin Core mapping of GAMS reads, is the object's German title, and no source entry stands in the header.",
    )
    first = header.find(f".//{T}title") if header is not None else None
    c.ok() if first is not None and first.text == "Klawiter-Bibliographie Stefan Zweig digital" else c.fail(
        None, f"first title is {first.text if first is not None else None!r}"
    )
    wiki_in_header = (
        header.findall(f".//{T}bibl[@type='wikiPage']") if header is not None else []
    )
    c.ok() if not wiki_in_header else c.fail(
        None, f"{len(wiki_in_header)} source entries in the header"
    )
    checks.append(c.d)

    if meta is not None:
        c = Check(
            "header-provenance",
            "D1",
            "The header names the dump and the producers",
            "The checksum of the wiki dump and the name and version of each application in the header are those the canonical data record.",
        )
        dump = meta.get("sourceDump") or {}
        sha = doc.find(f"{T}teiHeader//{T}sourceDesc/{T}bibl/{T}idno[@type='sha256']")
        got_sha = sha.text if sha is not None else None
        c.ok() if got_sha == dump.get("sha256") else c.fail(
            None, f"dump sha256 {got_sha}, expected {dump.get('sha256')}"
        )
        llm = meta.get("llmEnrichment") or {}
        frozen = llm.get("frozenAt", "")
        version = str(meta.get("version", "0"))
        for xml_id, ident, ver in (
            ("app-rules", "klawiter-rules", version),
            ("app-derivation", "klawiter-derivation", version),
            ("app-concordance", "klawiter-concordance", version),
            # @version takes a number; the date the model cache was frozen stands in for it.
            ("app-llm", llm.get("model"), frozen[:10].replace("-", ".")),
            ("app-agents", "klawiter-agents", version),
        ):
            el = by_id.get(xml_id)
            got = (el.get("ident"), el.get("version")) if el is not None else None
            c.ok() if got == (ident, ver) else c.fail(
                None, f"{xml_id}: {got}, expected {(ident, ver)}"
            )
        desc = by_id.get("app-llm")
        desc = desc.findtext(f"{T}desc") if desc is not None else ""
        for part in (frozen, llm.get("promptSha256", "")):
            c.ok() if part and part in desc else c.fail(
                None, f"app-llm description lacks {part!r}"
            )
        checks.append(c.d)

    # Source text: the quote of each page is the canonical entry text, character for character.
    quotes = {
        _page_of(b): b.find(f"{T}quote")
        for b in doc.iterfind(f".//{T}standOff/{T}listBibl/{T}bibl[@type='wikiPage']")
    }
    c = Check(
        "source-text",
        "D1",
        "Klawiter's text survives unaltered",
        "The text of every source entry in the TEI equals the entry text of the canonical data, character for character, and its page title, page id, revision, page kind and categories are those of the page.",
    )
    for page, rec in records.items():
        q = quotes.get(page)
        want = rec.get("fullBibliographicEntry") or ""
        got = "".join(q.itertext()) if q is not None else None
        if got == want:
            c.ok()
        else:
            at = next(
                (i for i, (a, b) in enumerate(zip(got or "", want)) if a != b),
                min(len(got or ""), len(want)),
            )
            c.fail(
                page,
                f"differs at offset {at}" if got is not None else "no source entry",
            )
        bibl = q.getparent() if q is not None else None
        if bibl is None:
            continue
        revision = (rec.get("revisionDates") or {}).get("lastRevisionId")
        entry = {
            "kind": bibl.get("subtype"),
            "entryType": bibl.findtext(f"{T}note[@type='entryType']"),
            "title": bibl.findtext(f"{T}title") or "",
            "pageId": bibl.findtext(f"{T}idno[@type='pageId']"),
            "revision": bibl.findtext(f"{T}idno[@type='revision']"),
            "categories": [
                seg.text or ""
                for seg in bibl.iterfind(f"{T}note[@type='categories']/{T}seg")
            ],
        }
        canon = {
            "kind": rec["wikiPageKind"],
            "entryType": rec.get("entryType"),
            "title": rec.get("title") or "",
            "pageId": str(page),
            "revision": str(revision) if revision is not None else None,
            "categories": list(rec.get("categories") or []),
        }
        for key, want_val in canon.items():
            c.ok() if entry[key] == want_val else c.fail(
                page, f"{key} {entry[key]!r}, expected {want_val!r}"
            )
    checks.append(c.d)

    seg_pos: dict[str, tuple[int, int, str]] = {}
    for page, q in quotes.items():
        if q is None:
            continue
        text = "".join(q.itertext())
        for sid, (s, e) in _offsets(q).items():
            seg_pos[sid] = (s, e, text)

    # Pointers: every #id resolves, every range lies inside its entry, every seg is pointed to.
    c = Check(
        "pointers",
        "D1",
        "Every pointer resolves",
        "Every @resp, @ana, @source, @active, @passive and @mutual, and every local @ref, names an element of the document, and every range pointer lies inside its entry.",
    )
    pointed: set[str] = set()
    for el in doc.iter():
        for attr in ("resp", "ana", "source", "active", "passive", "mutual", "ref"):
            val = el.get(attr)
            # @ref also holds authority URIs (Wikidata, GND); sameWorkAs/@passive holds SZD work URIs.
            if not val:
                continue
            if attr == "ref" and not val.startswith("#"):
                continue
            if (
                attr == "passive"
                and el.get("name") == "sameWorkAs"
                and val.startswith("https://")
            ):
                continue
            m = RANGE.fullmatch(val)
            if m:
                q = by_id.get(m.group(1))
                start, length = int(m.group(2)), int(m.group(3))
                if q is not None and start + length <= len("".join(q.itertext())):
                    c.ok()
                else:
                    c.fail(
                        _page_of(q) if q is not None else None,
                        f"range {val} outside its entry",
                    )
                continue
            for ptr in val.split():
                if ptr.startswith("#") and ptr[1:] in by_id:
                    c.ok()
                    pointed.add(ptr[1:])
                else:
                    c.fail(None, f"{attr}={ptr} resolves to nothing")
    checks.append(c.d)
    c = Check(
        "segs-pointed",
        "D1",
        "Every marked passage carries a value",
        "Every seg in a source entry is the passage of at least one value, so marked text is read text.",
    )
    for sid in seg_pos:
        c.ok() if sid in pointed else c.fail(
            _page_of(by_id[sid]), f"{sid} is pointed to by no value"
        )
    checks.append(c.d)

    # Publications: one biblStruct per publication of the layer, one from the
    # flat record of an edition page without a layer, a person per author page.
    auth_refs = _expected_authority_refs()
    expected = {
        page: _expected_structs(rec, publication_layer, edition_ids, auth_refs)
        for page, rec in records.items()
    }
    structs = {s.get(XML_ID): s for s in doc.iterfind(f".//{T}body//{T}biblStruct")}
    structs.update(
        (p.get(XML_ID), p) for p in doc.iterfind(f"{T}standOff/{T}listPerson/{T}person")
    )
    describes: dict[int, list] = {}
    for rel in doc.iterfind(f".//{T}relation[@name='describes']"):
        describes.setdefault(_page_of_pointer(rel.get("active")), []).append(rel)
    c = Check(
        "publications",
        "D1",
        "Each publication is its own record",
        "A page gives one biblStruct per publication of its publication layer whatever its kind, an edition page without a layer one from its flat record, an author page a person before its contributions; each with the record link of the canonical data and a relation from its source entry, and nothing else.",
    )
    wanted_ids = set()
    for page, rec in records.items():
        want = [s["id"] for s in expected[page]]
        wanted_ids.update(want)
        got = [rel.get("passive", "")[1:] for rel in describes.get(page, [])]
        c.ok() if got == want else c.fail(
            page, f"{rec['wikiPageKind']}: relations to {got}, expected {want}"
        )
        for exp in expected[page]:
            struct = structs.get(exp["id"])
            if struct is None:
                c.fail(page, f"{exp['id']} is missing")
            elif etree.QName(struct).localname != exp["tag"]:
                c.fail(
                    page,
                    f"{exp['id']}: a {etree.QName(struct).localname}, expected a {exp['tag']}",
                )
            elif struct.get("corresp") != exp["corresp"]:
                c.fail(
                    page,
                    f"{exp['id']}: corresp {struct.get('corresp')}, expected {exp['corresp']}",
                )
            else:
                c.ok()
    for sid in structs.keys() - wanted_ids:
        if _page_of(structs[sid]) in records:
            c.fail(_page_of(structs[sid]), f"{sid} is not called for by the data")
    checks.append(c.d)

    # Values: recomputed from the canonical data; the valued elements of each
    # biblStruct must be exactly the expected ones, then producer, state and passage.
    c_val = Check(
        "values",
        "D1",
        "Every exported value arrives unchanged",
        "The valued elements of each publication and person (every element with @resp, its text and attributes, an author link's @ref among them) are exactly those the canonical data call for, none missing and none added; print citations likewise.",
    )
    c_resp = Check(
        "producers",
        "D1",
        "Every value names its producer",
        "@resp of each value and print citation is the application of the producer class the canonical data record for it; a describes relation names the rules.",
    )
    c_state = Check(
        "states",
        "D1",
        "Every value carries its review state",
        "@ana of each value and print citation is its state in the canonical data, the review state where one is recorded and not-reviewed otherwise; @ana of a publication is its review status, and a describes relation is not reviewed.",
    )
    c_src = Check(
        "passages",
        "D1",
        "Every located value points to its passage",
        "A value whose evidence locates a passage points to it and the passage is the text at those offsets; a value read from the page title or a category points there; an author link points to the category its page-kind rule names; a value without evidence points nowhere.",
    )
    app = {
        "regex": "#app-rules",
        "llm": "#app-llm",
        "derived": "#app-derivation",
        "editor": "#app-editor",
    }
    values = Counter()

    def judge(page: int, rec: dict, label: str, exp: dict, el) -> None:
        # No default: a producer class the export does not declare is a fault, not a rule.
        want_resp = app.get(exp["producer"], f"undeclared producer {exp['producer']!r}")
        c_resp.ok() if el.get("resp") == want_resp else c_resp.fail(
            page, f"{label}: resp {el.get('resp')}, expected {want_resp}"
        )
        c_state.ok() if el.get("ana") == f"#{exp['state']}" else c_state.fail(
            page, f"{label}: ana {el.get('ana')}, expected #{exp['state']}"
        )
        span = _located(exp["evidence"])
        src = el.get("source")
        if "pointer" in exp:
            # A statement whose passage is fixed by the data, such as an author link's category.
            c_src.ok() if src == exp["pointer"] else c_src.fail(
                page, f"{label}: source {src}, expected {exp['pointer']}"
            )
            if src is not None:
                values["withMetaSource"] += 1
            return
        if span is None:
            gaps = {e.get("gap") for e in exp["evidence"]}
            meta = None
            if "page-title" in gaps:
                meta = re.compile(rf"#src-wiki-{page}-title")
            elif "category-markup" in gaps and rec.get("categories"):
                meta = re.compile(rf"#src-wiki-{page}-cat\d+")
            if meta is not None:
                if src and meta.fullmatch(src) and src[1:] in by_id:
                    c_src.ok()
                    values["withMetaSource"] += 1
                else:
                    c_src.fail(page, f"{label}: source {src}, expected {meta.pattern}")
                return
            values[next((g for g in gaps if g), "no-evidence")] += 1
            c_src.ok() if src is None else c_src.fail(
                page, f"{label}: source {src} without evidence"
            )
            return
        m = RANGE.fullmatch(src or "")
        if m and m.group(1) == f"src-wiki-{page}-text":
            got = (int(m.group(2)), int(m.group(2)) + int(m.group(3)))
            values["byRange"] += 1
        elif src and src[1:] in seg_pos and _page_of(by_id[src[1:]]) == page:
            got = seg_pos[src[1:]][:2]
        else:
            c_src.fail(page, f"{label} has no passage of its entry, evidence {span}")
            return
        if got != span:
            c_src.fail(page, f"{label} points to {got}, evidence {span}")
            return
        entry = rec.get("fullBibliographicEntry") or ""
        # A print citation records its source text, so its passage must be those words.
        if "verbatim" in exp and entry[span[0] : span[1]] != exp["verbatim"]:
            c_src.fail(
                page,
                f"{label}: passage {span} reads {entry[span[0] : span[1]]!r}",
            )
            return
        c_src.ok()
        values["withPassage"] += 1
        if (rec.get("fullBibliographicEntry") or "")[span[0] : span[1]] != el.text:
            values["textDiffers"] += 1

    for page, rec in records.items():
        for exp_struct in expected[page]:
            struct = structs.get(exp_struct["id"])
            if struct is None:
                c_val.fail(page, f"{exp_struct['id']} is missing")
                continue
            want_ana = exp_struct["ana"]
            c_state.ok() if struct.get("ana") == want_ana else c_state.fail(
                page,
                f"{exp_struct['id']}: ana {struct.get('ana')}, expected {want_ana}",
            )
            got: dict[tuple, list] = {}
            for key, el in _exported_values(struct):
                got.setdefault(key, []).append(el)
            for exp in exp_struct["values"]:
                values["total"] += 1
                tag, text = exp["key"][0], exp["key"][1]
                label = f"{exp_struct['id']} {tag} {text!r}"
                if not got.get(exp["key"]):
                    c_val.fail(page, f"{label} {dict(exp['key'][2])} is missing")
                    continue
                c_val.ok()
                judge(page, rec, label, exp, got[exp["key"]].pop(0))
            for key, els in got.items():
                for _ in els:
                    c_val.fail(page, f"{exp_struct['id']}: unexpected {key}")
        # Print citations: the note of the source entry, in the order of the data.
        state = ((rec.get("review") or {}).get("fieldStates") or {}).get(
            "printAddressCitations", "not-reviewed"
        )
        # Citations are read by rule only (lib/print_addresses.py, called from
        # 05_to_jsonld.py); the dataset records no producer class for them.
        producer = (rec.get("_provenance") or {}).get("printAddressCitations", "regex")
        source = by_id.get(f"src-wiki-{page}")
        cited = (
            source.findall(f"{T}note[@type='printCitations']/{T}idno")
            if source is not None
            else []
        )
        cites = rec.get("printAddressCitations") or []
        # sourceStart counts in the raw wikitext; the entry-text passage is the
        # located evidence, one per citation in the same order.
        cite_ev = (rec.get("fieldEvidence") or {}).get("printAddressCitations") or []
        if len(cited) != len(cites):
            c_val.fail(page, f"{len(cited)} print citations, expected {len(cites)}")
        for n, (cite, el) in enumerate(zip(cites, cited)):
            values["total"] += 1
            label = f"print citation {cite.get('printAddress')!r}"
            if (el.text, el.get("type"), el.get("subtype")) != (
                cite.get("printAddress"),
                "printAddress",
                cite.get("printVolume"),
            ):
                c_val.fail(page, f"{label}: {el.text!r} {el.get('subtype')}")
                continue
            c_val.ok()
            judge(
                page,
                rec,
                label,
                {
                    "producer": producer,
                    "state": state,
                    "evidence": [cite_ev[n]] if n < len(cite_ev) else [],
                    "verbatim": cite.get("sourceValue"),
                },
                el,
            )
        for rel in describes.get(page, []):
            c_resp.ok() if rel.get("resp") == "#app-rules" else c_resp.fail(
                page, f"describes relation: resp {rel.get('resp')}"
            )
            c_state.ok() if rel.get("ana") == "#not-reviewed" else c_state.fail(
                page, f"describes relation: ana {rel.get('ana')}"
            )

        # Page-level D2 structures on the source bibl and seeAlso relations.
        rec_states = (rec.get("review") or {}).get("fieldStates") or {}
        rec_ev = rec.get("fieldEvidence") or {}

        # Page reviewFlags
        rf_els = (
            source.findall(f"{T}note[@type='reviewFlag']") if source is not None else []
        )
        rf_want = rec.get("reviewFlags") or []
        if len(rf_els) != len(rf_want):
            c_val.fail(page, f"{len(rf_els)} page reviewFlags, expected {len(rf_want)}")
        for flag, el in zip(rf_want, rf_els):
            values["total"] += 1
            label = f"page reviewFlag {flag.get('code')!r}"
            if (el.text or "", el.get("subtype"), el.get("n")) != (
                flag.get("detail", ""),
                flag.get("code", ""),
                flag.get("field"),
            ):
                c_val.fail(page, f"{label}: mismatch")
                continue
            c_val.ok()
            judge(
                page,
                rec,
                label,
                {"producer": "regex", "state": "not-reviewed", "evidence": []},
                el,
            )

        # Page originalTitle
        orig_el = (
            source.find(f"{T}relatedItem[@type='original']/{T}bibl/{T}title")
            if source is not None
            else None
        )
        orig_want = rec.get("originalTitle") or ""
        if bool(orig_want) != (orig_el is not None):
            c_val.fail(
                page, f"originalTitle presence mismatch (want {bool(orig_want)})"
            )
        elif orig_el is not None:
            values["total"] += 1
            label = f"originalTitle {orig_want!r}"
            if (orig_el.text or "") != orig_want:
                c_val.fail(page, f"{label}: got {orig_el.text!r}")
            else:
                c_val.ok()
                judge(
                    page,
                    rec,
                    label,
                    {
                        "producer": "regex",
                        "state": rec_states.get("originalTitle", "not-reviewed"),
                        "evidence": rec_ev.get("originalTitle") or [],
                    },
                    orig_el,
                )

        # Page reprints
        rep_els = (
            source.findall(f"{T}relatedItem[@type='reprint']/{T}bibl")
            if source is not None
            else []
        )
        rep_want = rec.get("reprints") or []
        rep_ev = rec_ev.get("reprints") or []
        if len(rep_els) != len(rep_want):
            c_val.fail(page, f"{len(rep_els)} reprints, expected {len(rep_want)}")
        for n, (item, el) in enumerate(zip(rep_want, rep_els)):
            values["total"] += 1
            label = f"reprint {item[:40]!r}"
            if (el.text or "") != item:
                c_val.fail(page, f"{label}: got {el.text!r}")
                continue
            c_val.ok()
            judge(
                page,
                rec,
                label,
                {
                    "producer": "regex",
                    "state": rec_states.get("reprints", "not-reviewed"),
                    "evidence": [rep_ev[n]] if n < len(rep_ev) else [],
                },
                el,
            )

        # Page translationStatements
        ts_fields = (
            "title",
            "container",
            "language",
            "place",
            "publisher",
            "year",
            "yearRaw",
            "translator",
        )
        ts_want = [
            ts
            for ts in (rec.get("translationStatements") or [])
            if any(ts.get(k) for k in ts_fields)
        ]
        ts_els = (
            source.findall(f"{T}relatedItem[@type='translation']/{T}biblStruct")
            if source is not None
            else []
        )
        if len(ts_els) != len(ts_want):
            c_val.fail(
                page,
                f"{len(ts_els)} translationStatements, expected {len(ts_want)}",
            )
        ts_state = rec_states.get("translationStatements", "not-reviewed")
        for ts, tstruct in zip(ts_want, ts_els):
            ts_ev = (
                [{"textStart": ts["textStart"], "textEnd": ts["textEnd"]}]
                if isinstance(ts.get("textStart"), int)
                and isinstance(ts.get("textEnd"), int)
                else []
            )
            exp_ts: list[dict] = []
            has_c = bool(ts.get("container"))
            if ts.get("title"):
                exp_ts.append(
                    _value(
                        "title",
                        ts["title"],
                        "regex",
                        ts_state,
                        ts_ev,
                        level="a" if has_c else "m",
                    )
                )
            if ts.get("container"):
                exp_ts.append(
                    _value("title", ts["container"], "regex", ts_state, ts_ev)
                )
            if ts.get("translator"):
                tr_a: dict[str, str] = {
                    "role": "translator",
                    "label": "Translated by",
                }
                if ref := _expected_auth_ref(
                    "persName", ts["translator"], ts_state, auth_refs
                ):
                    tr_a["ref"] = ref
                exp_ts.append(
                    _value(
                        "persName",
                        ts["translator"],
                        "regex",
                        ts_state,
                        ts_ev,
                        **tr_a,
                    )
                )
            if ts.get("language"):
                la = {"mainLang": ts["languageCode"]} if ts.get("languageCode") else {}
                exp_ts.append(
                    _value("textLang", ts["language"], "regex", ts_state, ts_ev, **la)
                )
            if ts.get("place"):
                pl_a = (
                    {"ref": ref}
                    if (
                        ref := _expected_auth_ref(
                            "pubPlace", ts["place"], ts_state, auth_refs
                        )
                    )
                    else {}
                )
                exp_ts.append(
                    _value("pubPlace", ts["place"], "regex", ts_state, ts_ev, **pl_a)
                )
            if ts.get("publisher"):
                pb_a = (
                    {"ref": ref}
                    if (
                        ref := _expected_auth_ref(
                            "publisher", ts["publisher"], ts_state, auth_refs
                        )
                    )
                    else {}
                )
                exp_ts.append(
                    _value(
                        "publisher", ts["publisher"], "regex", ts_state, ts_ev, **pb_a
                    )
                )
            if ts.get("year") is not None or ts.get("yearRaw"):
                y = ts.get("year")
                da = {"when": str(y)} if export_tei._is_valid_date(y) else {}
                exp_ts.append(
                    _value(
                        "date",
                        str(ts.get("yearRaw") or y),
                        "regex",
                        ts_state,
                        ts_ev,
                        **da,
                    )
                )
            got_ts: dict[tuple, list] = {}
            for key, el in _exported_values(tstruct):
                got_ts.setdefault(key, []).append(el)
            for exp in exp_ts:
                values["total"] += 1
                label = f"translation {exp['key'][0]} {exp['key'][1]!r}"
                if not got_ts.get(exp["key"]):
                    c_val.fail(page, f"{label} is missing")
                    continue
                c_val.ok()
                judge(page, rec, label, exp, got_ts[exp["key"]].pop(0))
            for key, els in got_ts.items():
                for _ in els:
                    c_val.fail(page, f"translation: unexpected {key}")

    # Page seeAlso: resolved relations and unresolved notes
    title_to_pages: dict[str, list[int]] = {}
    for p, r in records.items():
        title_to_pages.setdefault(r.get("title", ""), []).append(p)
    see_also_rels: dict[int, list] = {}
    for rel in doc.iterfind(f".//{T}relation[@name='seeAlso']"):
        see_also_rels.setdefault(_page_of_pointer(rel.get("active")), []).append(rel)
    for page, rec in records.items():
        sa_state = ((rec.get("review") or {}).get("fieldStates") or {}).get(
            "seeAlso", "not-reviewed"
        )
        sa_ev = (rec.get("fieldEvidence") or {}).get("seeAlso") or []
        want_targets: list[str] = []
        want_notes: list[tuple[str, list[dict]]] = []
        for idx, target_title in enumerate(rec.get("seeAlso") or []):
            hits = title_to_pages.get(target_title, [])
            if len(hits) == 1 and hits[0] != page:
                want_targets.append(f"#src-wiki-{hits[0]}")
            else:
                want_notes.append(
                    (target_title, [sa_ev[idx]] if idx < len(sa_ev) else [])
                )
        got_rels = see_also_rels.get(page, [])
        got_targets = [r.get("passive") for r in got_rels]
        if got_targets != want_targets:
            c_val.fail(
                page, f"seeAlso relations {got_targets}, expected {want_targets}"
            )
        else:
            c_val.ok(len(want_targets))
        for rel in got_rels:
            c_resp.ok() if rel.get("resp") == "#app-rules" else c_resp.fail(
                page, f"seeAlso relation: resp {rel.get('resp')}"
            )
            c_state.ok() if rel.get("ana") == f"#{sa_state}" else c_state.fail(
                page, f"seeAlso relation: ana {rel.get('ana')}, expected #{sa_state}"
            )
        source = by_id.get(f"src-wiki-{page}")
        got_notes = (
            source.findall(f"{T}note[@type='seeAlso']") if source is not None else []
        )
        if len(got_notes) != len(want_notes):
            c_val.fail(
                page, f"{len(got_notes)} seeAlso notes, expected {len(want_notes)}"
            )
        for (title, ev), el in zip(want_notes, got_notes):
            values["total"] += 1
            label = f"seeAlso note {title!r}"
            if (el.text or "") != title:
                c_val.fail(page, f"{label}: got {el.text!r}")
                continue
            c_val.ok()
            judge(
                page,
                rec,
                label,
                {"producer": "regex", "state": sa_state, "evidence": ev},
                el,
            )
    checks += [c_val.d, c_resp.d, c_state.d, c_src.d]

    c_work = Check(
        "work-relations",
        "D2",
        "Verified work links are emitted as proposed sameWorkAs relations",
        "Every confirm decision in work-decisions.json for an exported page appears as a sameWorkAs relation with resp=#app-agents and ana=#proposed, and none are added.",
    )
    got_works: dict[int, list] = {}
    for rel in doc.iterfind(f".//{T}relation[@name='sameWorkAs']"):
        got_works.setdefault(_page_of_pointer(rel.get("active")), []).append(rel)
    for page in records:
        want_uri = auth_refs["works"].get(page)
        rels = got_works.get(page, [])
        if want_uri is None:
            if not rels:
                c_work.ok()
            else:
                c_work.fail(
                    page,
                    f"unexpected sameWorkAs relation {[r.get('passive') for r in rels]}",
                )
        else:
            if len(rels) != 1:
                c_work.fail(page, f"expected 1 sameWorkAs relation, got {len(rels)}")
            else:
                rel = rels[0]
                if (rel.get("passive"), rel.get("resp"), rel.get("ana")) == (
                    want_uri,
                    "#app-agents",
                    "#proposed",
                ):
                    c_work.ok()
                else:
                    c_work.fail(
                        page,
                        f"sameWorkAs mismatch: {(rel.get('passive'), rel.get('resp'), rel.get('ana'))}",
                    )
    checks.append(c_work.d)

    if edition_ids is not None:
        c_reg = Check(
            "edition-id-register",
            "D2",
            "Frozen edition ID register matches export and pilot subset",
            "data/provenance/szd-edition-ids.json holds valid unique SZDKLA.<page>.<n> IDs, contains all pilot IDs unchanged, and matches every exported biblStruct.",
        )
        pilot_path = ROOT / "data" / "provenance" / "szd-pilot-edition-ids.json"
        if pilot_path.is_file():
            pilot_ids = json.loads(pilot_path.read_text(encoding="utf-8")).get(
                "editionIds", {}
            )
            for corresp, pid in pilot_ids.items():
                if edition_ids.get(corresp) == pid:
                    c_reg.ok()
                else:
                    c_reg.fail(
                        None,
                        f"pilot ID mismatch for {corresp}: register has {edition_ids.get(corresp)!r}, expected {pid!r}",
                    )
        for sid, struct in structs.items():
            if etree.QName(struct).localname != "biblStruct":
                continue
            corresp = struct.get("corresp")
            if edition_ids.get(corresp) == sid:
                c_reg.ok()
            else:
                c_reg.fail(
                    _page_of(struct),
                    f"biblStruct {corresp} has xml:id={sid}, register has {edition_ids.get(corresp)!r}",
                )
        checks.append(c_reg.d)

    c_rt = Check(
        "record-types",
        "D2",
        "Every page kind has its TEI shape",
        "Every page carries its wikiPageKind and entryType; author pages become persons with author-linked contributions; publications with containers (on author and non-author pages) carry analytic + monogr.",
    )
    entry_types_vocab = {
        "collected-works",
        "correspondence",
        "drama",
        "dramatic-reading",
        "essay",
        "fiction",
        "film",
        "foreword",
        "historical-study",
        "newspaper",
        "other",
        "poetry",
        "secondary-literature",
        "symposium",
        "translation",
    }
    for page, rec in records.items():
        source = by_id.get(f"src-wiki-{page}")
        et = (
            source.findtext(f"{T}note[@type='entryType']")
            if source is not None
            else None
        )
        if et == rec.get("entryType") and (et is None or et in entry_types_vocab):
            c_rt.ok()
        else:
            c_rt.fail(page, f"entryType {et!r}, expected {rec.get('entryType')!r}")
        is_author = rec["wikiPageKind"] == export_tei.AUTHOR_KIND
        has_person = f"SZDKLA.{page}.person" in structs
        if has_person == is_author:
            c_rt.ok()
        else:
            c_rt.fail(
                page,
                f"person presence {has_person} disagrees with {rec['wikiPageKind']}",
            )
        layer = (publication_layer or export_tei.load_layer)(page)
        for i, pub in enumerate(layer, 1):
            sid = (
                edition_ids[pub["id"]]
                if edition_ids is not None
                else f"SZDKLA.{page}.{i}"
            )
            st = structs.get(sid)
            if st is None:
                continue
            has_container = bool(pub.get("container"))
            has_analytic = st.find(f"{T}analytic") is not None
            if has_analytic == has_container:
                c_rt.ok()
            else:
                c_rt.fail(
                    page,
                    f"{sid}: analytic={has_analytic}, container={has_container}",
                )
            has_author = st.find(f".//{T}author") is not None
            if has_author == is_author:
                c_rt.ok()
            else:
                c_rt.fail(
                    page,
                    f"{sid}: author link={has_author} on {rec['wikiPageKind']}",
                )
    checks.append(c_rt.d)

    c = Check(
        "field-ledger",
        "D1",
        "Every field has a decided place",
        "Every field that occurs in the canonical data is declared as exported, pending for a milestone, or excluded with a reason.",
    )
    coverage = []
    for layer_name, counts in (
        ("page", Counter(k for r in records.values() for k in r)),
        ("publication", _layer_field_counts(records, author=False)),
        ("contribution", _layer_field_counts(records, author=True)),
    ):
        declared = export_tei.FIELDS[layer_name]
        for field, n in sorted(counts.items()):
            spec = declared.get(field)
            if spec is None:
                c.fail(
                    None, f"{layer_name} field {field} ({n} records) is not declared"
                )
                coverage.append(
                    {
                        "field": field,
                        "layer": layer_name,
                        "records": n,
                        "disposition": "undeclared",
                        "target": None,
                        "milestone": None,
                        "reason": None,
                    }
                )
                continue
            if spec[0] == "pending":
                c.fail(
                    None,
                    f"{layer_name} field {field} ({n} records) is still pending ({spec[1]})",
                )
            else:
                c.ok()
            coverage.append(
                {
                    "field": field,
                    "layer": layer_name,
                    "records": n,
                    "disposition": spec[0],
                    "target": spec[1] if spec[0] == "exported" else None,
                    "milestone": spec[1] if spec[0] == "pending" else None,
                    "reason": spec[-1] if spec[0] != "exported" else None,
                }
            )
    checks.append(c.d)

    c = Check(
        "no-print-text",
        "D1",
        "The versioned export holds no print data",
        "The wiki export carries no print record, since the rights to the print volumes are unresolved.",
    )
    printed = doc.findall(f".//{T}bibl[@type='printEntry']")
    c.ok() if not printed else c.fail(None, f"{len(printed)} print records")
    checks.append(c.d)

    if profile is not None:
        checks.append(
            _schema_check(
                "profile-schema",
                "Profile schema admits only the profile",
                "The RELAX NG profile schema follows the export's structure and rejects what TEI admits but the profile does not.",
                profile,
                doc,
            )
        )
    return Checked(
        checks=checks,
        doc=doc,
        coverage=coverage,
        values=values,
        structs=structs,
        seg_pos=seg_pos,
    )


def _mutation_check(
    raw: bytes,
    records: dict[int, dict],
    profile: etree.RelaxNG,
    meta: dict,
    *,
    scope: str = "full corpus",
) -> dict:
    """Each deliberately broken copy of the export must fail at least one check."""
    c = Check(
        "mutation-suite",
        "D1",
        "Wrong documents are rejected",
        "Each of a set of deliberately broken exports fails at least one check of the profile schema and the invariants.",
    )
    results = tei_mutations.run(
        raw,
        records,
        check=lambda doc, recs: (
            check_export(doc, recs, profile=profile, meta=meta).checks
        ),
    )
    for res in results:
        if res["caught"]:
            c.ok()
        else:
            c.fail(
                res.get("page"),
                f"{res['id']} ({res['fault']}) is caught by no check"
                if res["applied"]
                else f"{res['id']} ({res['fault']}) found nothing to mutate",
            )
    summary = "; ".join(
        f"{res['id']}: {', '.join(res['caughtBy']) or 'not caught'}" for res in results
    )
    c.d["note"] = f"scope={scope}; {summary}"
    return c.d


def _szd_check_data(c: Check, export_sha: str) -> None:
    """SZD's check_data.py over the work tree, judged on the Klawiter holding only.

    check_data.py has no scope option and fails on findings in other holdings, so
    it runs over all of data/ and only findings in data/Klawiter/ count here. It
    is loaded by path because the SZD scripts run as plain files.
    """
    if not (SZD_SPLIT / "scripts" / "check_data.py").is_file():
        c.d["status"] = "skipped"
        c.d["note"] = f"No SZD work tree at {SZD_SPLIT}."
        return
    if not SZD_KLA.is_file():
        c.fail(None, "data/Klawiter/SZDKLA.xml is missing from the SZD work tree")
    elif hashlib.sha256(SZD_KLA.read_bytes()).hexdigest() != export_sha:
        c.fail(None, "SZDKLA.xml is a stale copy; it differs from klawiter-all.xml")
    else:
        c.ok()
    spec = importlib.util.spec_from_file_location(
        "szd_check_data", SZD_SPLIT / "scripts" / "check_data.py"
    )
    cd = importlib.util.module_from_spec(spec)
    # its dataclasses resolve their string annotations through sys.modules
    sys.modules[spec.name] = cd
    spec.loader.exec_module(cd)
    report = cd.check(cd.working_tree_files(SZD_SPLIT))
    unexpected = report.unexpected()
    own = [f for f in unexpected if f.file.startswith(SZD_HOLDING)]
    for f in own:
        c.fail(None, f"{f.check}: [{f.context}] {f.detail}")
    if not own:
        c.ok()
    warned = Counter(
        f.check
        for f in report.findings
        if f.file.startswith(SZD_HOLDING) and f.check in cd.WARN
    )
    note = f"warn findings in {SZD_HOLDING}: {dict(warned) or 'none'}"
    other = len(unexpected) - len(own)
    if other:
        note += f"; {other} unexpected findings in other holdings, not counted"
    c.d["note"] = note


def _harness_render(c: Check, export_sha: str) -> None:
    """The latest harness snapshot that rendered szd-klawiter, read from its meta.json.

    snapshot.mjs records per snapshot the pages, the sha256 of each input and the
    outputs that failed to render; build-full.mjs records nothing and is not read.
    """
    if not SNAPSHOTS.is_dir():
        c.d["status"] = "skipped"
        c.d["note"] = f"No harness snapshots at {SNAPSHOTS}."
        return
    runs = []
    for meta_file in SNAPSHOTS.glob("*/meta.json"):
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        entry = next(
            (p for p in meta.get("pages", []) if p.get("name") == HARNESS_PAGE), None
        )
        if entry is not None:
            runs.append((meta.get("created", ""), meta_file.parent, meta, entry))
    if not runs:
        c.d["status"] = "open"
        c.d["note"] = (
            f"No snapshot under {SNAPSHOTS} has rendered {HARNESS_PAGE} yet; "
            f"run node snapshot.mjs --only {HARNESS_PAGE} in local-test-build."
        )
        return
    created, folder, meta, entry = max(runs, key=lambda r: r[0])
    c.d["note"] = f"Snapshot {folder.name} of {created}, gams-www {meta.get('head')}."
    if meta.get("inputs", {}).get(HARNESS_PAGE) != export_sha:
        c.fail(
            None, "rendered from a copy of SZDKLA.xml that is not the current export"
        )
    else:
        c.ok()
    for mode in entry.get("modes") or [""]:
        for locale in entry.get("locales") or ["de", "en"]:
            name = (
                HARNESS_PAGE
                + (f".{mode}" if mode else "")
                + (".en" if locale == "en" else "")
                + ".html"
            )
            if name in meta.get("failed", []):
                c.fail(None, f"{name} failed to render")
            elif not (folder / name).is_file():
                c.fail(None, f"{name} is missing from the snapshot")
            else:
                c.ok()


def run(full_mutations: bool = False) -> dict:
    data = export_tei.load_dataset()
    records = {r["sourcePageId"]: r for r in export_tei.exported_pages(data)}
    raw = export_tei.serialize(export_tei.build())
    OUT_XML.parent.mkdir(parents=True, exist_ok=True)
    OUT_XML.write_bytes(raw)
    profile = _profile()
    checked = check_export(
        raw,
        records,
        profile=profile,
        tei_all=_tei_all(),
        rebuilt=export_tei.serialize(export_tei.build()),
        meta=data["_meta"],
        edition_ids=export_tei.load_edition_ids(),
    )
    if checked.doc is None:
        return {"checks": checked.checks}
    checks = checked.checks
    # tei_all runs once, on the real export; the mutants meet the profile schema and the invariants.
    # By default mutations run on the representative multi-page sample so acceptance finishes in seconds;
    # --full-mutations runs every mutant against the full 28 MB export.
    if full_mutations:
        mut_raw, mut_records = raw, records
        mut_scope = f"full corpus ({len(records)} pages)"
    else:
        sample_pages = [p for p in MUTATION_PAGES if p in records]
        mut_raw = export_tei.serialize(export_tei.build(sample_pages))
        mut_records = {p: records[p] for p in sample_pages}
        mut_scope = f"representative sample ({len(sample_pages)} pages)"
    checks.append(
        _mutation_check(mut_raw, mut_records, profile, data["_meta"], scope=mut_scope)
    )
    d3 = {"szd-check-data": _szd_check_data, "harness-render": _harness_render}
    export_sha = hashlib.sha256(raw).hexdigest()
    for cid, ms, title, proves in OPEN_CHECKS:
        k = Check(cid, ms, title, proves)
        if cid in d3:
            d3[cid](k, export_sha)
        else:
            k.d["status"] = "open"
        checks.append(k.d)

    doc, values, structs, seg_pos = (
        checked.doc,
        checked.values,
        checked.structs,
        checked.seg_pos,
    )
    without = {
        k: v
        for k, v in values.items()
        if k not in ("total", "withPassage", "withMetaSource", "textDiffers", "byRange")
    }
    return {
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "generatedBy": "pipeline/acceptance.py",
        "commit": _commit(),
        "dataset": {
            "version": str(data["_meta"].get("version")),
            "pages": len(records),
            "publications": len(structs),
        },
        "program": _program(checks),
        "checks": checks,
        "coverage": checked.coverage,
        "values": {
            "total": values["total"],
            "withPassage": values["withPassage"],
            "byRange": values["byRange"],
            "withMetaSource": values["withMetaSource"],
            "withoutSource": without,
            "textDiffers": values["textDiffers"],
        },
        "samples": [
            _sample(doc, records[p], why, seg_pos)
            for p, why in SAMPLES.items()
            if p in records
        ],
        "acceptance": _acceptance(records),
    }


def _acceptance(records: dict) -> list[dict]:
    answers = (
        json.loads(DECISIONS.read_text(encoding="utf-8")) if DECISIONS.is_file() else {}
    )
    n = str(_unclassified(records))
    out = []
    for item in ACCEPTANCE:
        answer = answers.get(item["id"])
        out.append(
            {
                **item,
                "why": item["why"].replace("__N__", n),
                "state": "open"
                if answer is None
                else ("accepted" if answer["answer"] == "yes" else "rejected"),
                "answer": answer,
            }
        )
    return out


def _unclassified(records: dict) -> int:
    """Pages of another kind than edition page for which the publication layer holds publications."""
    return sum(
        1
        for p, r in records.items()
        if r["wikiPageKind"] != export_tei.PUBLICATION_KIND and export_tei.load_layer(p)
    )


def _layer_field_counts(records: dict, author: bool) -> Counter:
    """Field counts of the layer's publications, of author pages or of all others."""
    n = Counter()
    for page, rec in records.items():
        if (rec["wikiPageKind"] == "author-page") == author:
            for pub in export_tei.load_layer(page):
                n.update(pub.keys())
    return n


def _program(checks: list[dict]) -> list[dict]:
    out = []
    for m in PROGRAM:
        own = [c for c in checks if c["milestone"] == m["id"]]
        ran = [c for c in own if c["status"] in ("pass", "fail")]
        if own and all(c["status"] == "pass" for c in own):
            state = "done"
        elif ran:
            state = "in-progress"
        else:
            state = "open"
        out.append({**m, "state": state})
    return out


def _sample(doc, rec: dict, why: str, seg_pos: dict) -> dict:
    """A sample page as the TEI states it: values read back from the export, not from the data."""
    page = rec["sourcePageId"]
    rels = doc.iterfind(
        f".//{T}relation[@name='describes'][@active='#src-wiki-{page}']"
    )
    producer = {"#app-rules": "regex", "#app-llm": "llm", "#app-derivation": "derived"}
    field_of = {
        "title": "title",
        "persName": "person",
        "orgName": "organization",
        "pubPlace": "place",
        "publisher": "publisher",
        "date": "date",
        "textLang": "language",
        "measure": "extent",
        "edition": "edition",
        "author": "author link",
        "note": "note",
        "ref": "online",
        "bibl": "constituent",
    }
    text = rec.get("fullBibliographicEntry") or ""
    pubs, frags = [], []
    source = doc.find(f".//{T}bibl[@{XML_ID}='src-wiki-{page}']")
    for rel in rels:
        # A biblStruct, or the person of an author page.
        struct = doc.find(f".//*[@{XML_ID}='{rel.get('passive')[1:]}']")
        vals = []
        for el in struct.iter():
            if el.get("resp") is None:
                continue
            tag = etree.QName(el).localname
            if tag == "title":
                field = {"s": "series", "a": "title", "m": "title"}.get(
                    el.get("level"), "container"
                )
            elif tag == "biblScope":
                field = {"volume": "series volume"}.get(el.get("unit"), el.get("unit"))
            else:
                field = field_of.get(tag, tag)
            src, span, gap = el.get("source"), None, None
            m = RANGE.fullmatch(src or "")
            if m:
                span = [int(m.group(2)), int(m.group(2)) + int(m.group(3))]
            elif src and src[1:] in seg_pos:
                span = list(seg_pos[src[1:]][:2])
            elif src and src.endswith("-title"):
                gap = "page-title"
            elif src and "-cat" in src:
                gap = "category-markup"
            else:
                gap = "not-located"
            vals.append(
                {
                    "field": field,
                    "value": el.text or "",
                    "producer": producer.get(el.get("resp"), "regex"),
                    "state": el.get("ana", "#not-reviewed")[1:],
                    "span": span,
                    "gap": gap,
                    "textDiffers": bool(span)
                    and text[span[0] : span[1]] != (el.text or ""),
                }
            )
        pubs.append(
            {
                "id": struct.get(XML_ID),
                "state": struct.get("ana", "#not-reviewed")[1:],
                "values": vals,
            }
        )
        frags.append(struct)
    if not pubs:
        pubs = _layer_preview(page)
    frags.append(source)
    tei = "\n".join(
        _dedent(etree.tostring(f, encoding="unicode", with_tail=False)) for f in frags
    )
    return {
        "page": page,
        "title": rec.get("title", ""),
        "kind": rec["wikiPageKind"],
        "why": why,
        "entry": text,
        "publications": pubs,
        "tei": tei,
    }


def _layer_preview(page: int) -> list[dict]:
    """What the publication layer reads from a page the export leaves out (decision E8)."""
    out = []
    for pub in export_tei.load_layer(page):
        prov, spans = pub.get("provenance") or {}, pub.get("valueSpans") or {}
        vals = []
        for field, label in (
            ("title", "title"),
            ("credits", "person"),
            ("places", "place"),
            ("publisher", "publisher"),
            ("yearRaw", "date"),
            ("extent", "extent"),
        ):
            for ev in spans.get(field, []):
                if field in ("credits", "extent") and ev.get("part") not in (
                    "name",
                    "raw",
                ):
                    continue
                located = isinstance(ev.get("textStart"), int)
                vals.append(
                    {
                        "field": label,
                        "value": ev.get("value", ""),
                        "producer": prov.get(field, "regex"),
                        "state": "not-reviewed",
                        "span": [ev["textStart"], ev["textEnd"]] if located else None,
                        "gap": None if located else ev.get("gap", "not-located"),
                        "textDiffers": False,
                    }
                )
        out.append(
            {
                "id": pub["id"],
                "state": pub.get("reviewStatus", "proposed"),
                "exported": False,
                "values": vals,
            }
        )
    return out


def _dedent(xml: str) -> str:
    """Strip the namespace declaration and the export's indentation level of a fragment."""
    xml = xml.replace(' xmlns="http://www.tei-c.org/ns/1.0"', "")
    lines = xml.split("\n")
    pads = [len(ln) - len(ln.lstrip(" ")) for ln in lines[1:] if ln.strip()]
    cut = max(min(pads) - 2, 0) if pads else 0
    return "\n".join(
        [lines[0]] + [ln[cut:] if ln[:cut].strip() == "" else ln for ln in lines[1:]]
    )


def _commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--full-mutations",
        action="store_true",
        help="Run the mutation suite against the full export instead of the representative sample.",
    )
    args = parser.parse_args(argv)
    report = run(full_mutations=args.full_mutations)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    failed = [c["id"] for c in report["checks"] if c["status"] == "fail"]
    ran = [c for c in report["checks"] if c["status"] in ("pass", "fail")]
    print(
        f"wrote {REPORT.relative_to(ROOT)}: {len(ran) - len(failed)} of {len(ran)} checks pass"
        + (f"; failing: {', '.join(failed)}" if failed else "")
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
