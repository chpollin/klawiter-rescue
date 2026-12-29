"""Export the wiki as TEI for Stefan Zweig Digital, the delivery format.

Regime: script pipeline. The canonical data stay the frontend dataset and its
gates; this script projects them into the TEI profile of
`knowledge/tei-profile.md` and is rebuilt from them, never edited.

Data flow: `docs/data/klawiter.json` (one record per wiki page, values with
their passage offsets, producer class and review state), the publication
layer `docs/data/publications/<page>.json` (one entry per publication a
page describes) and, where present on this computer, the proposed print-wiki
concordance under `data/print/` go into one TEI document:

- `text/body/listBibl`: one `biblStruct` per publication the publication
  layer reads from a page, whatever its page kind; an edition page without a
  layer gives one from its flat record, a page of another kind none. On an
  author page each publication is a contribution of the page's person: its
  title stands in `analytic` with an `author` pointing to the person, and
  the publication it stands in (the layer's container) is its `monogr`; a
  contribution without a container is a monograph whose `monogr` names the
  person as author (operator decisions E8 and E3 of 2026-10-30).
- `standOff/listPerson`: the person of every author page, named by its page
  title. Its flat record aggregates the page and gives no contribution.
- `standOff/listBibl[@type='sources']`: Klawiter's entry of every page with
  its text unaltered and one `seg` per passage a value points to. The entries
  stand outside the header, so that the header's first title stays the title
  of the object (the Dublin Core mapping of GAMS reads it).
- `standOff/respons`: who proposed, confirmed or assigned each authority link in `@ref`.
- `standOff/listRelation`: which source describes which publication or person, and the
  proposed identities of print records with wiki pages.

Every value carries `@resp` (its producer), `@ana` (its statement state) and,
where its passage is located, `@source`. A passage crossing another one
cannot nest and is addressed by a `string-range()` pointer into the entry.
Which field reaches which element, which waits for a later milestone and
which is left out on purpose is declared in FIELDS; `pipeline/acceptance.py`
checks the export against the canonical data independently of this module.

Usage:
    python -m uv run python pipeline/export_tei.py                 # every page
    python -m uv run python pipeline/export_tei.py --pages 212 3   # a sample
    python -m uv run python pipeline/export_tei.py --pages 212 --with-print

Without `--with-print` the output holds wiki data only. With it, print records
join as identifiers and proposed claims, never with print text, and the file
is written under `data/print/` because the rights to the print volumes are
unresolved (`CLAUDE.md`, Print Strand).
"""

from __future__ import annotations

import argparse
import functools
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path

from lib.publications import (
    cited_container,
    container_town,
    numbering_units,
    only_refers,
    record_credits,
    record_series,
    stated_date,
    two_series,
)

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "docs" / "data" / "klawiter.json"
PUBLICATIONS = ROOT / "docs" / "data" / "publications"
RECONCILIATION = ROOT / "docs" / "data" / "reconciliation.json"
EDITION_IDS = ROOT / "data" / "provenance" / "szd-edition-ids.json"
LOCATION_DECISIONS = ROOT / "data" / "reconciliation" / "location-decisions.json"
AGENT_DECISIONS = ROOT / "data" / "reconciliation" / "agent-decisions.json"
WORK_DECISIONS = ROOT / "data" / "reconciliation" / "work-decisions.json"
LINK_RULE_DECISIONS = ROOT / "data" / "reconciliation" / "link-rule-decisions.json"
# The person the operator assigned to the translator of page 212.
OPERATOR_AUTHORITY = ROOT / "data" / "provenance" / "szd-pilot-edition-ids.json"
CONCORDANCE = ROOT / "data" / "print" / "derived" / "claims" / "concordance.jsonl"
OUT_PUBLIC = ROOT / "data" / "output" / "tei"
OUT_LOCAL = ROOT / "data" / "print" / "derived" / "tei"

WIKIDATA_URI = "http://www.wikidata.org/entity/"
SZD_WORK_URI = "https://gams.uni-graz.at/o:szd.werkindex#"
EDITION_ID_PATTERN = re.compile(r"^SZDKLA\.\d+\.\d+$")

TEI_NS = "http://www.tei-c.org/ns/1.0"
XML_NS = "http://www.w3.org/XML/1998/namespace"
XML_ID = f"{{{XML_NS}}}id"
ET.register_namespace("", TEI_NS)

# Producer classes of the dataset to the declared applications.
PRODUCER_APP = {
    "regex": "app-rules",
    "llm": "app-llm",
    "derived": "app-derivation",
    "editor": "app-editor",
}
# The page kind whose flat record is one publication where the layer reads none.
PUBLICATION_KIND = "edition-page"
# The page kind that becomes a person with contributions instead of publications.
AUTHOR_KIND = "author-page"
CITATION_PRODUCER = "regex"
VALID_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")


def _is_valid_date(val: object) -> bool:
    return bool(val is not None and VALID_DATE.fullmatch(str(val)))


def _pop_span(
    spans: list[dict],
    used: set[int],
    *,
    part: str | None = None,
    value: str | None = None,
) -> list[dict]:
    """Return the first unused span matching `part` and `value`, marking it used."""
    for idx, s in enumerate(spans):
        if idx in used:
            continue
        if part is not None and s.get("part") != part:
            continue
        if value is not None and s.get("value") != value:
            continue
        used.add(idx)
        return [s]
    return []


# Every field of a page record, of a publication and of a contribution (a
# publication of the layer on an author page), with its place in the export:
# ("exported", target), ("pending", milestone, reason) or ("excluded", reason). The acceptance report shows this ledger, and a field
# missing here fails it, so that a new field cannot vanish unnoticed.
FIELDS: dict[str, dict[str, tuple[str, ...]]] = {
    "page": {
        "title": ("exported", "monogr/title; person/persName on an author page"),
        "year": ("exported", "imprint/date"),
        "publisher": ("exported", "imprint/publisher"),
        "location": ("exported", "imprint/pubPlace"),
        "language": ("exported", "monogr/textLang"),
        "languageCode": ("exported", "monogr/textLang/@mainLang"),
        "pageCount": ("exported", "monogr/extent/measure"),
        "translator": ("exported", "monogr/respStmt"),
        "categories": ("exported", "source bibl, note of categories"),
        "fullBibliographicEntry": ("exported", "source bibl/quote"),
        "revisionDates": ("exported", "source bibl, idno of the revision"),
        "sourcePageId": ("exported", "source bibl, idno of the page"),
        "wikiPageKind": ("exported", "source bibl/@subtype"),
        "wikiPageKindEvidence": (
            "exported",
            "@source of an author page's author link, the category that names it",
        ),
        "printAddressCitations": ("exported", "source bibl, note of print citations"),
        "@id": ("exported", "biblStruct/@corresp"),
        "review": ("exported", "@ana of each value"),
        "fieldEvidence": ("exported", "@source of each value"),
        "_provenance": ("exported", "@resp of each value"),
        "originalTitle": (
            "exported",
            "source bibl/relatedItem[@type='original']/bibl/title",
        ),
        "contentItems": (
            "exported",
            "biblStruct/relatedItem[@type='constituent']/bibl on flat edition records",
        ),
        "seeAlso": (
            "exported",
            "standOff/listRelation/relation[@name='seeAlso'] or source bibl/note[@type='seeAlso']",
        ),
        "reprints": (
            "exported",
            "source bibl/relatedItem[@type='reprint']/bibl",
        ),
        "translations": (
            "excluded",
            "superseded 100% by translationStatements",
        ),
        "translationStatements": (
            "exported",
            "source bibl/relatedItem[@type='translation']/biblStruct",
        ),
        "reviewFlags": (
            "exported",
            "source bibl/note[@type='reviewFlag']",
        ),
        "publicationReviewFlags": (
            "excluded",
            "page-level aggregate of publication.reviewFlags",
        ),
        "entryType": (
            "exported",
            "source bibl/note[@type='entryType']",
        ),
        "ruleGaps": (
            "excluded",
            "a record of where the rules found nothing, not a statement of the source",
        ),
        "@type": ("excluded", "JSON-LD class, replaced by the TEI element"),
        "pageNamespace": ("excluded", "only main-namespace pages are exported"),
        "sourceTextId": (
            "excluded",
            "database key of the dump; page and revision identify the text",
        ),
        "sourceBlobId": ("excluded", "database key of the dump"),
        "sourceRevision": ("excluded", "database key of the dump"),
        "mainCategory": ("excluded", "derived from the categories, which are exported"),
        "timePeriod": ("excluded", "derived from the year"),
        "allYears": ("excluded", "aggregate of the publications' years"),
        "allLocations": ("excluded", "aggregate of the publications' places"),
        "publicationCount": ("excluded", "the number of biblStruct elements"),
        "publicationYears": ("excluded", "aggregate of the publications' years"),
        "publicationPlaces": ("excluded", "aggregate of the publications' places"),
        "publicationLanguages": (
            "excluded",
            "aggregate of the publications' languages",
        ),
        "pageKind": (
            "excluded",
            "the publication layer's kind; wikiPageKind is exported",
        ),
        "wikiPageKindRule": (
            "excluded",
            "rule that set the page kind, part of the pipeline record",
        ),
    },
    "publication": {
        "id": ("exported", "biblStruct/@corresp"),
        "title": ("exported", "monogr/title"),
        "year": ("exported", "imprint/date/@when"),
        "yearRaw": ("exported", "imprint/date"),
        "publisher": ("exported", "imprint/publisher"),
        "places": ("exported", "imprint/pubPlace"),
        "language": ("exported", "monogr/textLang"),
        "languageCode": ("exported", "monogr/textLang/@mainLang"),
        "extent": ("exported", "monogr/extent/measure"),
        "credits": ("exported", "monogr/respStmt"),
        "editionStatement": ("exported", "monogr/edition"),
        "series": ("exported", "series/title"),
        "seriesVolume": ("exported", "series/biblScope"),
        "reviewStatus": ("exported", "biblStruct/@ana"),
        "provenance": ("exported", "@resp of each value"),
        "valueSpans": ("exported", "@source of each value"),
        "sourceSlice": (
            "excluded",
            "the publication's passage; its values point into it",
        ),
        "imprint": (
            "excluded",
            "the imprint phrase, exported as its publisher and places",
        ),
        "contributions": (
            "exported",
            "biblStruct/relatedItem[@type='constituent']/bibl",
        ),
        "container": (
            "exported",
            "monogr/title, imprint/pubPlace and monogr/biblScope of the publication it stands in",
        ),
        "imprints": (
            "exported",
            "monogr/imprint (one per co-publisher/place pair)",
        ),
        "note": ("exported", "biblStruct/note[@type='editorial']"),
        "online": ("exported", "biblStruct/ref[@type='online']"),
        "editionId": (
            "excluded",
            "provisional 1:1 mirror of id, grouping zero publications across pages",
        ),
        "seriesGloss": ("exported", "series/title[@level='s'][@type='gloss']"),
        "reviewFlags": ("exported", "biblStruct/note[@type='reviewFlag']"),
        "reviewDecision": (
            "excluded",
            "internal automated LLM triage metadata; reviewStatus carries @ana",
        ),
        "reviewProducer": (
            "excluded",
            "internal automated LLM triage metadata; reviewStatus carries @ana",
        ),
    },
}
# A contribution is a publication of the layer read from an author page; it
# shares the publication's fields, and its container becomes its monogr.
FIELDS["contribution"] = {
    **FIELDS["publication"],
    "title": ("exported", "analytic/title, or monogr/title without a container"),
    "credits": ("exported", "respStmt of analytic, or of monogr without a container"),
    "language": ("exported", "textLang of analytic, or of monogr without a container"),
    "languageCode": (
        "exported",
        "textLang/@mainLang of analytic, or of monogr without a container",
    ),
    "container": (
        "exported",
        "monogr/title, imprint/pubPlace and monogr/biblScope of the publication "
        "the contribution stands in",
    ),
}


def _t(tag: str) -> str:
    return f"{{{TEI_NS}}}{tag}"


def _el(
    parent: ET.Element, tag: str, text: str | None = None, **attrs: str
) -> ET.Element:
    """A TEI child with attributes; `xml_id` and `xml_lang` become xml:id and xml:lang."""
    node = ET.SubElement(parent, _t(tag))
    for key, value in attrs.items():
        if key == "xml_id":
            node.set(XML_ID, value)
        elif key == "xml_lang":
            node.set(f"{{{XML_NS}}}lang", value)
        else:
            node.set(key, value)
    if text is not None:
        node.text = text
    return node


def load_dataset() -> dict:
    if not DATASET.is_file():
        sys.exit(f"{DATASET} is missing; run the production pipeline first")
    return json.loads(DATASET.read_text(encoding="utf-8"))


def exported_pages(data: dict) -> list[dict]:
    """The main-namespace pages with a page kind, the wiki's content pages."""
    return [
        e for e in data["entries"] if e["pageNamespace"] == 0 and e.get("wikiPageKind")
    ]


def load_layer(page: int) -> list[dict]:
    path = PUBLICATIONS / f"{page}.json"
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["publications"]


@functools.lru_cache(maxsize=4)
def load_edition_ids(path: Path = EDITION_IDS) -> dict[str, str]:
    """Load and validate the frozen @corresp -> SZDKLA.<page>.<n> register."""
    if not path.is_file():
        raise FileNotFoundError(f"edition ID register is missing: {path}")
    doc = json.loads(path.read_text(encoding="utf-8"))
    editions = doc.get("editions")
    if not isinstance(editions, dict) or not editions:
        raise ValueError(f"edition ID register has no 'editions' mapping: {path}")
    if "count" in doc and doc["count"] != len(editions):
        raise ValueError(f"edition ID register count {doc['count']} != {len(editions)}")
    seen: set[str] = set()
    for corresp, eid in editions.items():
        if not isinstance(eid, str) or not EDITION_ID_PATTERN.fullmatch(eid):
            raise ValueError(f"invalid edition ID {eid!r} for {corresp!r}")
        if eid in seen:
            raise ValueError(f"duplicate edition ID {eid!r} in {path}")
        seen.add(eid)
    return editions


def _has_unresolved(decision: dict) -> bool:
    current: dict | None = decision
    while current:
        if current.get("action") == "unresolved":
            return True
        current = current.get("supersedes")
    return False


@functools.lru_cache(maxsize=4)
def load_authority_refs(
    location_path: Path = LOCATION_DECISIONS,
    agent_path: Path = AGENT_DECISIONS,
    work_path: Path = WORK_DECISIONS,
    operator_path: Path = OPERATOR_AUTHORITY,
    rule_path: Path = LINK_RULE_DECISIONS,
) -> dict[str, dict]:
    """Authority URIs from reconciliation decisions, and which of them the rule confirms."""
    locations: dict[str, str] = {}
    if location_path.is_file():
        doc = json.loads(location_path.read_text(encoding="utf-8"))
        for dec in doc.get("decisions") or []:
            if (
                dec.get("action") in ("confirm", "correct")
                and dec.get("qid")
                and not _has_unresolved(dec)
            ):
                locations[dec["subject"]] = f"{WIKIDATA_URI}{dec['qid']}"

    publishers: dict[str, str] = {}
    persons: dict[str, str] = {}
    if agent_path.is_file():
        doc = json.loads(agent_path.read_text(encoding="utf-8"))
        for dec in doc.get("decisions") or []:
            if (
                dec.get("action") == "confirm"
                and dec.get("qid")
                and not _has_unresolved(dec)
            ):
                uri = f"{WIKIDATA_URI}{dec['qid']}"
                if dec.get("entityType") == "publisher":
                    publishers[dec["subject"]] = uri
                elif dec.get("entityType") == "person":
                    persons[dec["subject"]] = uri

    works: dict[int, str] = {}
    if work_path.is_file():
        doc = json.loads(work_path.read_text(encoding="utf-8"))
        for dec in doc.get("decisions") or []:
            if (
                dec.get("action") == "confirm"
                and dec.get("szdId")
                and not _has_unresolved(dec)
            ):
                subject_id = str(dec.get("subjectId", ""))
                if subject_id.startswith("klawiter:work/"):
                    pid = int(subject_id.removeprefix("klawiter:work/"))
                    works[pid] = f"{SZD_WORK_URI}{dec['szdId']}"

    operator: dict[tuple[int, str], str] = {}
    if operator_path.is_file():
        doc = json.loads(operator_path.read_text(encoding="utf-8"))
        link = doc.get("translatorAuthority") or {}
        if link.get("decision") == "confirmed-by-operator":
            page = int(link["record"].removeprefix("klawiter:entry/"))
            operator[page, link["literal"]] = link["ref"]

    confirmed: set[tuple[str, str, str]] = set()
    if rule_path.is_file():
        doc = json.loads(rule_path.read_text(encoding="utf-8"))
        confirmed = {
            (dec["element"], dec["value"], f"{WIKIDATA_URI}{dec['qid']}")
            for dec in doc["decisions"]
            if dec["decision"] == "confirmed-by-rule"
        }

    return {
        "confirmed": confirmed,
        "locations": locations,
        "publishers": publishers,
        "persons": persons,
        "works": works,
        "operator": operator,
    }


def _authority_ref(
    tag: str,
    text: str,
    state: str,
    auth: Mapping[str, Mapping],
    page: int | None = None,
) -> str | None:
    """The authority URI of a value; what the operator assigned precedes a proposal."""
    if tag == "pubPlace":
        return auth["locations"].get(text) if state != "contested" else None
    if tag == "publisher":
        return auth["publishers"].get(text)
    if tag == "persName":
        assigned = auth.get("operator", {}).get((page, text))
        return assigned or auth["persons"].get(text)
    return None


@functools.lru_cache(maxsize=4)
def load_contested_claims(
    path: Path = RECONCILIATION,
) -> dict[tuple[int, str], set[str]]:
    """Open reconciliation claims indexed by (sourcePageId, flatField) -> subject values."""
    if not path.is_file():
        return {}
    doc = json.loads(path.read_text(encoding="utf-8"))
    by_page: dict[tuple[int, str], set[str]] = {}
    for claim in doc.get("contestedClaims") or []:
        if claim.get("decisionStatus") != "open":
            continue
        field = claim.get("entityType")
        if field not in ("location", "publisher", "translator"):
            continue
        subject_name = (claim.get("subject") or {}).get("name")
        for ev in claim.get("sourceEvidence") or []:
            pid = ev.get("sourcePageId")
            if pid is None:
                continue
            vals = by_page.setdefault((int(pid), field), set())
            if subject_name:
                vals.add(subject_name)
            if ev.get("sourceValue"):
                vals.add(ev["sourceValue"])
    return by_page


def matches_place_reading(layer_value: str, target_value: str) -> bool:
    """True when layer_value equals target_value or carries it as a comma component
    ('Tyresö, Sweden' matches claim/flat reading 'Tyresö', exports.md Finding 3)."""
    if not layer_value or not target_value:
        return False
    if layer_value == target_value:
        return True
    parts = [part.strip() for part in layer_value.split(",")]
    return target_value in parts


def field_states(rec: dict) -> dict[str, str]:
    return ((rec.get("review") or {}).get("fieldStates")) or {}


def _load_claims(pages: set[int]) -> dict[int, list[dict]]:
    """Proposed print-wiki claims per wiki page, read from the local print strand."""
    if not CONCORDANCE.is_file():
        sys.exit(f"{CONCORDANCE} is missing; --with-print needs the local print strand")
    found: dict[int, list[dict]] = {}
    with CONCORDANCE.open(encoding="utf-8") as fh:
        for line in fh:
            claim = json.loads(line)
            page = (claim.get("evidence") or {}).get("wiki_page")
            if page in pages and claim.get("predicate") == "samePublicationAs":
                found.setdefault(page, []).append(claim)
    return found


def _application(
    app_info: ET.Element, ident: str, version: str, xml_id: str, desc: str
) -> None:
    app = _el(app_info, "application", ident=ident, version=version, xml_id=xml_id)
    _el(app, "desc", desc)


def _header(tei: ET.Element, meta: dict) -> None:
    """The header after the Stefan Zweig Digital pattern."""
    header = ET.Element(_t("teiHeader"))
    tei.insert(0, header)
    file_desc = _el(header, "fileDesc")
    title_stmt = _el(file_desc, "titleStmt")
    _el(
        title_stmt,
        "title",
        "Klawiter-Bibliographie Stefan Zweig digital",
        xml_lang="de",
    )
    _el(
        title_stmt, "title", "Klawiter Bibliography Stefan Zweig digital", xml_lang="en"
    )
    pub = _el(file_desc, "publicationStmt")
    publisher = _el(pub, "publisher")
    _el(
        publisher,
        "orgName",
        "Literaturarchiv Salzburg",
        corresp="https://www.uni-salzburg.at/index.php?id=72",
        ref="https://d-nb.info/gnd/1047605287",
    )
    availability = _el(pub, "availability")
    _el(
        availability,
        "licence",
        "Creative Commons BY 4.0",
        target="https://creativecommons.org/licenses/by/4.0",
    )
    _el(pub, "idno", "o:szd.klawiter", type="PID")
    # The wiki is the source of the file; the compiler belongs to it, not to the file.
    source = _el(_el(file_desc, "sourceDesc"), "bibl", type="wiki")
    _el(source, "title", "Stefan Zweig Bibliography")
    _el(source, "editor", "Randolph J. Klawiter", role="compiler")
    dump = meta.get("sourceDump") or {}
    _el(source, "idno", dump.get("sha256", ""), type="sha256")
    _el(source, "note", f"Database dump of the wiki, {dump.get('file', '')}")

    encoding = _el(header, "encodingDesc")
    app_info = _el(encoding, "appInfo")
    version = str(meta.get("version", "0"))
    _application(
        app_info,
        "klawiter-rules",
        version,
        "app-rules",
        "Parser rules of the Klawiter pipeline reading a value from its passage",
    )
    _application(
        app_info,
        "klawiter-derivation",
        version,
        "app-derivation",
        "Rules of the Klawiter pipeline computing a value from another value",
    )
    _application(
        app_info,
        "klawiter-concordance",
        version,
        "app-concordance",
        "Rules of the print strand proposing that a print record and a wiki page "
        "describe one publication",
    )
    llm = meta.get("llmEnrichment") or {}
    frozen = llm.get("frozenAt", "")
    # @version takes a version number; the date the cache was frozen stands in for it.
    _application(
        app_info,
        llm.get("model", "llm"),
        frozen[:10].replace("-", ".") or "0",
        "app-llm",
        f"Language model filling gaps the rules left, read from a cache frozen at "
        f"{frozen}, prompt sha256 {llm.get('promptSha256', '')}",
    )
    # Links to Wikidata and to the work index come from recorded decisions of LLM agents,
    # not from the model that filled gaps, so they name a producer of their own.
    _application(
        app_info,
        "klawiter-agents",
        version,
        "app-agents",
        "LLM agents proposing links to Wikidata and to the work index of Stefan Zweig "
        "Digital, recorded in data/reconciliation",
    )
    if meta.get("linkRule"):
        _application(
            app_info,
            "klawiter-link-rule",
            version,
            "app-link-rule",
            "Rule confirming a proposed link to Wikidata by its name, its kind and the "
            "absence of a plausible namesake (pipeline/link_rule.py). It decides every "
            "link alike, and no person has checked the single links",
        )
    if meta.get("reviewedCase"):
        _application(
            app_info,
            "klawiter-editor",
            version,
            "app-editor",
            "Local human editorial review",
        )
    taxonomy = _el(_el(encoding, "classDecl"), "taxonomy", xml_id="state")
    for ident, gloss in (
        (
            "not-reviewed",
            "read or proposed by a rule or model, not reviewed by a person",
        ),
        (
            "proposed",
            "a proposal that no person and no exact rule has decided",
        ),
        ("confirmed", "confirmed by a person or an exact deterministic rule"),
        ("contested", "an open statement with competing interpretations"),
    ):
        _el(_el(taxonomy, "category", xml_id=ident), "catDesc", gloss)
    prefixes = _el(encoding, "listPrefixDef")
    # The record identifiers of the canonical data, `klawiter:entry/212`, resolve here.
    _el(
        prefixes,
        "prefixDef",
        ident="klawiter",
        matchPattern="(.+)",
        replacementPattern="https://chpollin.github.io/klawiter-rescue/vocab/$1",
    )


class Source:
    """Klawiter's entry of one page and the passages its exported values point to.

    Values register their passages while the publications are built and get
    a placeholder `@start:end`; the entry is written afterwards, so that only
    passages a value points to become a `seg`, and every `seg` is pointed to.
    """

    def __init__(self, rec: dict) -> None:
        self.rec = rec
        self.page = rec["sourcePageId"]
        self.sid = f"src-wiki-{self.page}"
        self.text = rec.get("fullBibliographicEntry") or ""
        self.categories = rec.get("categories") or []
        self.spans: set[tuple[int, int]] = set()

    def pointer(self, evidence: list[dict], value: str) -> str | None:
        """The @source of a value from its evidence; None when no passage is located."""
        for ev in evidence:
            start, end = ev.get("textStart"), ev.get("textEnd")
            if (
                isinstance(start, int)
                and isinstance(end, int)
                and 0 <= start < end <= len(self.text)
            ):
                self.spans.add((start, end))
                return f"@{start}:{end}"
            gap = ev.get("gap")
            if gap == "page-title":
                return f"#{self.sid}-title"
            if gap == "category-markup" and self.categories:
                return f"#{self.sid}-cat{self._category(value)}"
        return None

    def _category(self, value: str) -> int:
        """The category the value was read from: the first that names it, else the first."""
        low = value.lower()
        for i, cat in enumerate(self.categories, 1):
            if low and low in cat.lower():
                return i
        return 1

    def write(
        self,
        sources: ET.Element,
        see_also_unresolved: list[tuple[str, list[dict]]] | None = None,
        authority_refs: Mapping[str, Mapping] | None = None,
    ) -> dict[str, str]:
        """Write the entry; returns each placeholder's final pointer."""
        rec = self.rec
        states = field_states(rec)
        evid = rec.get("fieldEvidence") or {}
        bibl = _el(
            sources,
            "bibl",
            type="wikiPage",
            subtype=rec["wikiPageKind"],
            xml_id=self.sid,
        )
        _el(bibl, "title", rec.get("title", ""), xml_id=f"{self.sid}-title")
        _el(bibl, "idno", str(self.page), type="pageId")
        revision = (rec.get("revisionDates") or {}).get("lastRevisionId")
        if revision is not None:
            _el(bibl, "idno", str(revision), type="revision")
        if rec.get("entryType"):
            _el(bibl, "note", rec["entryType"], type="entryType")
        if self.categories:
            cats = _el(bibl, "note", type="categories")
            for i, cat in enumerate(self.categories, 1):
                _el(cats, "seg", cat, xml_id=f"{self.sid}-cat{i}")

        # Register all source-level passages before writing the entry text.
        citations = rec.get("printAddressCitations") or []
        cite_ev = evid.get("printAddressCitations") or []
        cite_ptrs = [
            self.pointer([ev], c.get("printAddress", "")) if i < len(cite_ev) else None
            for i, (c, ev) in enumerate(zip(citations, cite_ev + [{}] * len(citations)))
        ]
        orig_title = rec.get("originalTitle") or ""
        orig_ptr = (
            self.pointer(evid.get("originalTitle") or [], orig_title)
            if orig_title
            else None
        )
        reprints = rec.get("reprints") or []
        reprint_ev = evid.get("reprints") or []
        reprint_ptrs = [
            self.pointer([reprint_ev[i]], item) if i < len(reprint_ev) else None
            for i, item in enumerate(reprints)
        ]
        sa_unresolved = see_also_unresolved or []
        sa_ptrs = [self.pointer(ev, title) for title, ev in sa_unresolved]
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
        ts_items = [
            ts
            for ts in (rec.get("translationStatements") or [])
            if any(ts.get(k) for k in ts_fields)
        ]
        ts_ptrs = [
            self.pointer(
                [{"textStart": ts.get("textStart"), "textEnd": ts.get("textEnd")}],
                ts.get("title") or ts.get("container") or ts.get("language") or "",
            )
            for ts in ts_items
        ]

        resolved = self._quote(bibl)
        rules_resp = f"#{PRODUCER_APP[CITATION_PRODUCER]}"

        if citations:
            note = _el(bibl, "note", type="printCitations")
            state = states.get("printAddressCitations", "not-reviewed")
            for cite, ptr in zip(citations, cite_ptrs):
                attrs = {
                    "type": "printAddress",
                    "subtype": cite.get("printVolume", ""),
                    "resp": rules_resp,
                    "ana": f"#{state}",
                }
                if ptr:
                    attrs["source"] = resolved[ptr]
                _el(note, "idno", cite.get("printAddress", ""), **attrs)

        for flag in rec.get("reviewFlags") or []:
            attrs = {
                "type": "reviewFlag",
                "subtype": flag.get("code", ""),
                "resp": rules_resp,
                "ana": "#not-reviewed",
            }
            if flag.get("field"):
                attrs["n"] = flag["field"]
            _el(bibl, "note", flag.get("detail", ""), **attrs)

        if orig_title:
            rel = _el(bibl, "relatedItem", type="original")
            obibl = _el(rel, "bibl")
            attrs = {
                "resp": rules_resp,
                "ana": f"#{states.get('originalTitle', 'not-reviewed')}",
            }
            if orig_ptr:
                attrs["source"] = resolved[orig_ptr]
            _el(obibl, "title", orig_title, **attrs)

        reprint_state = states.get("reprints", "not-reviewed")
        for item, ptr in zip(reprints, reprint_ptrs):
            rel = _el(bibl, "relatedItem", type="reprint")
            attrs = {"resp": rules_resp, "ana": f"#{reprint_state}"}
            if ptr:
                attrs["source"] = resolved[ptr]
            _el(rel, "bibl", item, **attrs)

        sa_state = states.get("seeAlso", "not-reviewed")
        for (title, _ev), ptr in zip(sa_unresolved, sa_ptrs):
            attrs = {
                "type": "seeAlso",
                "resp": rules_resp,
                "ana": f"#{sa_state}",
            }
            if ptr:
                attrs["source"] = resolved[ptr]
            _el(bibl, "note", title, **attrs)

        auth = authority_refs if authority_refs is not None else load_authority_refs()
        ts_state = states.get("translationStatements", "not-reviewed")
        for ts, ptr in zip(ts_items, ts_ptrs):
            rel = _el(bibl, "relatedItem", type="translation")
            tstruct = _el(rel, "biblStruct")
            base_attrs = {"resp": rules_resp, "ana": f"#{ts_state}"}
            if ptr:
                base_attrs["source"] = resolved[ptr]
            has_container = bool(ts.get("container"))
            if has_container:
                own = _el(tstruct, "analytic")
                if ts.get("title"):
                    _el(own, "title", ts["title"], level="a", **base_attrs)
                else:
                    _el(own, "title", level="a")
                monogr = _el(tstruct, "monogr")
                _el(monogr, "title", ts["container"], **base_attrs)
            else:
                monogr = _el(tstruct, "monogr")
                own = monogr
                if ts.get("title"):
                    _el(own, "title", ts["title"], level="m", **base_attrs)
                else:
                    _el(own, "title", level="m")
            if ts.get("translator"):
                rstmt = _el(own, "respStmt")
                _el(rstmt, "resp", "Translated by")
                tr_attrs = dict(base_attrs)
                if ref := _authority_ref("persName", ts["translator"], ts_state, auth):
                    tr_attrs["ref"] = ref
                _el(rstmt, "persName", ts["translator"], role="translator", **tr_attrs)
            if ts.get("language"):
                lang_attrs = dict(base_attrs)
                if ts.get("languageCode"):
                    lang_attrs["mainLang"] = ts["languageCode"]
                _el(own, "textLang", ts["language"], **lang_attrs)
            imprint = _el(monogr, "imprint")
            if ts.get("place"):
                pl_attrs = dict(base_attrs)
                if ref := _authority_ref("pubPlace", ts["place"], ts_state, auth):
                    pl_attrs["ref"] = ref
                _el(imprint, "pubPlace", ts["place"], **pl_attrs)
            if ts.get("publisher"):
                pub_attrs = dict(base_attrs)
                if ref := _authority_ref("publisher", ts["publisher"], ts_state, auth):
                    pub_attrs["ref"] = ref
                _el(imprint, "publisher", ts["publisher"], **pub_attrs)
            if ts.get("year") is not None or ts.get("yearRaw"):
                year = ts.get("year")
                d_attrs = dict(base_attrs)
                if _is_valid_date(year):
                    d_attrs["when"] = str(year)
                _el(imprint, "date", str(ts.get("yearRaw") or year), **d_attrs)
            if not len(imprint):
                _el(imprint, "date")

        return resolved

    def _range(self, start: int, end: int) -> str:
        return f"#string-range(//*[@xml:id='{self.sid}-text'],{start},{end - start})"

    def _quote(self, bibl: ET.Element) -> dict[str, str]:
        """The entry text with nested segs; a span crossing another gets a range pointer."""
        quote = _el(bibl, "quote", xml_id=f"{self.sid}-text")
        text = self.text
        resolved: dict[str, str] = {}
        # Open elements with the offset where each ends, and the last child written into each.
        stack: list[tuple[ET.Element, int]] = [(quote, len(text))]
        last: dict[int, ET.Element | None] = {id(quote): None}
        cursor = 0

        def put(chunk: str) -> None:
            parent = stack[-1][0]
            child = last[id(parent)]
            if child is None:
                parent.text = (parent.text or "") + chunk
            else:
                child.tail = (child.tail or "") + chunk

        def close() -> None:
            nonlocal cursor
            put(text[cursor : stack[-1][1]])
            cursor = stack[-1][1]
            stack.pop()

        n = 0
        for start, end in sorted(self.spans, key=lambda se: (se[0], -se[1])):
            while start >= stack[-1][1]:
                close()
            if end > stack[-1][1]:
                resolved[f"@{start}:{end}"] = self._range(start, end)
                continue
            put(text[cursor:start])
            cursor = start
            n += 1
            parent = stack[-1][0]
            seg = _el(parent, "seg", xml_id=f"{self.sid}-s{n}")
            last[id(parent)] = seg
            last[id(seg)] = None
            stack.append((seg, end))
            resolved[f"@{start}:{end}"] = f"#{self.sid}-s{n}"
        while stack:
            close()
        return resolved


class Values:
    """The valued elements of one page; their pointers are final once the source is written."""

    def __init__(self, src: Source) -> None:
        self.src = src
        self.pending: list[tuple[ET.Element, str]] = []

    def put(
        self,
        parent: ET.Element,
        tag: str,
        text: str,
        producer: str,
        state: str,
        evidence: list[dict],
        **attrs: str,
    ) -> ET.Element:
        node = _el(parent, tag, text, **attrs)
        node.set("resp", f"#{PRODUCER_APP.get(producer, 'app-rules')}")
        node.set("ana", f"#{state}")
        ptr = self.src.pointer(evidence, text)
        if ptr:
            self.pending.append((node, ptr))
        return node

    def resolve(self, resolved: dict[str, str]) -> None:
        for node, ptr in self.pending:
            node.set("source", resolved.get(ptr, ptr))


_BEFORE_COUNT_RE = re.compile(
    r"(?<![\w/])(?<!Vol\. )(?:\(?(?:[ivxlcdm]+|[IVXLCDM]+|\d+)\)?/)+\Z"
)
_AFTER_COUNT_RE = re.compile(r"(?:p?/\(?\d+\)?)*p\b\.?")


def extent_notation(text: str, start: int, end: int) -> str | None:
    """The extent statement around a page count, as the source writes it
    ("xii/268p.", page 2795; "51/(1)p.", page 2993)."""
    after = _AFTER_COUNT_RE.match(text, end)
    if not after:
        return None
    before = _BEFORE_COUNT_RE.search(text, 0, start)
    return text[before.start() if before else start : after.end()]


def _page_extent(rec: dict, evidence: list[dict]) -> str:
    """The extent of a flat record in the notation of the source, else its number."""
    text = rec.get("fullBibliographicEntry") or ""
    for ev in evidence:
        start, end = ev.get("textStart"), ev.get("textEnd")
        if isinstance(start, int) and isinstance(end, int):
            if notation := extent_notation(text, start, end):
                return notation
    return str(rec["pageCount"])


def _scopes(
    container: Mapping[str, str], text: str, part: Callable[[str], list[dict]]
) -> list[tuple[str, str, list[dict]]]:
    """Volume, entry or issue, and pages of a contribution, each with its passage."""
    found = []
    if issue := container.get("issue"):
        ev = part("issue")
        at = ev[0].get("textStart") if ev else None
        units = numbering_units(text, at, ev[0]["textEnd"]) if at is not None else []
        if len(units) > 1:
            for unit, (start, end) in units:
                span = [{"textStart": start, "textEnd": end}]
                found.append((text[start:end], unit, span))
        else:
            found.append((issue, units[0][0] if units else "issue", ev))
    for name, unit in (("pages", "page"), ("columns", "column")):
        if container.get(name):
            found.append((container[name], unit, part(name)))
    return found


def date_value(
    text: str, evidence: list[dict], year: object, shown: str
) -> tuple[str, dict[str, str], list[dict]]:
    """Text, attributes and passage of a date, with the day or month where stated."""
    if not _is_valid_date(year):
        return shown, {}, evidence
    at = evidence[0] if evidence else {}
    if isinstance(at.get("textStart"), int):
        if found := stated_date(text, at["textStart"], at["textEnd"]):
            (start, end), iso = found
            passage = [{"textStart": start, "textEnd": end}]
            return " ".join(text[start:end].split()), {"when": iso}, passage
    return shown, {"when": str(year)}, evidence


REFERENCE_NOTE = "The page only refers to another page and names no printing."


def _publication_from_record(
    body: ET.Element,
    rec: dict,
    vals: Values,
    pub_id: str,
    authority_refs: Mapping[str, Mapping] | None = None,
) -> list[str]:
    """One biblStruct from the flat record of a page without a publication layer."""
    prov = rec.get("_provenance") or {}
    evid = rec.get("fieldEvidence") or {}
    states = field_states(rec)
    auth = authority_refs if authority_refs is not None else load_authority_refs()

    def put(parent, tag, field, text, **attrs):
        state = states.get(field, "not-reviewed")
        if tag in ("pubPlace", "publisher", "persName") and "ref" not in attrs:
            if ref := _authority_ref(tag, text, state, auth, rec["sourcePageId"]):
                attrs["ref"] = ref
        return vals.put(
            parent,
            tag,
            text,
            prov.get(field, "regex"),
            state,
            evid.get(field, []),
            **attrs,
        )

    struct = _el(body, "biblStruct", xml_id=pub_id, corresp=rec["@id"])
    # A text cited in a volume or journal is a contribution, no book of its own.
    container = cited_container(vals.src.text, rec.get("year"))

    def scope(tag, start, end, parent=None, **attrs):
        text = " ".join(vals.src.text[start:end].split())
        if tag in ("persName", "pubPlace"):
            if ref := _authority_ref(
                tag, text, "not-reviewed", auth, rec["sourcePageId"]
            ):
                attrs["ref"] = ref
        ev = [{"textStart": start, "textEnd": end}]
        parent = monogr if parent is None else parent
        vals.put(parent, tag, text, "regex", "not-reviewed", ev, **attrs)

    # Place and year behind "See:" are those of the page referred to (page 6791).
    refers = only_refers(vals.src.text)
    own = _el(struct, "analytic") if container else None
    monogr = _el(struct, "monogr")
    if own is None:
        own = monogr
    level = "a" if container else "m"
    put(own, "title", "title", rec.get("title", ""), level=level)
    if container:
        scope("title", *container["title"])
    if rec.get("translator"):
        resp_stmt = _el(own, "respStmt")
        _el(resp_stmt, "resp", "Translated by")
        name = rec["translator"]
        tag = "orgName" if name.startswith("the Editorial ") else "persName"
        attrs = {"role": "translator"}
        put(resp_stmt, tag, "translator", name, **attrs)
    for credit, span in record_credits(vals.src.text, rec.get("year")):
        # A credit behind the title of the container names the people of that volume.
        of_container = container and span[0] > container["title"][0]
        resp_stmt = _el(monogr if of_container else own, "respStmt")
        _el(resp_stmt, "resp", credit["creditLabel"])
        scope("persName", *span, parent=resp_stmt, role=credit["role"])
    if rec.get("languageCode"):
        put(
            own,
            "textLang",
            "language",
            rec.get("language", ""),
            mainLang=rec["languageCode"],
        )
    imprint = _el(monogr, "imprint")
    if rec.get("location") and not refers:
        put(imprint, "pubPlace", "location", rec["location"])
    elif town := container_town(vals.src.text, container):
        scope("pubPlace", *town, parent=imprint)
    if rec.get("publisher"):
        put(imprint, "publisher", "publisher", rec["publisher"])
    if rec.get("year") and not refers:
        shown, date_attrs, passage = date_value(
            vals.src.text, evid.get("year", []), rec["year"], str(rec["year"])
        )
        producer, state = prov.get("year", "regex"), states.get("year", "not-reviewed")
        vals.put(imprint, "date", shown, producer, state, passage, **date_attrs)
    if not len(imprint):
        _el(imprint, "date")  # TEI requires an imprint part; the source states none.
    if rec.get("pageCount"):
        extent = _el(monogr, "extent")
        put(
            extent,
            "measure",
            "pageCount",
            _page_extent(rec, evid.get("pageCount") or []),
            unit="page",
            quantity=str(rec["pageCount"]),
        )
    if "issue" in container:
        for unit, span in numbering_units(vals.src.text, *container["issue"]):
            scope("biblScope", *span, unit=unit)
    for name, unit in (("pages", "page"), ("columns", "column")):
        if name in container:
            scope("biblScope", *container[name], unit=unit)
    if stated := record_series(vals.src.text, rec.get("year")):
        series = _el(struct, "series")
        scope("title", *stated["title"], parent=series, level="s")
        if "volume" in stated:
            scope("biblScope", *stated["volume"], parent=series, unit="volume")
    content_ev = evid.get("contentItems") or []
    for idx, item in enumerate(rec.get("contentItems") or []):
        rel = _el(struct, "relatedItem", type="constituent")
        ev = [content_ev[idx]] if idx < len(content_ev) else []
        vals.put(
            rel,
            "bibl",
            item,
            prov.get("contentItems", "regex"),
            states.get("contentItems", "not-reviewed"),
            ev,
        )
    if refers:
        _el(
            struct,
            "note",
            REFERENCE_NOTE,
            type="reviewFlag",
            subtype="only-reference",
            resp=f"#{PRODUCER_APP['regex']}",
            ana="#not-reviewed",
        )
    return [pub_id]


def _person(persons: ET.Element, rec: dict, vals: Values) -> str:
    """The person of an author page, named by its page title."""
    person_id = f"SZDKLA.{rec['sourcePageId']}.person"
    person = _el(persons, "person", xml_id=person_id, corresp=rec["@id"])
    vals.put(
        person,
        "persName",
        rec.get("title", ""),
        (rec.get("_provenance") or {}).get("title", "regex"),
        field_states(rec).get("title", "not-reviewed"),
        (rec.get("fieldEvidence") or {}).get("title", []),
    )
    return person_id


def _author_link(parent: ET.Element, rec: dict, src: Source, person_id: str) -> None:
    """The statement that the page's person wrote the contribution.

    It rests on the rule that classified the page as an author page, so it
    carries that rule and points to the first category the rule names; the
    data record no review of it. The pointer is final, as categories are.
    """
    node = _el(
        parent,
        "author",
        ref=f"#{person_id}",
        resp=f"#{PRODUCER_APP['regex']}",
        ana="#not-reviewed",
    )
    named = [
        ev.get("sourceValue")
        for ev in rec.get("wikiPageKindEvidence") or []
        if ev.get("sourceField") == "categories"
    ]
    for i, cat in enumerate(src.categories, 1):
        if cat in named:
            node.set("source", f"#{src.sid}-cat{i}")
            break


def names_volume(
    credit: Mapping, evidence: list[dict], part: Callable[[str], list[dict]]
) -> bool:
    """Whether a credit names the people of the volume and not those of the text.

    It then stands behind the title of the volume and before the pages ("in Music
    and Nazism. Edited by Michael H. Kater ..., pp. 269-291", page 1863). Behind
    the pages the source credits the text. Without pages only an editor counts,
    because a translator may be meant for either.
    """
    at = [e["textStart"] for e in evidence if "textStart" in e]
    title = [e["textEnd"] for e in part("title") if "textEnd" in e]
    if not at or not title or at[0] < title[0]:
        return False
    pages = [e["textStart"] for e in part("pages") if "textStart" in e]
    return at[0] < pages[0] if pages else credit.get("role") == "editor"


def _publications_from_layer(
    body: ET.Element,
    rec: dict,
    layer: list[dict],
    vals: Values,
    person_id: str | None = None,
    edition_ids: Mapping[str, str] | None = None,
    contested_claims: Mapping[tuple[int, str], set[str]] | None = None,
    authority_refs: Mapping[str, Mapping] | None = None,
) -> list[str]:
    """One biblStruct per publication of the page's publication layer.

    With `person_id` the page is an author page: each publication is a
    contribution of that person, in the publication its container names.
    """
    page = rec["sourcePageId"]
    flat_states = field_states(rec)
    open_claims = (
        contested_claims if contested_claims is not None else load_contested_claims()
    )
    auth = authority_refs if authority_refs is not None else load_authority_refs()
    ids = []
    for n, pub in enumerate(layer, 1):
        if edition_ids is not None:
            if pub["id"] not in edition_ids:
                raise KeyError(f"missing edition ID in register for {pub['id']}")
            pub_id = edition_ids[pub["id"]]
        else:
            pub_id = f"SZDKLA.{page}.{n}"
        prov = pub.get("provenance") or {}
        spans = pub.get("valueSpans") or {}
        container = pub.get("container") or {}

        def put(parent, tag, field, text, evidence=None, state_field=None, **attrs):
            # Bind review states by open reconciliation claim or reading match
            # instead of brittle string equality (exports.md Finding 3).
            sf = state_field or field
            state = "not-reviewed"
            claimed = open_claims.get((page, sf), set())
            if claimed and any(
                matches_place_reading(text, c) if sf == "location" else text == c
                for c in claimed
            ):
                state = "contested"
            elif field == "title" and prov.get(field) == "editor":
                state = "confirmed"
            elif sf in flat_states:
                flat_val = str(rec.get(sf, ""))
                if flat_val == text or (
                    sf == "location" and matches_place_reading(text, flat_val)
                ):
                    state = flat_states[sf]
            if tag in ("pubPlace", "publisher", "persName") and "ref" not in attrs:
                if ref := _authority_ref(tag, text, state, auth, page):
                    attrs["ref"] = ref
            ev = spans.get(field, []) if evidence is None else evidence
            return vals.put(
                parent, tag, text, prov.get(field, "regex"), state, ev, **attrs
            )

        def part(name: str) -> list[dict]:
            return [s for s in spans.get("container", []) if s.get("part") == name]

        struct = _el(
            body,
            "biblStruct",
            xml_id=pub_id,
            corresp=pub["id"],
            ana=f"#{pub.get('reviewStatus', 'proposed')}",
        )
        # The contribution's own title, credits and language stand in analytic
        # when it has a container, in monogr otherwise.
        level = "a" if container else "m"
        if container:
            own = _el(struct, "analytic")
            if person_id:
                _author_link(own, rec, vals.src, person_id)
        monogr = _el(struct, "monogr")
        if not container:
            own = monogr
            if person_id:
                _author_link(own, rec, vals.src, person_id)
        if pub.get("title"):
            put(own, "title", "title", pub["title"], level=level)
        else:
            _el(own, "title", level=level)
        if container:
            # Whether the container is a journal or a book the layer does not say.
            if container.get("title"):
                put(monogr, "title", "container", container["title"], part("title"))
            else:
                _el(monogr, "title")
            # Without a link to the page's person, because this author wrote the volume.
            for name in container.get("authors", []):
                ev = [s for s in part("authors") if s.get("value") == name]
                put(_el(monogr, "author"), "persName", "container", name, ev)
        for credit in pub.get("credits") or []:
            ev = [
                s
                for s in spans.get("credits", [])
                if s.get("part") == "name" and s.get("value") == credit.get("name")
            ]
            of_volume = container and names_volume(credit, ev, part)
            resp_stmt = _el(monogr if of_volume else own, "respStmt")
            _el(resp_stmt, "resp", credit.get("creditLabel") or credit.get("role", ""))
            put(
                resp_stmt,
                "persName",
                "credits",
                credit.get("name", ""),
                evidence=ev,
                role=credit.get("role", ""),
            )
        # TEI orders monogr: title, responsibility and language, then edition, then imprint.
        if pub.get("languageCode"):
            put(
                own,
                "textLang",
                "language",
                pub.get("language", ""),
                mainLang=pub["languageCode"],
            )
        if pub.get("editionStatement"):
            put(monogr, "edition", "editionStatement", pub["editionStatement"])
        imprints_data = pub.get("imprints") or []
        has_date = pub.get("year") is not None or bool(pub.get("yearRaw"))
        if imprints_data:
            imp_spans = spans.get("imprints") or []
            imp_used: set[int] = set()
            for idx, imp_item in enumerate(imprints_data):
                imprint = _el(monogr, "imprint")
                if imp_item.get("place"):
                    ev = _pop_span(
                        imp_spans, imp_used, part="place", value=imp_item["place"]
                    )
                    put(
                        imprint,
                        "pubPlace",
                        "imprints",
                        imp_item["place"],
                        evidence=ev,
                        state_field="location",
                    )
                if idx == 0 and container.get("place"):
                    put(
                        imprint,
                        "pubPlace",
                        "container",
                        container["place"],
                        part("place"),
                    )
                if imp_item.get("publisher"):
                    ev = _pop_span(
                        imp_spans,
                        imp_used,
                        part="publisher",
                        value=imp_item["publisher"],
                    )
                    put(
                        imprint,
                        "publisher",
                        "imprints",
                        imp_item["publisher"],
                        evidence=ev,
                        state_field="publisher",
                    )
                if idx == 0 and has_date:
                    year = pub.get("year")
                    shown, date_attrs, passage = date_value(
                        vals.src.text,
                        spans.get("yearRaw", []),
                        year,
                        str(pub.get("yearRaw") or year),
                    )
                    put(imprint, "date", "yearRaw", shown, passage, **date_attrs)
                if not len(imprint):
                    _el(imprint, "date")
        else:
            imprint = _el(monogr, "imprint")
            for place in pub.get("places") or []:
                ev = [s for s in spans.get("places", []) if s.get("value") == place]
                put(
                    imprint,
                    "pubPlace",
                    "places",
                    place,
                    evidence=ev,
                    state_field="location",
                )
            if container.get("place"):
                put(imprint, "pubPlace", "container", container["place"], part("place"))
            if pub.get("publisher"):
                put(imprint, "publisher", "publisher", pub["publisher"])
            if has_date:
                year = pub.get("year")
                shown, date_attrs, passage = date_value(
                    vals.src.text,
                    spans.get("yearRaw", []),
                    year,
                    str(pub.get("yearRaw") or year),
                )
                put(imprint, "date", "yearRaw", shown, passage, **date_attrs)
            if not len(imprint):
                _el(
                    imprint, "date"
                )  # TEI requires an imprint part; the source states none.
        extent = pub.get("extent") or {}
        if extent.get("raw"):
            ev = [s for s in spans.get("extent", []) if s.get("part") == "raw"]
            measure = (
                {"quantity": str(extent["numbered"])} if extent.get("numbered") else {}
            )
            put(
                _el(monogr, "extent"),
                "measure",
                "extent",
                extent["raw"],
                evidence=ev,
                unit="page",
                **measure,
            )
        for text, unit, ev in _scopes(container, vals.src.text, part):
            put(monogr, "biblScope", "container", text, ev, unit=unit)
        if pub.get("series"):
            series = _el(struct, "series")
            name, ev = pub["series"], spans.get("series", [])
            if parts := two_series(name):

                def piece(span):
                    at = ev[0]["textStart"] if ev else None
                    here = {} if at is None else {"textStart": at + span[0]}
                    here |= {} if at is None else {"textEnd": at + span[1]}
                    return name[slice(*span)], [here]

                text, passage = piece(parts[0])
                put(series, "title", "series", text, passage, level="s")
                text, passage = piece(parts[1])
                put(series, "biblScope", "series", text, passage, unit="volume")
                series = _el(struct, "series")
                name, ev = piece(parts[2])
            put(series, "title", "series", name, ev, level="s")
            if pub.get("seriesGloss"):
                put(
                    series,
                    "title",
                    "seriesGloss",
                    pub["seriesGloss"],
                    level="s",
                    type="gloss",
                )
            if pub.get("seriesVolume"):
                put(
                    series,
                    "biblScope",
                    "seriesVolume",
                    str(pub["seriesVolume"]),
                    unit="volume",
                )
        if pub.get("note"):
            put(struct, "note", "note", pub["note"], type="editorial")
        online = pub.get("online") or {}
        if online.get("url"):
            on_ev = [s for s in spans.get("online", []) if s.get("part") == "url"]
            put(
                struct,
                "ref",
                "online",
                online.get("note") or online["url"],
                evidence=on_ev,
                type="online",
                target=online["url"],
            )
        for flag in pub.get("reviewFlags") or []:
            _el(
                struct,
                "note",
                flag.get("detail", ""),
                type="reviewFlag",
                subtype=flag.get("code", ""),
                resp=f"#{PRODUCER_APP['regex']}",
                ana="#not-reviewed",
            )
        contrib_spans = spans.get("contributions") or []
        contrib_used: set[int] = set()
        for contrib in pub.get("contributions") or []:
            rel = _el(struct, "relatedItem", type="constituent")
            cbibl = _el(rel, "bibl")
            if contrib.get("title"):
                ev = _pop_span(
                    contrib_spans, contrib_used, part="title", value=contrib["title"]
                )
                put(
                    cbibl,
                    "title",
                    "contributions",
                    contrib["title"],
                    evidence=ev,
                    level="a",
                )
            for cr in contrib.get("credits") or []:
                resp_stmt = _el(cbibl, "respStmt")
                _el(resp_stmt, "resp", cr.get("creditLabel") or cr.get("role", ""))
                ev = _pop_span(
                    contrib_spans,
                    contrib_used,
                    part="credits.name",
                    value=cr.get("name", ""),
                )
                put(
                    resp_stmt,
                    "persName",
                    "contributions",
                    cr.get("name", ""),
                    evidence=ev,
                    role=cr.get("role", ""),
                )
            if contrib.get("pages"):
                ev = _pop_span(
                    contrib_spans, contrib_used, part="pages", value=contrib["pages"]
                )
                put(
                    cbibl,
                    "biblScope",
                    "contributions",
                    contrib["pages"],
                    evidence=ev,
                    unit="page",
                )
            if contrib.get("note"):
                ev = _pop_span(
                    contrib_spans, contrib_used, part="note", value=contrib["note"]
                )
                put(cbibl, "note", "contributions", contrib["note"], evidence=ev)
        ids.append(pub_id)
    return ids


def extended_register(frozen: Mapping[str, str], published: list[str]) -> dict:
    """The register with an identifier for every publication that has none.

    An assigned identifier is never changed, freed or used twice, because
    Stefan Zweig Digital links to it. A new one takes the next number of its page.
    """
    register = dict(frozen)
    last: dict[str, int] = {}
    for eid in register.values():
        _, page, number = eid.split(".")
        last[page] = max(last.get(page, 0), int(number))
    for key in published:
        if key not in register:
            page = key.split("/", 1)[1].split("-", 1)[0]
            last[page] = last.get(page, 0) + 1
            register[key] = f"SZDKLA.{page}.{last[page]}"
    return register


def lost_identifiers(root: ET.Element, frozen: Mapping[str, str]) -> list[str]:
    """Registered identifiers the export no longer holds. Links to them would break."""
    held = {el.get(XML_ID) for el in root.iter(_t("biblStruct"))}
    return sorted(set(frozen.values()) - held)


def register_new_ids(path: Path = EDITION_IDS) -> int:
    """Append the identifiers new publications need and return their number."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    published = [
        pub["id"]
        for rec in exported_pages(load_dataset())
        for pub in load_layer(rec["sourcePageId"])
    ]
    register = extended_register(load_edition_ids(path), published)
    added = len(register) - len(doc["editions"])
    if added:
        doc |= {"count": len(register), "editions": dict(sorted(register.items()))}
        doc["extendedAt"] = date.today().isoformat()
        text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
        path.write_text(text, encoding="utf-8", newline="\n")
        load_edition_ids.cache_clear()
    return added


def build(
    pages: list[int] | None = None,
    with_print: bool = False,
    edition_ids: Mapping[str, str] | None = None,
) -> ET.Element:
    """The TEI document of the given pages, or of every content page."""
    data = load_dataset()
    records = exported_pages(data)
    if pages is not None:
        by_id = {r["sourcePageId"]: r for r in records}
        missing = [p for p in pages if p not in by_id]
        if missing:
            sys.exit(f"pages not among the exported content pages: {missing}")
        records = [by_id[p] for p in pages]
    if edition_ids is None:
        edition_ids = load_edition_ids()
    claims = _load_claims({r["sourcePageId"] for r in records}) if with_print else {}
    return render_records(
        records, data.get("_meta") or {}, claims, load_layer, edition_ids=edition_ids
    )


def render_records(
    records: list[dict],
    meta: dict,
    claims: dict[int, list[dict]],
    publication_layer: Callable[[int], list[dict]],
    *,
    edition_ids: Mapping[str, str] | None = None,
    authority_refs: Mapping[str, Mapping] | None = None,
) -> ET.Element:
    """Apply the delivery profile to already resolved export inputs."""
    tei = ET.Element(_t("TEI"))
    tei.set(f"{{{XML_NS}}}lang", "en")
    needs_editor = meta.get("reviewedCase") or any(
        "editor" in rec.get("_provenance", {}).values() for rec in records
    )
    body = _el(_el(_el(tei, "text"), "body"), "listBibl", type="publications")
    stand_off = _el(tei, "standOff")
    sources = _el(stand_off, "listBibl", type="sources")
    persons = ET.Element(_t("listPerson"), type="authors")
    relations = ET.Element(_t("listRelation"))
    print_sources: dict[str, tuple[str, str]] = {}
    contested_claims = load_contested_claims()
    auth = authority_refs if authority_refs is not None else load_authority_refs()
    title_to_pages: dict[str, list[int]] = {}
    for rec in records:
        title_to_pages.setdefault(rec.get("title", ""), []).append(rec["sourcePageId"])
    for rec in records:
        src = Source(rec)
        vals = Values(src)
        pub_ids: list[str] = []
        layer = publication_layer(rec["sourcePageId"])
        if not needs_editor:
            needs_editor = any(
                pub.get("provenance", {}).get("title") == "editor" for pub in layer
            )
        if rec["wikiPageKind"] == AUTHOR_KIND:
            person_id = _person(persons, rec, vals)
            pub_ids = [person_id] + _publications_from_layer(
                body,
                rec,
                layer,
                vals,
                person_id,
                edition_ids,
                contested_claims,
                auth,
            )
        elif layer:
            pub_ids = _publications_from_layer(
                body,
                rec,
                layer,
                vals,
                edition_ids=edition_ids,
                contested_claims=contested_claims,
                authority_refs=auth,
            )
        elif rec["wikiPageKind"] == PUBLICATION_KIND:
            # Only an edition page's flat record is one publication; a page of
            # another kind without a layer gives none rather than a guessed one.
            if edition_ids is not None:
                if rec["@id"] not in edition_ids:
                    raise KeyError(f"missing edition ID in register for {rec['@id']}")
                pub_id = edition_ids[rec["@id"]]
            else:
                pub_id = f"SZDKLA.{rec['sourcePageId']}.1"
            pub_ids = _publication_from_record(body, rec, vals, pub_id, auth)
        see_also_ev = (rec.get("fieldEvidence") or {}).get("seeAlso") or []
        see_also_state = field_states(rec).get("seeAlso", "not-reviewed")
        see_also_unresolved: list[tuple[str, list[dict]]] = []
        for idx, target_title in enumerate(rec.get("seeAlso") or []):
            hits = title_to_pages.get(target_title, [])
            if len(hits) == 1 and hits[0] != rec["sourcePageId"]:
                _el(
                    relations,
                    "relation",
                    name="seeAlso",
                    active=f"#{src.sid}",
                    passive=f"#src-wiki-{hits[0]}",
                    resp=f"#{PRODUCER_APP['regex']}",
                    ana=f"#{see_also_state}",
                )
            else:
                ev = [see_also_ev[idx]] if idx < len(see_also_ev) else []
                see_also_unresolved.append((target_title, ev))
        vals.resolve(src.write(sources, see_also_unresolved, auth))
        for pub_id in pub_ids:
            _el(
                relations,
                "relation",
                name="describes",
                active=f"#{src.sid}",
                passive=f"#{pub_id}",
                resp="#app-rules",
                ana="#not-reviewed",
            )
        if work_uri := auth["works"].get(rec["sourcePageId"]):
            _el(
                relations,
                "relation",
                name="sameWorkAs",
                active=f"#{src.sid}",
                passive=work_uri,
                resp="#app-agents",
                ana="#proposed",
            )
        for claim in sorted(
            claims.get(rec["sourcePageId"], []), key=lambda c: c["subject"]
        ):
            evidence = claim["evidence"]["print"]
            record, digest = evidence["record"], evidence["sha256"]
            # The source addresses can contain edition suffixes that XML IDs reject.
            rid = f"src-print-{record.encode('utf-8').hex()}"
            known = print_sources.get(rid)
            if known is None:
                print_sources[rid] = (record, digest)
                bibl = _el(sources, "bibl", type="printEntry", xml_id=rid)
                _el(bibl, "idno", record, type="printRecord")
                _el(bibl, "idno", digest, type="sha256")
            elif known != (record, digest):
                raise ValueError(f"conflicting print source: {rid}")
            if claim.get("state") == "rejected":
                continue
            _el(
                relations,
                "relation",
                name="samePublicationAs",
                mutual=f"#{rid} #{src.sid}",
                resp="#app-editor" if claim.get("reviewed") else "#app-concordance",
                ana=f"#{claim.get('state', 'proposed')}",
                n=claim["id"],
            )
    if not len(body):
        _el(body, "bibl")  # a sample without publications; listBibl needs a child
    if len(persons):
        stand_off.append(persons)
    if len(relations):
        stand_off.append(relations)
    by_operator, by_rule = _link_responsibility(stand_off, tei, auth)
    needs_editor |= by_operator
    _header(tei, meta | {"reviewedCase": needs_editor, "linkRule": by_rule})
    _indent(tei)
    return tei


def _link_responsibility(
    stand_off: ET.Element, tei: ET.Element, auth: Mapping[str, Mapping]
) -> tuple[bool, bool]:
    """State who proposed, confirmed or assigned the authority links of the values.

    @resp of a value names who read its wording, a rule in most cases. Who
    linked the wording to an authority is a statement of its own, made once for
    each spelling and target. Returns whether a link rests on the operator and
    whether one rests on the rule of `link_rule.py`.
    """
    links = {
        (el.tag.rsplit("}", 1)[-1], "".join(el.itertext()), el.get("ref"))
        for el in tei.iter()
        if not (el.get("ref") or "#").startswith("#")
    }
    assigned = set(auth.get("operator", {}).values())
    producers = set()
    for tag, text, ref in sorted(links):
        if ref in assigned:
            producer = ("#app-editor", "#confirmed")
        elif (tag, text, ref) in auth.get("confirmed", ()):
            producer = ("#app-link-rule", "#confirmed")
        else:
            producer = ("#app-agents", "#proposed")
        producers.add(producer[0])
        # XPath 1.0 has no escape for a quotation mark inside a literal.
        mark = '"' if "'" in text else "'"
        _el(
            stand_off,
            "respons",
            match=f"//{tag}[. = {mark}{text}{mark}]/@ref[. = '{ref}']",
            locus="value",
            resp=producer[0],
            ana=producer[1],
        )
    return "#app-editor" in producers, "#app-link-rule" in producers


def _indent(elem: ET.Element, level: int = 0) -> None:
    """Indent element-only content; mixed content, the source text above all, stays untouched."""
    children = list(elem)
    if not children or elem.tag == _t("quote") or (elem.text and elem.text.strip()):
        return
    pad = "\n" + "  " * (level + 1)
    elem.text = pad
    for child in children:
        _indent(child, level + 1)
        child.tail = pad
    children[-1].tail = "\n" + "  " * level


def serialize(tei: ET.Element) -> bytes:
    buf = io.BytesIO()
    ET.ElementTree(tei).write(buf, encoding="utf-8", xml_declaration=True)
    return buf.getvalue() + b"\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--pages", type=int, nargs="+")
    parser.add_argument("--with-print", action="store_true")
    parser.add_argument(
        "--register-new-ids",
        action="store_true",
        help="give publications without an identifier the next one of their page",
    )
    args = parser.parse_args()
    if args.register_new_ids:
        print(f"registered {register_new_ids()} new identifiers")
    out_dir = OUT_LOCAL if args.with_print else OUT_PUBLIC
    out_dir.mkdir(parents=True, exist_ok=True)
    name = "-".join(map(str, args.pages)) if args.pages else "all"
    out = out_dir / f"klawiter-{name}.xml"
    root = build(args.pages, args.with_print)
    if not args.pages and (lost := lost_identifiers(root, load_edition_ids())):
        raise SystemExit(f"{len(lost)} registered identifiers are lost: {lost[:5]}")
    out.write_bytes(serialize(root))
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
