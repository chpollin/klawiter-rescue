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
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "docs" / "data" / "klawiter.json"
PUBLICATIONS = ROOT / "docs" / "data" / "publications"
RECONCILIATION = ROOT / "docs" / "data" / "reconciliation.json"
CONCORDANCE = ROOT / "data" / "print" / "derived" / "claims" / "concordance.jsonl"
OUT_PUBLIC = ROOT / "data" / "output" / "tei"
OUT_LOCAL = ROOT / "data" / "print" / "derived" / "tei"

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
        "translatorRef": ("exported", "monogr/respStmt/persName/@ref"),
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
            "pending",
            "D2",
            "the original of a translation is a relation to a work",
        ),
        "contentItems": (
            "pending",
            "D2",
            "contents become analytic items of the publication",
        ),
        "seeAlso": ("pending", "D2", "cross references become relations between pages"),
        "reprints": ("pending", "D2", "reprints are publications of their own"),
        "translations": ("pending", "D2", "translations are publications of their own"),
        "translationStatements": (
            "pending",
            "D2",
            "translations are publications of their own",
        ),
        "reviewFlags": ("pending", "D2", "review flags need their own note type"),
        "publicationReviewFlags": (
            "pending",
            "D2",
            "review flags need their own note type",
        ),
        "entryType": (
            "pending",
            "D2",
            "the record type decides the TEI shape of the record",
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
            "pending",
            "D2",
            "contents become analytic items of the publication",
        ),
        "container": ("pending", "D2", "an article's journal becomes its monogr"),
        "imprints": ("pending", "D2", "co-publishers need a second imprint"),
        "note": ("pending", "D2", "the note of a publication needs its place"),
        "online": ("pending", "D2", "online copies need their own ref"),
        "editionId": ("pending", "D2", "editions group publications across pages"),
        "seriesGloss": ("pending", "D2", "a gloss of the series title"),
        "reviewFlags": ("pending", "D2", "review flags need their own note type"),
        "reviewDecision": (
            "pending",
            "D2",
            "a proposed decision of a review agent, not a person",
        ),
        "reviewProducer": (
            "pending",
            "D2",
            "a proposed decision of a review agent, not a person",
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
    header = _el(tei, "teiHeader")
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
            "a proposal that publishes nothing until a person or an exact rule decides",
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

    def write(self, sources: ET.Element) -> dict[str, str]:
        """Write the entry; returns each placeholder's final pointer."""
        rec = self.rec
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
        if self.categories:
            cats = _el(bibl, "note", type="categories")
            for i, cat in enumerate(self.categories, 1):
                _el(cats, "seg", cat, xml_id=f"{self.sid}-cat{i}")
        citations = rec.get("printAddressCitations") or []
        # A citation's sourceStart counts in the raw wikitext; its passage in the
        # entry text is the evidence the pipeline located for it, in the same order.
        evidence = (rec.get("fieldEvidence") or {}).get("printAddressCitations") or []
        # Register the citations' passages before the text is written.
        pointers = [
            self.pointer([ev], c.get("printAddress", "")) if i < len(evidence) else None
            for i, (c, ev) in enumerate(
                zip(citations, evidence + [{}] * len(citations))
            )
        ]
        resolved = self._quote(bibl)
        if citations:
            note = _el(bibl, "note", type="printCitations")
            state = field_states(rec).get("printAddressCitations", "not-reviewed")
            for cite, ptr in zip(citations, pointers):
                attrs = {
                    "type": "printAddress",
                    "subtype": cite.get("printVolume", ""),
                    # Citations are read by rule only (lib/print_addresses.py), and
                    # the dataset records no producer class for them.
                    "resp": f"#{PRODUCER_APP[CITATION_PRODUCER]}",
                    "ana": f"#{state}",
                }
                if ptr:
                    attrs["source"] = resolved[ptr]
                _el(note, "idno", cite.get("printAddress", ""), **attrs)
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


def _publication_from_record(
    body: ET.Element, rec: dict, vals: Values, pub_id: str
) -> list[str]:
    """One biblStruct from the flat record of a page without a publication layer."""
    prov = rec.get("_provenance") or {}
    evid = rec.get("fieldEvidence") or {}
    states = field_states(rec)

    def put(parent, tag, field, text, **attrs):
        return vals.put(
            parent,
            tag,
            text,
            prov.get(field, "regex"),
            states.get(field, "not-reviewed"),
            evid.get(field, []),
            **attrs,
        )

    struct = _el(body, "biblStruct", xml_id=pub_id, corresp=rec["@id"])
    monogr = _el(struct, "monogr")
    put(monogr, "title", "title", rec.get("title", ""), level="m")
    if rec.get("translator"):
        resp_stmt = _el(monogr, "respStmt")
        _el(resp_stmt, "resp", "Translated by")
        name = rec["translator"]
        tag = "orgName" if name.startswith("the Editorial ") else "persName"
        attrs = {"role": "translator"}
        if tag == "persName" and (ref := rec.get("translatorRef")):
            attrs["ref"] = ref
        put(resp_stmt, tag, "translator", name, **attrs)
    if rec.get("languageCode"):
        put(
            monogr,
            "textLang",
            "language",
            rec.get("language", ""),
            mainLang=rec["languageCode"],
        )
    imprint = _el(monogr, "imprint")
    if rec.get("location"):
        put(imprint, "pubPlace", "location", rec["location"])
    if rec.get("publisher"):
        put(imprint, "publisher", "publisher", rec["publisher"])
    if rec.get("year"):
        put(imprint, "date", "year", str(rec["year"]), when=str(rec["year"]))
    if not len(imprint):
        _el(imprint, "date")  # TEI requires an imprint part; the source states none.
    if rec.get("pageCount"):
        extent = _el(monogr, "extent")
        put(
            extent,
            "measure",
            "pageCount",
            str(rec["pageCount"]),
            unit="page",
            quantity=str(rec["pageCount"]),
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


def _publications_from_layer(
    body: ET.Element,
    rec: dict,
    layer: list[dict],
    vals: Values,
    person_id: str | None = None,
    edition_ids: Mapping[str, str] | None = None,
    contested_claims: Mapping[tuple[int, str], set[str]] | None = None,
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
    ids = []
    for n, pub in enumerate(layer, 1):
        pub_id = (
            edition_ids[pub["id"]] if edition_ids is not None else f"SZDKLA.{page}.{n}"
        )
        prov = pub.get("provenance") or {}
        spans = pub.get("valueSpans") or {}
        container = (pub.get("container") or {}) if person_id else {}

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
            elif sf in flat_states:
                flat_val = str(rec.get(sf, ""))
                if flat_val == text or (
                    sf == "location" and matches_place_reading(text, flat_val)
                ):
                    state = flat_states[sf]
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
        for credit in pub.get("credits") or []:
            resp_stmt = _el(own, "respStmt")
            _el(resp_stmt, "resp", credit.get("creditLabel") or credit.get("role", ""))
            ev = [
                s
                for s in spans.get("credits", [])
                if s.get("part") == "name" and s.get("value") == credit.get("name")
            ]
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
        if pub.get("year"):
            put(
                imprint,
                "date",
                "yearRaw",
                str(pub.get("yearRaw") or pub["year"]),
                when=str(pub["year"]),
            )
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
        for name, unit in (("issue", "issue"), ("pages", "page")):
            if container.get(name):
                put(
                    monogr,
                    "biblScope",
                    "container",
                    container[name],
                    part(name),
                    unit=unit,
                )
        if pub.get("series"):
            series = _el(struct, "series")
            put(series, "title", "series", pub["series"], level="s")
            if pub.get("seriesVolume"):
                put(
                    series,
                    "biblScope",
                    "seriesVolume",
                    str(pub["seriesVolume"]),
                    unit="volume",
                )
        ids.append(pub_id)
    return ids


def build(pages: list[int] | None = None, with_print: bool = False) -> ET.Element:
    """The TEI document of the given pages, or of every content page."""
    data = load_dataset()
    records = exported_pages(data)
    if pages is not None:
        by_id = {r["sourcePageId"]: r for r in records}
        missing = [p for p in pages if p not in by_id]
        if missing:
            sys.exit(f"pages not among the exported content pages: {missing}")
        records = [by_id[p] for p in pages]
    claims = _load_claims({r["sourcePageId"] for r in records}) if with_print else {}
    return render_records(records, data.get("_meta") or {}, claims, load_layer)


def render_records(
    records: list[dict],
    meta: dict,
    claims: dict[int, list[dict]],
    publication_layer: Callable[[int], list[dict]],
    *,
    edition_ids: Mapping[str, str] | None = None,
) -> ET.Element:
    """Apply the delivery profile to already resolved export inputs."""
    tei = ET.Element(_t("TEI"))
    tei.set(f"{{{XML_NS}}}lang", "en")
    needs_editor = meta.get("reviewedCase") or any(
        "editor" in rec.get("_provenance", {}).values() for rec in records
    )
    _header(tei, meta | {"reviewedCase": needs_editor})
    body = _el(_el(_el(tei, "text"), "body"), "listBibl", type="publications")
    stand_off = _el(tei, "standOff")
    sources = _el(stand_off, "listBibl", type="sources")
    persons = ET.Element(_t("listPerson"), type="authors")
    relations = ET.Element(_t("listRelation"))
    print_sources: dict[str, tuple[str, str]] = {}
    contested_claims = load_contested_claims()
    for rec in records:
        src = Source(rec)
        vals = Values(src)
        pub_ids: list[str] = []
        layer = publication_layer(rec["sourcePageId"])
        if rec["wikiPageKind"] == AUTHOR_KIND:
            person_id = _person(persons, rec, vals)
            pub_ids = [person_id] + _publications_from_layer(
                body, rec, layer, vals, person_id, edition_ids, contested_claims
            )
        elif layer:
            pub_ids = _publications_from_layer(
                body,
                rec,
                layer,
                vals,
                edition_ids=edition_ids,
                contested_claims=contested_claims,
            )
        elif rec["wikiPageKind"] == PUBLICATION_KIND:
            # Only an edition page's flat record is one publication; a page of
            # another kind without a layer gives none rather than a guessed one.
            pub_id = (
                edition_ids[rec["@id"]]
                if edition_ids is not None
                else f"SZDKLA.{rec['sourcePageId']}.1"
            )
            pub_ids = _publication_from_record(body, rec, vals, pub_id)
        vals.resolve(src.write(sources))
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
    _indent(tei)
    return tei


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
    args = parser.parse_args()
    out_dir = OUT_LOCAL if args.with_print else OUT_PUBLIC
    out_dir.mkdir(parents=True, exist_ok=True)
    name = "-".join(map(str, args.pages)) if args.pages else "all"
    out = out_dir / f"klawiter-{name}.xml"
    out.write_bytes(serialize(build(args.pages, args.with_print)))
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
