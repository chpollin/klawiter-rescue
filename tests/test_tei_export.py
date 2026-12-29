"""The TEI delivery profile: schema, pointers and provenance of page 212.

Page 212 is a single-publication page whose values were read by rule, among
them one from the page title and one from a category. The place of page 1168
came from the language model, so its record carries both producers.
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

import pytest

lxml_etree = pytest.importorskip("lxml.etree")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import acceptance  # noqa: E402
import export_tei  # noqa: E402

SCHEMA = ROOT / "docs" / "schema" / "klawiter-tei.rng"
TEI = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


@pytest.fixture(scope="module")
def doc():
    return lxml_etree.fromstring(export_tei.serialize(export_tei.build([212])))


TEI_ALL = ROOT / "data" / "cache" / "tei_all-4.12.0.rng"


def test_the_export_validates_against_tei_all(doc) -> None:
    if not TEI_ALL.is_file():
        pytest.skip("tei_all is fetched by pipeline/acceptance.py")
    schema = lxml_etree.RelaxNG(lxml_etree.parse(str(TEI_ALL)))
    assert schema.validate(doc), schema.error_log


def test_the_export_validates_against_the_profile_schema(doc) -> None:
    schema = lxml_etree.RelaxNG(lxml_etree.parse(str(SCHEMA)))
    assert schema.validate(doc), schema.error_log


def test_every_pointer_resolves_inside_the_document(doc) -> None:
    ids = {el.get(XML_ID) for el in doc.iter() if el.get(XML_ID)}
    for el in doc.iter():
        for attr in ("resp", "source", "ana", "active", "passive"):
            for pointer in (el.get(attr) or "").split():
                if (
                    attr == "passive"
                    and el.get("name") == "sameWorkAs"
                    and pointer.startswith("https://")
                ):
                    continue
                assert pointer.startswith("#") and pointer[1:] in ids, (
                    el.tag,
                    attr,
                    pointer,
                )


def test_each_value_names_its_producer_and_its_passage(doc) -> None:
    imprint = doc.find(f".//{TEI}imprint")
    publisher = imprint.find(f"{TEI}publisher")
    assert publisher.text == "Editura Ştiinţifică", (
        "the source spelling, not a normalised one"
    )
    assert publisher.get("resp") == "#app-rules"
    assert imprint.find(f"{TEI}date").get("resp") == "#app-rules"
    seg = doc.find(f".//{TEI}seg[@{XML_ID}='{publisher.get('source')[1:]}']")
    assert seg.text == "Editura Ştiinţifică", "the passage is the value's own words"
    # Values from page metadata point to the title and the category of the source entry.
    assert doc.find(f".//{TEI}monogr/{TEI}title").get("source") == "#src-wiki-212-title"
    assert doc.find(f".//{TEI}textLang").get("source") == "#src-wiki-212-cat1"


def test_a_value_from_the_language_model_names_it_beside_values_read_by_rule() -> None:
    page = lxml_etree.fromstring(export_tei.serialize(export_tei.build([1168])))
    imprint = page.find(f".//{TEI}imprint")
    place = imprint.find(f"{TEI}pubPlace")
    assert (place.text, place.get("resp")) == ("Nanjing", "#app-llm")
    assert imprint.find(f"{TEI}date").get("resp") == "#app-rules"
    seg = page.find(f".//{TEI}seg[@{XML_ID}='{place.get('source')[1:]}']")
    assert seg.text == "Nanjing"


def test_a_link_confirmed_by_the_rule_never_names_a_person() -> None:
    """Only the spelling the rule confirmed is confirmed, and by the rule alone."""
    auth = export_tei.load_authority_refs()
    paris = ("pubPlace", "Paris", "http://www.wikidata.org/entity/Q90")

    def producers(confirmed: set) -> dict:
        tei = export_tei.ET.fromstring(
            f'<TEI xmlns="{TEI[1:-1]}"><text><pubPlace ref="{paris[2]}">Paris</pubPlace>'
            f'<pubPlace ref="{paris[2]}">Lutetia</pubPlace></text><standOff/></TEI>'
        )
        stand_off = tei.find(f"{TEI}standOff")
        export_tei._link_responsibility(stand_off, tei, auth | {"confirmed": confirmed})
        return {
            r.get("match").split("'")[1]: (r.get("resp"), r.get("ana"))
            for r in stand_off
        }

    proposal = ("#app-agents", "#proposed")
    assert producers(set()) == {"Paris": proposal, "Lutetia": proposal}
    assert producers({paris}) == {
        "Paris": ("#app-link-rule", "#confirmed"),
        "Lutetia": proposal,
    }


def test_a_link_to_the_work_index_names_the_agents_that_proposed_it() -> None:
    page = lxml_etree.fromstring(export_tei.serialize(export_tei.build([9])))
    link = page.find(f".//{TEI}relation[@name='sameWorkAs']")
    assert (link.get("resp"), link.get("ana")) == ("#app-agents", "#proposed")
    assert page.find(f".//{TEI}application[@{XML_ID}='app-agents']") is not None


def test_the_source_text_survives_whole_and_unread_text_stays_unmarked(doc) -> None:
    quote = doc.find(f".//{TEI}quote")
    text = "".join(quote.itertext())
    assert text.startswith("Translated by Eugen Relgis. 248p.")
    assert text.endswith("See G 201, 491, 492]")
    marked = " ".join(seg.text for seg in quote.iter(f"{TEI}seg"))
    assert "Ardealul" not in marked and not re.search(r"\b491\b", marked)


def test_a_wiki_only_export_carries_no_print_record(doc) -> None:
    assert not doc.findall(f".//{TEI}bibl[@type='printEntry']")


# Decisions E8 and E3 of 2026-10-30: page 54 is a work hub whose layer reads 31
# editions, page 1605 an author page that cites one foreword, page 1818 an
# author page with eight contributions, four of them in a container. Page 3555
# is the author page of an unpublished lecture and has no contribution.
KINDS = [54, 1605, 1818, 3555]


@pytest.fixture(scope="module")
def kinds():
    return lxml_etree.fromstring(export_tei.serialize(export_tei.build(KINDS)))


def _structs(doc, page: int) -> list:
    return [
        s
        for s in doc.iterfind(f".//{TEI}body//{TEI}biblStruct")
        if s.get(XML_ID).startswith(f"SZDKLA.{page}.")
    ]


def _passage(doc, el) -> str:
    seg = doc.find(f".//{TEI}seg[@{XML_ID}='{el.get('source')[1:]}']")
    return "".join(seg.itertext())


def test_the_page_kinds_validate_against_both_schemas(kinds) -> None:
    profile = lxml_etree.RelaxNG(lxml_etree.parse(str(SCHEMA)))
    assert profile.validate(kinds), profile.error_log
    if TEI_ALL.is_file():
        tei_all = lxml_etree.RelaxNG(lxml_etree.parse(str(TEI_ALL)))
        assert tei_all.validate(kinds), tei_all.error_log


def test_a_work_hub_gives_the_publications_its_entry_yields(kinds) -> None:
    structs = _structs(kinds, 54)
    assert len(structs) == len(export_tei.load_layer(54)) == 31
    first = structs[0]
    assert first.get("corresp") == "klawiter:publication/54-1939-a"
    assert first.find(f"{TEI}analytic") is None
    assert first.find(f".//{TEI}author") is None, "a work hub names no author"
    date = first.find(f".//{TEI}imprint/{TEI}date")
    assert (date.get("when"), _passage(kinds, date)) == ("1939", "1939")
    passive = [
        r.get("passive")
        for r in kinds.iterfind(
            f".//{TEI}relation[@name='describes'][@active='#src-wiki-54']"
        )
    ]
    assert passive == [f"#{s.get(XML_ID)}" for s in structs]
    work_rels = kinds.findall(
        f".//{TEI}relation[@name='sameWorkAs'][@active='#src-wiki-54']"
    )
    assert len(work_rels) == 1
    assert work_rels[0].get("passive") == (
        "https://gams.uni-graz.at/o:szd.werkindex#SZDWRK.133"
    )
    assert work_rels[0].get("resp") == "#app-agents"
    assert work_rels[0].get("ana") == "#proposed"


def test_an_author_page_is_a_person_and_no_publication_of_its_own(kinds) -> None:
    person = kinds.find(
        f".//{TEI}listPerson/{TEI}person[@{XML_ID}='SZDKLA.3555.person']"
    )
    name = person.find(f"{TEI}persName")
    assert name.text == "Winternitz, Friederike von"
    assert name.get("source") == "#src-wiki-3555-title"
    assert person.get("corresp") == "klawiter:entry/3555"
    # The layer reads no contribution from page 3555, so none is invented from
    # its flat record, whose title is the person's name.
    assert export_tei.load_layer(3555) == []
    assert _structs(kinds, 3555) == []
    passive = [
        r.get("passive")
        for r in kinds.iterfind(f".//{TEI}relation[@active='#src-wiki-3555']")
    ]
    assert passive == ["#SZDKLA.3555.person"]


def test_a_plain_citation_is_a_contribution_in_its_volume(kinds) -> None:
    (foreword,) = _structs(kinds, 1605)
    assert foreword.find(f"{TEI}analytic/{TEI}author").get("ref") == (
        "#SZDKLA.1605.person"
    )
    assert foreword.find(f"{TEI}monogr/{TEI}imprint/{TEI}date").get("when") == "1998"
    assert foreword.find(f"{TEI}monogr/{TEI}title").text


def test_contributions_point_to_their_person_and_their_container(kinds) -> None:
    structs = _structs(kinds, 1818)
    assert len(structs) == 8
    for s in structs:
        authors = s.findall(f".//{TEI}author")
        assert [a.get("ref") for a in authors] == ["#SZDKLA.1818.person"]
        # The first category the page-kind rule names: Authors (Croatian).
        assert authors[0].get("source") == "#src-wiki-1818-cat1"
    article = next(s for s in structs if s.get("corresp").endswith("1818-1965-a"))
    title = article.find(f"{TEI}analytic/{TEI}title[@level='a']")
    assert title.text.startswith("Romain Rolland et Stefan Zweig. Les Années")
    monogr = article.find(f"{TEI}monogr")
    container = monogr.find(f"{TEI}title")
    assert container.get("level") is None, "journal or book, the layer does not say"
    assert (container.text, _passage(kinds, container)) == ("Filološki pregled",) * 2
    pages = monogr.find(f"{TEI}biblScope[@unit='page']")
    assert (pages.text, _passage(kinds, pages)) == ("(153)-180",) * 2
    assert monogr.find(f"{TEI}biblScope[@unit='issue']").text == "I-II"
    assert monogr.find(f"{TEI}imprint/{TEI}pubPlace").text == "Beograd"
    book = next(s for s in structs if s.get("corresp").endswith("1818-1970-a"))
    assert book.find(f"{TEI}analytic") is None
    assert book.find(f"{TEI}monogr/{TEI}author") is not None
    assert book.find(f"{TEI}monogr/{TEI}title").get("level") == "m"


def test_local_print_source_is_shared_by_distinct_proposals(monkeypatch) -> None:
    record = {"record": "I/A/12~2", "sha256": "a" * 64}

    def claim(ident: str, fingerprint: dict) -> dict:
        return {
            "id": ident,
            "subject": "I/A/12~2#1",
            "state": "proposed",
            "evidence": {"print": fingerprint},
        }

    claims = {212: [claim("claim:one", record)], 54: [claim("claim:two", record)]}
    monkeypatch.setattr(export_tei, "_load_claims", lambda pages: claims)
    doc = export_tei.build([212, 54], with_print=True)
    sources = doc.findall(f".//{TEI}bibl[@type='printEntry']")
    assert [source.get(XML_ID) for source in sources] == ["src-print-492f412f31327e32"]
    links = doc.findall(f".//{TEI}relation[@name='samePublicationAs']")
    assert [link.get("mutual") for link in links] == [
        "#src-print-492f412f31327e32 #src-wiki-212",
        "#src-print-492f412f31327e32 #src-wiki-54",
    ]
    assert {link.get("ana") for link in links} == {"#proposed"}
    profile = lxml_etree.RelaxNG(lxml_etree.parse(str(SCHEMA)))
    profile.assertValid(lxml_etree.fromstring(export_tei.serialize(doc)))

    claims[54] = [claim("claim:two", record | {"sha256": "b" * 64})]
    with pytest.raises(ValueError, match="conflicting print source"):
        export_tei.build([212, 54], with_print=True)


def test_the_first_spanish_translation_credits_an_organization() -> None:
    case = lxml_etree.fromstring(export_tei.serialize(export_tei.build([5746])))
    organization = case.find(f".//{TEI}orgName[@role='translator']")
    assert organization is not None
    assert organization.text == _passage(case, organization) == "the Editorial Juventud"
    assert case.find(f".//{TEI}persName[@role='translator']") is None
    assert case.find(f".//{TEI}imprint/{TEI}publisher") is None
    profile = lxml_etree.RelaxNG(lxml_etree.parse(str(SCHEMA)))
    assert profile.validate(case), profile.error_log


def test_field_ledger_has_no_pending_fields() -> None:
    pending = [
        (layer, field)
        for layer, fields in export_tei.FIELDS.items()
        for field, spec in fields.items()
        if spec[0] == "pending"
    ]
    assert pending == []


def test_d2_publication_and_page_structures_validate() -> None:
    # 6: pub.note; 9: imprints + translationStatements; 11: reprints; 23: review;
    # 29: container + pub.reviewFlags + seeAlso; 53: flat contentItems; 137: originalTitle; 336: online;
    # 2364: page.reviewFlags; 1695: seriesGloss.
    sample = [6, 9, 11, 23, 29, 53, 137, 336, 2364, 1695]
    case = lxml_etree.fromstring(export_tei.serialize(export_tei.build(sample)))
    profile = lxml_etree.RelaxNG(lxml_etree.parse(str(SCHEMA)))
    assert profile.validate(case), profile.error_log
    if TEI_ALL.is_file():
        tei_all = lxml_etree.RelaxNG(lxml_etree.parse(str(TEI_ALL)))
        assert tei_all.validate(case), tei_all.error_log

    # Gerechtigkeit published a review, not the book itself.
    s23 = next(
        s
        for s in _structs(case, 23)
        if s.get("corresp") == "klawiter:publication/23-1936-a"
    )
    assert s23.find(f"{TEI}analytic") is None
    assert s23.findtext(f"{TEI}monogr/{TEI}title") == (
        "Castellio gegen Calvin oder Ein Gewissen gegen die Gewalt"
    )
    s29 = next(
        s
        for s in _structs(case, 29)
        if s.get("corresp") == "klawiter:publication/29-1960-b"
    )
    assert s29.findtext(f"{TEI}analytic/{TEI}title") == (
        "Joseph Fouché. Bildnis eines politischen Menschen"
    )
    assert s29.find(f"{TEI}analytic/{TEI}author") is None
    assert s29.findtext(f"{TEI}monogr/{TEI}title") == "Ausgewählte Werke"

    # Co-publisher imprints (page 9): multiple <imprint> elements with <date> on the first.
    s9 = next(
        s
        for s in _structs(case, 9)
        if s.get("corresp") == "klawiter:publication/9-1967-a"
    )
    imprints = s9.findall(f"{TEI}monogr/{TEI}imprint")
    assert len(imprints) == 2
    assert imprints[0].find(f"{TEI}date") is not None
    assert imprints[1].find(f"{TEI}date") is None

    # seriesGloss (page 1695), editorial note (page 6), online ref (page 336), pub reviewFlag (page 29).
    assert (
        case.find(f".//{TEI}series/{TEI}title[@type='gloss']").text
        == "The Al-Hilal-Book"
    )
    assert case.find(f".//{TEI}biblStruct/{TEI}note[@type='editorial']") is not None
    assert (
        case.find(f".//{TEI}biblStruct/{TEI}ref[@type='online']")
        .get("target")
        .startswith("http")
    )
    assert (
        case.find(
            f".//{TEI}biblStruct/{TEI}note[@type='reviewFlag'][@subtype='missing-location']"
        )
        is not None
    )

    # Flat edition contentItems fallback (page 53).
    s53 = _structs(case, 53)[0]
    assert len(s53.findall(f"{TEI}relatedItem[@type='constituent']/{TEI}bibl")) >= 2

    # Page-level D2 structures on standOff source bibl.
    assert (
        case.find(
            f".//{TEI}bibl[@{XML_ID}='src-wiki-2364']/{TEI}note[@type='reviewFlag']"
        )
        is not None
    )
    assert (
        case.find(
            f".//{TEI}bibl[@{XML_ID}='src-wiki-137']/{TEI}relatedItem[@type='original']/{TEI}bibl/{TEI}title"
        )
        is not None
    )
    assert (
        len(
            case.findall(
                f".//{TEI}bibl[@{XML_ID}='src-wiki-11']/{TEI}relatedItem[@type='reprint']/{TEI}bibl"
            )
        )
        >= 1
    )
    assert (
        len(
            case.findall(
                f".//{TEI}bibl[@{XML_ID}='src-wiki-9']/{TEI}relatedItem[@type='translation']/{TEI}biblStruct"
            )
        )
        >= 1
    )
    assert (
        case.find(f".//{TEI}bibl[@{XML_ID}='src-wiki-29']/{TEI}note[@type='seeAlso']")
        is not None
    )
    assert (
        case.find(f".//{TEI}bibl[@{XML_ID}='src-wiki-29']/{TEI}note[@type='entryType']")
        is not None
    )


def test_year_raw_without_year_emits_date_without_when() -> None:
    rec = {
        "sourcePageId": 99999,
        "@id": "klawiter:entry/99999",
        "title": "Test",
        "wikiPageKind": "edition-page",
        "entryType": "fiction",
        "fullBibliographicEntry": "Wien: Verlag, 1900s.",
        "categories": [],
        "revisionDates": {},
        "review": {"fieldStates": {}},
        "fieldEvidence": {},
        "_provenance": {"title": "regex"},
    }
    pub = {
        "id": "klawiter:publication/99999-1900s-a",
        "title": "Test",
        "year": None,
        "yearRaw": "1900s",
        "places": ["Wien"],
        "publisher": "Verlag",
        "reviewStatus": "proposed",
        "provenance": {
            "title": "regex",
            "yearRaw": "regex",
            "places": "regex",
            "publisher": "regex",
        },
        "valueSpans": {"yearRaw": [{"textStart": 14, "textEnd": 19, "value": "1900s"}]},
    }
    meta = {"version": "1", "sourceDump": {"sha256": "0" * 64, "file": "test.sql"}}
    doc = lxml_etree.fromstring(
        export_tei.serialize(
            export_tei.render_records([rec], meta, {}, lambda _: [pub])
        )
    )
    date = doc.find(f".//{TEI}imprint/{TEI}date")
    assert date is not None
    assert date.text == "1900s"
    assert date.get("when") is None
    profile = lxml_etree.RelaxNG(lxml_etree.parse(str(SCHEMA)))
    assert profile.validate(doc), profile.error_log


def test_edition_id_register_is_valid_and_fail_fast() -> None:
    import json

    editions = export_tei.load_edition_ids()
    # 5054 identifiers were delivered on 2026-12-18; the register only grows.
    assert len(editions) >= 5054
    assert len(set(editions.values())) == len(editions)
    pilot = json.loads(
        (ROOT / "data" / "provenance" / "szd-pilot-edition-ids.json").read_text(
            encoding="utf-8"
        )
    )["editionIds"]
    assert len(pilot) == 33
    for corresp, eid in pilot.items():
        assert editions[corresp] == eid

    rec = {
        "sourcePageId": 99999,
        "@id": "klawiter:entry/99999",
        "title": "Unregistered",
        "wikiPageKind": "edition-page",
        "entryType": "fiction",
        "fullBibliographicEntry": "Wien: Verlag, 1930.",
        "categories": [],
        "revisionDates": {},
        "review": {"fieldStates": {}},
        "fieldEvidence": {},
        "_provenance": {"title": "regex"},
    }
    meta = {"version": "1", "sourceDump": {"sha256": "0" * 64, "file": "test.sql"}}
    with pytest.raises(KeyError, match="missing edition ID in register"):
        export_tei.render_records([rec], meta, {}, lambda _: [], edition_ids=editions)


def test_authority_refs_and_honest_provenance(doc, kinds) -> None:
    # The person the operator assigned on page 212 precedes the agents' Wikidata proposal.
    relgis = doc.find(f".//{TEI}persName[@role='translator']")
    assert relgis is not None
    assert relgis.get("ref") == "https://gams.uni-graz.at/o:szd.personen#SZDPER.1153"
    assert relgis.get("ana") != "#confirmed"

    # Who made the links is stated once for each linked spelling.
    stated = {
        (r.get("match"), r.get("resp"), r.get("ana")) for r in doc.iter(f"{TEI}respons")
    }
    assert (
        "//persName[. = 'Eugen Relgis']/@ref[. = 'https://gams.uni-graz.at/o:szd.personen#SZDPER.1153']",
        "#app-editor",
        "#confirmed",
    ) in stated
    assert {pair[1:] for pair in stated} <= {
        ("#app-editor", "#confirmed"),
        ("#app-link-rule", "#confirmed"),
        ("#app-agents", "#proposed"),
    }

    # Page 1818 has Beograd (verified location in location-decisions.json).
    beograd = next(
        el for el in kinds.iterfind(f".//{TEI}pubPlace") if el.text == "Beograd"
    )
    assert beograd.get("ref") == "http://www.wikidata.org/entity/Q3711"
    assert beograd.get("ana") != "#confirmed"

    # Contested locations (Tyresö, Kuwait) are excluded from authority @ref.
    auth = export_tei.load_authority_refs()
    assert "Tyresö" not in auth["locations"]
    assert "Kuwait" not in auth["locations"]
    assert len(auth["locations"]) == 356
    assert len(auth["publishers"]) == 33
    assert len(auth["persons"]) == 25
    assert len(auth["works"]) == 58


def test_pages_with_more_than_31_publications_export_every_publication() -> None:
    """Pages 35, 36 and 279 each exceed 31 publications; none may be truncated."""
    pages = [35, 36, 279]
    doc = lxml_etree.fromstring(export_tei.serialize(export_tei.build(pages)))
    for page in pages:
        layer = export_tei.load_layer(page)
        assert len(layer) > 31, f"expected page {page} to have >31 publications"
        structs = _structs(doc, page)
        assert len(structs) == len(layer), (
            f"page {page}: exported {len(structs)} != {len(layer)}"
        )
        assert [s.get("corresp") for s in structs] == [p["id"] for p in layer]
        # Spot-check the 32nd and final publication and their describes relations.
        for idx in (31, len(layer) - 1):
            pub_id = structs[idx].get(XML_ID)
            rel = doc.find(
                f".//{TEI}relation[@name='describes']"
                f"[@active='#src-wiki-{page}'][@passive='#{pub_id}']"
            )
            assert rel is not None, f"missing describes relation for {pub_id}"


def test_new_publications_take_the_next_number_and_keep_the_old_ones() -> None:
    frozen = {"klawiter:publication/7-1990-a": "SZDKLA.7.2"}
    register = export_tei.extended_register(
        frozen,
        [
            "klawiter:publication/7-1948-a",
            "klawiter:publication/7-1990-a",
            "klawiter:publication/8-undated-a",
        ],
    )
    assert register == frozen | {
        "klawiter:publication/7-1948-a": "SZDKLA.7.3",
        "klawiter:publication/8-undated-a": "SZDKLA.8.1",
    }


def test_a_registered_identifier_without_a_publication_is_reported() -> None:
    root = export_tei.build([212])
    held = {el.get(XML_ID) for el in root.iter(f"{TEI}biblStruct")}
    frozen = {name: name for name in held}
    assert export_tei.lost_identifiers(root, frozen) == []
    assert export_tei.lost_identifiers(root, frozen | {"x": "SZDKLA.586.1"}) == [
        "SZDKLA.586.1"
    ]


def test_schema_parts_hold_every_item_and_show_a_late_fault(kinds, monkeypatch) -> None:
    monkeypatch.setattr(acceptance, "PART_ITEMS", 2)
    doc = copy.deepcopy(kinds)
    # The lists of places and organisations stand in the delivery file only.
    paths = [p for p in acceptance.LONG_LISTS if doc.find(p) is not None]
    assert len(paths) >= 4
    items = [el for path in paths for el in doc.find(path)]
    seen = {
        lxml_etree.tostring(el, with_tail=False)
        for part in acceptance._schema_parts(doc)
        for path in paths
        for el in part.find(path)
    }
    assert seen == {lxml_etree.tostring(el, with_tail=False) for el in items}

    profile = acceptance._profile()
    check = acceptance._schema_check("x", "x", "x", profile, doc)
    assert check["status"] == "pass"
    for path in paths:
        broken = copy.deepcopy(doc)
        broken.find(path)[-1].set("unknown", "x")
        check = acceptance._schema_check("x", "x", "x", profile, broken)
        assert check["status"] == "fail", path
