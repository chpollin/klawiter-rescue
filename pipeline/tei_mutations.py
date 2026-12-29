"""Break copies of the TEI export on purpose and report which check rejects each.

Regime: script pipeline. The mutation suite of milestone D1 (`knowledge/plan.md`):
a check that never fails proves nothing, so each mutation below writes one
fault an exporter could plausibly make into a copy of a real export, and the
checks of `pipeline/acceptance.py` must reject every copy.

Data flow: the bytes of an export and the canonical records of its pages go
into `run()`. The checks run once on the unaltered export, then on each
mutant; a mutation is caught by the checks that fail on the mutant but not on
the original (or fail more often there). `pipeline/acceptance.py` calls
`run()` on the export it built and passes its own checks, with the profile
schema and without tei_all; `tests/test_tei_mutations.py` runs it on samples.

Each mutation picks its target in the document by structure, never by a
page number, so that it applies to the full export and to any sample with an
edition page. The values it alters are ones the canonical data fix (imprint
values, the source text), so that a mutation is a fault and not a second
valid reading.

Usage: python -m uv run python pipeline/tei_mutations.py [--pages 212 3]
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Callable

import export_tei
from lxml import etree

TEI_NS = export_tei.TEI_NS
NS = {"t": TEI_NS, "re": "http://exslt.org/regular-expressions"}
T = f"{{{TEI_NS}}}"
XML_ID = export_tei.XML_ID
SEG_REF = re.compile(r"#(src-wiki-\d+-s\d+)")

# The values every check of the canonical data compares, in both record shapes.
IMPRINT_VALUES = "//t:body//t:biblStruct/t:monogr/t:imprint/*[@resp]"

Check = Callable[[bytes, dict[int, dict]], list[dict]]


def _first(doc: etree._Element, xpath: str) -> etree._Element | None:
    found = doc.xpath(xpath, namespaces=NS)
    return found[0] if found else None


def _page(el: etree._Element) -> int | None:
    """The page an element belongs to, from the nearest identifier above it."""
    for node in el.iterancestors():
        m = re.match(r"(?:src-wiki-|SZDKLA\.)(\d+)", node.get(XML_ID) or "")
        if m:
            return int(m.group(1))
    m = re.match(r"(?:src-wiki-|SZDKLA\.)(\d+)", el.get(XML_ID) or "")
    return int(m.group(1)) if m else None


def _other_char(ch: str) -> str:
    return "x" if ch != "x" else "y"


def _unmarked(
    doc: etree._Element, pattern: str
) -> tuple[etree._Element, bool, str] | None:
    """The first text of an entry outside every passage that matches `pattern`.

    Returns the element holding the text, whether it is that element's tail,
    and the text; the text stands directly in a quote, so no seg encloses it.
    """
    for node in doc.xpath(
        f"//t:standOff//t:quote/text()[re:test(., '{pattern}')]", namespaces=NS
    ):
        return node.getparent(), node.is_tail, str(node)
    return None


def _set_text(owner: etree._Element, is_tail: bool, text: str) -> None:
    if is_tail:
        owner.tail = text
    else:
        owner.text = text


def source_char(doc: etree._Element) -> etree._Element | None:
    """One letter of Klawiter's text, outside any passage, is replaced."""
    found = _unmarked(doc, "[A-Za-z]")
    if found is None:
        return None
    owner, is_tail, text = found
    i = next(i for i, ch in enumerate(text) if ch.isalpha())
    _set_text(owner, is_tail, text[:i] + _other_char(text[i]) + text[i + 1 :])
    return owner


def resp_swapped(doc: etree._Element) -> etree._Element | None:
    """A value of the language model is ascribed to the rules, or the reverse."""
    el = _first(doc, f"{IMPRINT_VALUES}[@resp='#app-llm']")
    if el is None:
        el = _first(doc, f"{IMPRINT_VALUES}[@resp='#app-rules']")
    if el is None:
        return None
    el.set("resp", "#app-rules" if el.get("resp") == "#app-llm" else "#app-llm")
    return el


def ana_changed(doc: etree._Element) -> etree._Element | None:
    """A value's statement state is raised to confirmed, or lowered from it."""
    el = _first(doc, IMPRINT_VALUES)
    if el is None:
        return None
    el.set("ana", "#not-reviewed" if el.get("ana") == "#confirmed" else "#confirmed")
    return el


def source_wrong_seg(doc: etree._Element) -> etree._Element | None:
    """A value points to another passage of its own entry."""
    for el in doc.xpath(f"{IMPRINT_VALUES}[@source]", namespaces=NS):
        m = SEG_REF.fullmatch(el.get("source"))
        if not m:
            continue
        own = _first(doc, f"//t:seg[@xml:id='{m.group(1)}']")
        quote = next(a for a in own.iterancestors() if a.tag == f"{T}quote")
        # Another passage of the entry, neither inside this one nor around it.
        other = next(
            (
                s
                for s in quote.iter(f"{T}seg")
                if s not in own.iter() and own not in s.iter()
            ),
            None,
        )
        if other is not None:
            el.set("source", f"#{other.get(XML_ID)}")
            return el
    return None


def source_dangling(doc: etree._Element) -> etree._Element | None:
    """A value points to a passage that does not exist."""
    el = _first(doc, f"{IMPRINT_VALUES}[@source]")
    if el is None:
        return None
    el.set("source", f"#src-wiki-{_page(el)}-s9999")
    return el


def value_text(doc: etree._Element) -> etree._Element | None:
    """A value's text differs from the canonical value in its last character."""
    el = _first(doc, f"{IMPRINT_VALUES}[string-length(text()) > 0]")
    if el is None:
        return None
    last = el.text[-1]
    new = str((int(last) + 1) % 10) if last.isdigit() else _other_char(last)
    el.text = el.text[:-1] + new
    return el


def struct_dropped(doc: etree._Element) -> etree._Element | None:
    """A publication is left out together with its relation, as an exporter skipping it would."""
    structs = doc.xpath("//t:body//t:biblStruct", namespaces=NS)
    if not structs:
        return None
    struct = structs[1] if len(structs) > 1 else structs[0]
    sid = struct.get(XML_ID)
    struct.getparent().remove(struct)
    for rel in doc.xpath(f"//t:relation[@passive='#{sid}']", namespaces=NS):
        rel.getparent().remove(rel)
    return struct


def id_duplicated(doc: etree._Element) -> etree._Element | None:
    """Two passages of one entry carry the same xml:id."""
    quote = _first(doc, "//t:standOff//t:quote[count(.//t:seg) > 1]")
    if quote is None:
        return None
    segs = list(quote.iter(f"{T}seg"))
    segs[1].set(XML_ID, segs[0].get(XML_ID))
    return segs[1]


def producer_unknown(doc: etree._Element) -> etree._Element | None:
    """A value names a producer the profile does not know, declared so that its pointer resolves."""
    el = _first(doc, IMPRINT_VALUES)
    app_info = _first(doc, "//t:appInfo")
    if el is None or app_info is None:
        return None
    app = etree.SubElement(
        app_info, f"{T}application", ident="unknown-tool", version="1"
    )
    app.set(XML_ID, "app-unknown")
    etree.SubElement(app, f"{T}desc").text = "A producer outside the profile"
    el.set("resp", "#app-unknown")
    return el


def seg_unpointed(doc: etree._Element) -> etree._Element | None:
    """Unread text of an entry is marked as a passage, so it reads as read text."""
    found = _unmarked(doc, r"\w{3}")
    if found is None:
        return None
    owner, is_tail, text = found
    quote = owner.getparent() if is_tail else owner
    m = re.search(r"\w{3,}", text)
    seg = etree.Element(f"{T}seg")
    seg.set(XML_ID, f"{quote.get(XML_ID).removesuffix('-text')}-s9999")
    seg.text, seg.tail = m.group(), text[m.end() :]
    _set_text(owner, is_tail, text[: m.start()])
    quote.insert(quote.index(owner) + 1 if is_tail else 0, seg)
    return seg


def source_in_header(doc: etree._Element) -> etree._Element | None:
    """A source entry stands in the header, where it reads as the source of the file."""
    bibl = _first(doc, "//t:standOff/t:listBibl/t:bibl[@type='wikiPage']")
    source_desc = _first(doc, "//t:teiHeader//t:sourceDesc")
    if bibl is None or source_desc is None:
        return None
    source_desc.append(bibl)
    return bibl


def print_added(doc: etree._Element) -> etree._Element | None:
    """A print record joins the wiki export, valid in every other respect."""
    sources = _first(doc, "//t:standOff/t:listBibl[@type='sources']")
    wiki = _first(doc, "//t:standOff/t:listBibl/t:bibl[@type='wikiPage']")
    if sources is None or wiki is None:
        return None
    bibl = etree.SubElement(sources, f"{T}bibl", type="printEntry")
    bibl.set(XML_ID, "src-print-H-670")
    etree.SubElement(bibl, f"{T}idno", type="printRecord").text = "H/670"
    etree.SubElement(bibl, f"{T}idno", type="sha256").text = "0" * 64
    relations = _first(doc, "//t:standOff/t:listRelation")
    if relations is not None:
        etree.SubElement(
            relations,
            f"{T}relation",
            name="samePublicationAs",
            mutual=f"#src-print-H-670 #{wiki.get(XML_ID)}",
            resp="#app-concordance",
            ana="#proposed",
            n="claim-mutant",
        )
    return bibl


def imprint_emptied(doc: etree._Element) -> etree._Element | None:
    """An imprint loses all its parts."""
    imprint = _first(doc, "//t:body//t:imprint[*[@resp]]")
    if imprint is None:
        return None
    for child in list(imprint):
        imprint.remove(child)
    return imprint


def attribute_foreign(doc: etree._Element) -> etree._Element | None:
    """A value carries an attribute TEI admits and the profile does not (@cert of SZD dates)."""
    el = _first(doc, "//t:body//t:imprint/t:date[@when]")
    if el is None:
        el = _first(doc, IMPRINT_VALUES)
    if el is None:
        return None
    el.set("cert", "high")
    return el


def _bumped(text: str) -> str:
    """The text with its last character changed, a digit to the next digit."""
    if not text:
        return "x"
    last = text[-1]
    return text[:-1] + (
        str((int(last) + 1) % 10) if last.isdigit() else _other_char(last)
    )


def _alter(
    xpath: str, attr: str | None = None, change: Callable[[str], str] = _bumped
) -> Callable[[etree._Element], etree._Element | None]:
    """A mutation changing the text, or one attribute, of the first element at `xpath`."""

    def mutate(doc: etree._Element) -> etree._Element | None:
        el = _first(doc, xpath)
        if el is None:
            return None
        if attr is None:
            el.text = change(el.text or "")
        else:
            el.set(attr, change(el.get(attr) or ""))
        return el

    return mutate


CITATION = "//t:note[@type='printCitations']/t:idno"
AUTHOR_LINK = "//t:body//t:biblStruct//t:author[@ref]"
CONTAINER_TITLE = "//t:body//t:biblStruct[t:analytic]/t:monogr/t:title"


def _drop_with_relations(doc: etree._Element, records: list[etree._Element]) -> None:
    for rec in records:
        rid = rec.get(XML_ID)
        rec.getparent().remove(rec)
        for rel in doc.xpath(f"//t:relation[@passive='#{rid}']", namespaces=NS):
            rel.getparent().remove(rel)


def other_kind_left_out(doc: etree._Element) -> etree._Element | None:
    """The publications of a page not classified as an edition page are left out (E8)."""
    for kind in ("work-hub", "other", "undetermined"):
        for src in doc.xpath(
            f"//t:standOff/t:listBibl/t:bibl[@subtype='{kind}']", namespaces=NS
        ):
            page = src.get(XML_ID).removeprefix("src-wiki-")
            structs = doc.xpath(
                f"//t:body//t:biblStruct[starts-with(@xml:id, 'SZDKLA.{page}.')]",
                namespaces=NS,
            )
            if structs:
                _drop_with_relations(doc, structs)
                return src
    return None


def person_dropped(doc: etree._Element) -> etree._Element | None:
    """An author page's person is left out with its relation; its contributions stay."""
    person = _first(doc, "//t:standOff/t:listPerson/t:person")
    if person is None:
        return None
    _drop_with_relations(doc, [person])
    return person


def author_redirected(doc: etree._Element) -> etree._Element | None:
    """An author link points to its own contribution instead of the person; it still resolves."""
    el = _first(doc, AUTHOR_LINK)
    if el is None:
        return None
    struct = next(a for a in el.iterancestors() if a.tag == f"{T}biblStruct")
    el.set("ref", f"#{struct.get(XML_ID)}")
    return el


def author_dropped(doc: etree._Element) -> etree._Element | None:
    """A contribution loses the link to its author."""
    el = _first(doc, AUTHOR_LINK)
    if el is None:
        return None
    parent = el.getparent()
    parent.remove(el)
    return parent


def author_source_title(doc: etree._Element) -> etree._Element | None:
    """An author link points to the page title instead of the category its rule names."""
    el = _first(doc, f"{AUTHOR_LINK}[@source]")
    if el is None:
        return None
    el.set("source", re.sub(r"-cat\d+$", "-title", el.get("source")))
    return el


def co_imprint_dropped(doc: etree._Element) -> etree._Element | None:
    """The second imprint of a co-published monograph is dropped."""
    imprint = _first(doc, "//t:body//t:monogr[count(t:imprint) > 1]/t:imprint[2]")
    if imprint is None:
        return None
    parent = imprint.getparent()
    parent.remove(imprint)
    return parent


def link_producer_dropped(doc: etree._Element) -> etree._Element | None:
    """The statement who made one of the links is left out."""
    node = _first(doc, "//t:standOff/t:respons[@resp='#app-agents']")
    if node is None:
        return None
    parent = node.getparent()
    parent.remove(node)
    return parent


def link_overstated(doc: etree._Element) -> etree._Element | None:
    """A link the rule left a proposal is passed off as confirmed by it."""
    node = _first(doc, "//t:standOff/t:respons[@resp='#app-agents']")
    if node is None:
        return None
    node.set("resp", "#app-link-rule")
    node.set("ana", "#confirmed")
    return node


# id, the fault in a phrase, the mutation.
MUTATIONS: list[tuple[str, str, Callable[[etree._Element], etree._Element | None]]] = [
    ("source-char", "a letter of the source text altered", source_char),
    ("resp-swapped", "producer swapped between model and rules", resp_swapped),
    ("ana-changed", "statement state of a value changed", ana_changed),
    ("source-wrong-seg", "a value points to another passage", source_wrong_seg),
    ("source-dangling", "a value points to a missing passage", source_dangling),
    ("value-text", "a value's text altered", value_text),
    ("struct-dropped", "a publication and its relation left out", struct_dropped),
    ("id-duplicated", "an xml:id given twice", id_duplicated),
    ("producer-unknown", "a declared producer outside the profile", producer_unknown),
    ("seg-unpointed", "unread text marked as a passage", seg_unpointed),
    ("source-in-header", "a source entry moved into the header", source_in_header),
    ("print-added", "a print record in the wiki export", print_added),
    ("imprint-emptied", "an imprint without parts", imprint_emptied),
    ("attribute-foreign", "an attribute outside the profile", attribute_foreign),
    # Values, attributes and metadata outside the imprint, each the canonical data fix.
    ("textlang-text", "a language name altered", _alter("//t:body//t:textLang")),
    (
        "textlang-code",
        "a language code altered",
        _alter(
            "//t:body//t:textLang", "mainLang", lambda v: "fr" if v == "de" else "de"
        ),
    ),
    (
        "textlang-resp",
        "the producer of a language swapped",
        _alter("//t:body//t:textLang", "resp", lambda v: "#app-llm"),
    ),
    ("edition-text", "an edition statement altered", _alter("//t:body//t:edition")),
    ("series-title", "a series title altered", _alter("//t:body//t:series/t:title")),
    ("series-volume", "a series volume altered", _alter("//t:body//t:biblScope")),
    ("extent-text", "an extent altered", _alter("//t:body//t:measure")),
    (
        "extent-quantity",
        "a page count attribute altered",
        _alter("//t:body//t:measure[@quantity]", "quantity"),
    ),
    (
        "date-when",
        "the machine-readable year altered",
        _alter("//t:body//t:imprint/t:date[@when]", "when"),
    ),
    (
        "credit-role",
        "a credit role altered",
        _alter(
            "//t:body//t:persName",
            "role",
            lambda v: "translator" if v == "editor" else "editor",
        ),
    ),
    ("credit-label", "a credit label altered", _alter("//t:body//t:respStmt/t:resp")),
    (
        "record-link",
        "a publication linked to another record",
        _alter("//t:body//t:biblStruct", "corresp", lambda v: v + "0"),
    ),
    (
        "struct-ana",
        "a publication's review status altered",
        _alter("//t:body//t:biblStruct[@ana]", "ana", lambda v: "#confirmed"),
    ),
    (
        "relation-ana",
        "a describes relation marked confirmed",
        _alter("//t:relation[@name='describes']", "ana", lambda v: "#confirmed"),
    ),
    (
        "entry-title",
        "the page title of a source entry altered",
        _alter("//t:standOff/t:listBibl/t:bibl/t:title[string-length(text()) > 0]"),
    ),
    (
        "entry-page-id",
        "the page id of a source entry altered",
        _alter("//t:standOff//t:idno[@type='pageId']"),
    ),
    (
        "entry-revision",
        "the revision of a source entry altered",
        _alter("//t:standOff//t:idno[@type='revision']"),
    ),
    (
        "entry-kind",
        "the page kind of a source entry altered",
        _alter(
            "//t:standOff/t:listBibl/t:bibl[@subtype]",
            "subtype",
            lambda v: "work-hub" if v != "work-hub" else "other",
        ),
    ),
    (
        "entry-category",
        "a category of a source entry altered",
        _alter("//t:note[@type='categories']/t:seg"),
    ),
    ("citation-text", "a print citation altered", _alter(CITATION)),
    (
        "citation-resp",
        "the producer of a print citation swapped",
        _alter(CITATION, "resp", lambda v: "#app-llm"),
    ),
    (
        "citation-ana",
        "the state of a print citation altered",
        _alter(CITATION, "ana", lambda v: "#confirmed"),
    ),
    (
        "dump-checksum",
        "the checksum of the wiki dump altered",
        _alter("//t:sourceDesc/t:bibl/t:idno[@type='sha256']"),
    ),
    (
        "app-version",
        "an application version altered",
        _alter("//t:application[@xml:id='app-rules']", "version", lambda v: "0.1"),
    ),
    # Decisions E8 and E3: publications of every page kind, persons of author pages.
    (
        "other-kind-left-out",
        "the publications of a work hub or other page left out",
        other_kind_left_out,
    ),
    ("person-dropped", "an author page's person left out", person_dropped),
    (
        "person-name",
        "a person's name altered",
        _alter("//t:standOff/t:listPerson/t:person/t:persName"),
    ),
    (
        "person-link",
        "a person linked to another record",
        _alter("//t:standOff/t:listPerson/t:person", "corresp", lambda v: v + "0"),
    ),
    ("author-redirected", "an author link to the wrong record", author_redirected),
    ("author-dropped", "a contribution without its author link", author_dropped),
    (
        "author-source",
        "an author link pointing to the page title",
        author_source_title,
    ),
    (
        "author-resp",
        "the producer of an author link swapped",
        _alter(AUTHOR_LINK, "resp", lambda v: "#app-llm"),
    ),
    (
        "contribution-level",
        "a contribution's title made a monograph title",
        _alter("//t:body//t:analytic/t:title", "level", lambda v: "m"),
    ),
    ("container-title", "a container title altered", _alter(CONTAINER_TITLE)),
    (
        "contribution-pages",
        "the pages of a contribution altered",
        _alter("//t:body//t:monogr/t:biblScope[@unit='page']"),
    ),
    (
        "contribution-issue",
        "the issue of a contribution altered",
        _alter("//t:body//t:monogr/t:biblScope[@unit='issue']"),
    ),
    (
        "contribution-unit",
        "the number of a text in its volume made a number of an issue",
        _alter(
            "//t:body//t:monogr/t:biblScope[@unit='entry']", "unit", lambda v: "issue"
        ),
    ),
    # Milestone D2 structures: entryType, originals, reprints, seeAlso, translations,
    # co-imprints, seriesGloss, editorial notes, online refs, review flags, constituents.
    (
        "entry-type",
        "the entryType of a source entry altered",
        _alter(
            "//t:standOff/t:listBibl/t:bibl/t:note[@type='entryType']",
            change=lambda v: "other" if v != "other" else "fiction",
        ),
    ),
    (
        "original-title",
        "the originalTitle of a translation altered",
        _alter("//t:standOff//t:relatedItem[@type='original']/t:bibl/t:title"),
    ),
    (
        "reprint-text",
        "a reprint statement altered",
        _alter("//t:standOff//t:relatedItem[@type='reprint']/t:bibl"),
    ),
    (
        "translation-text",
        "a translation statement title altered",
        _alter("//t:standOff//t:relatedItem[@type='translation']//t:title[@resp]"),
    ),
    (
        "see-also-note",
        "a seeAlso note altered",
        _alter("//t:standOff//t:note[@type='seeAlso']"),
    ),
    (
        "pub-note-text",
        "an editorial note on a publication altered",
        _alter("//t:body//t:biblStruct/t:note[@type='editorial']"),
    ),
    (
        "online-target",
        "an online ref target URL altered",
        _alter(
            "//t:body//t:biblStruct/t:ref[@type='online']",
            "target",
            lambda v: v + "x",
        ),
    ),
    (
        "constituent-title",
        "a constituent contribution title altered",
        _alter("//t:body//t:relatedItem[@type='constituent']/t:bibl/t:title"),
    ),
    (
        "co-imprint-dropped",
        "the second imprint of a co-published work dropped",
        co_imprint_dropped,
    ),
    (
        "link-producer",
        "the producer of the Wikidata links left out",
        link_producer_dropped,
    ),
    (
        "link-overstated",
        "a proposed link passed off as confirmed by the rule",
        link_overstated,
    ),
    (
        "series-gloss",
        "a series gloss title altered",
        _alter("//t:body//t:series/t:title[@type='gloss']"),
    ),
    (
        "pub-review-flag",
        "a publication reviewFlag subtype altered",
        _alter("//t:body//t:biblStruct/t:note[@type='reviewFlag']", "subtype"),
    ),
]


def _failures(checks: list[dict]) -> dict[str, int]:
    return {c["id"]: c["measured"]["failed"] for c in checks if c["status"] == "fail"}


def run(
    doc_bytes: bytes, records: dict[int, dict], check: Check | None = None
) -> list[dict]:
    """Apply each mutation to a fresh copy of the export and name the checks that catch it.

    `check(raw, records)` returns the check dicts of `pipeline/acceptance.py`;
    by default its `check_export` with the profile schema and the header
    check and without tei_all.
    """
    if check is None:
        import acceptance  # noqa: PLC0415 - acceptance imports this module

        profile = acceptance._profile()
        meta = export_tei.load_dataset()["_meta"]

        def check(raw: bytes, recs: dict[int, dict]) -> list[dict]:
            return acceptance.check_export(raw, recs, profile=profile, meta=meta).checks

    base = _failures(check(doc_bytes, records))
    results = []
    for mid, fault, mutate in MUTATIONS:
        doc = etree.fromstring(doc_bytes)
        target = mutate(doc)
        result = {
            "id": mid,
            "fault": fault,
            "applied": target is not None,
            "page": _page(target) if target is not None else None,
            "caughtBy": [],
            "caught": False,
        }
        if target is not None:
            mutant = etree.tostring(doc, xml_declaration=True, encoding="utf-8")
            failed = _failures(check(mutant, records))
            result["caughtBy"] = [
                cid for cid, n in failed.items() if n > base.get(cid, 0)
            ]
            result["caught"] = bool(result["caughtBy"])
        results.append(result)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--pages", type=int, nargs="+")
    args = parser.parse_args()
    data = export_tei.load_dataset()
    records = {r["sourcePageId"]: r for r in export_tei.exported_pages(data)}
    if args.pages:
        records = {p: records[p] for p in args.pages}
    raw = export_tei.serialize(export_tei.build(args.pages))
    for res in run(raw, records):
        caught = ", ".join(res["caughtBy"]) or (
            "NOT CAUGHT" if res["applied"] else "not applied"
        )
        print(f"{res['id']:18s} page {res['page']}: {caught}")


if __name__ == "__main__":
    main()
