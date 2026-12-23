"""Real-record regression tests for Aufgabe 1 contradiction fixes.

Every test reads complete Wiki texts from stage 02 and asserts the reading the
source documents. Each defect class fails before the corresponding rule fix.
"""

from __future__ import annotations

import pytest
from lib.patterns import (
    extract_location,
    extract_page_count,
    extract_publisher,
)
from lib.publications import (
    build_page_publications,
    load_attested_places,
    unbound_flat_fields,
)
from lib.wiki_parser import extract_categories


@pytest.fixture(scope="module")
def rows_by_id(source_rows) -> dict[int, dict]:
    return {int(row["page_id"]): row for row in source_rows}


@pytest.fixture(scope="module")
def attested() -> set[str]:
    return load_attested_places()


def _pubs(rows_by_id: dict[int, dict], attested: set[str], page_id: int) -> list[dict]:
    row = rows_by_id[page_id]
    text = row["content"]
    categories, _ = extract_categories(text)
    layer = build_page_publications(
        page_id, text, row["page_title"], categories, attested
    )
    return layer["publications"]


# 1. Multi-volume sets must not inherit Volume 1's extent.


@pytest.mark.parametrize("page_id", [9, 94, 98, 783, 1925, 2506])
def test_multivolume_set_does_not_inherit_first_volume_extent(
    rows_by_id, attested, page_id
) -> None:
    pubs = _pubs(rows_by_id, attested, page_id)
    assert "extent" not in pubs[0], f"page {page_id}: got {pubs[0].get('extent')}"


def test_single_volume_numbered_item_keeps_its_extent(rows_by_id, attested) -> None:
    # Page 928 opens with '''[1]'''. ''Dvadescet...''. 61p. (not a multi-volume set).
    pubs = _pubs(rows_by_id, attested, 928)
    assert pubs[0]["extent"] == {"raw": "61p.", "numbered": 61}


# 2. Two-volume extents joined by "and" ("960p. and 1010p.").


def test_two_volume_extent_with_and_is_parsed_whole(rows_by_id, attested) -> None:
    pubs_75 = _pubs(rows_by_id, attested, 75)
    pub_1964 = next(p for p in pubs_75 if p.get("year") == 1964)
    assert pub_1964["extent"] == {
        "raw": "960p. and 1010p.",
        "numbered": 1970,
        "volumes": [{"numbered": 960}, {"numbered": 1010}],
    }

    pubs_271 = _pubs(rows_by_id, attested, 271)
    pub_271 = next(
        p
        for p in pubs_271
        if (p.get("extent") or {}).get("raw") == "285/(3)p. and 528/(4)p."
    )
    assert pub_271["extent"] == {
        "raw": "285/(3)p. and 528/(4)p.",
        "numbered": 813,
        "unnumbered": 7,
        "volumes": [
            {"numbered": 285, "unnumbered": 3},
            {"numbered": 528, "unnumbered": 4},
        ],
    }


# 3. Multi-section Arabic slash pagination ("8/343/9p.", "(1)/627/37/(1)p.").


def test_multi_section_slash_pagination_keeps_all_arabic_sections(
    rows_by_id, attested
) -> None:
    pubs_824 = _pubs(rows_by_id, attested, 824)
    pub_1947 = next(p for p in pubs_824 if p.get("year") == 1947)
    assert pub_1947["extent"] == {"raw": "8/343/9p.", "numbered": 343}
    pub_1928 = next(p for p in pubs_824 if p.get("year") == 1928)
    assert pub_1928["extent"] == {
        "raw": "8/342/(1)p.",
        "numbered": 342,
        "unnumbered": 1,
    }
    # Page 409 ("1/97p.") keeps raw="1/97p." and numbered=97 (matching wiki_ground_truth).
    pubs_409 = _pubs(rows_by_id, attested, 409)
    assert pubs_409[0]["extent"] == {"raw": "1/97p.", "numbered": 97}
    # Flat page 2525: "(1)/627/37/(1)p." -> main body 627 (not 37).
    assert extract_page_count(rows_by_id[2525]["content"]) == 627


# 4. Foreign Contents or non-contents lists must not attach as contributions.


def test_contents_after_see_reference_do_not_attach_to_parent(
    rows_by_id, attested
) -> None:
    pubs_813 = _pubs(rows_by_id, attested, 813)
    titles_813 = [c["title"] for c in pubs_813[0].get("contributions", [])]
    assert "Dostoievski" in titles_813
    assert not any("No. 27" in t for t in titles_813)

    pubs_6862 = _pubs(rows_by_id, attested, 6862)
    titles_6862 = [c["title"] for c in pubs_6862[0].get("contributions", [])]
    assert "L'éducateur de la liberté" in titles_6862
    assert "Der Erzieher zur Freiheit" not in titles_6862


def test_non_contents_reprint_and_also_printed_headings_end_contents(
    rows_by_id, attested
) -> None:
    pubs_6369 = _pubs(rows_by_id, attested, 6369)
    titles_6369 = [c["title"] for c in pubs_6369[0].get("contributions", [])]
    assert any("Der Tod der Liebenden" in t for t in titles_6369)
    assert not any("Zeiten und Schicksale" in t for t in titles_6369)

    pubs_3178 = _pubs(rows_by_id, attested, 3178)
    titles_3178 = [c["title"] for c in pubs_3178[0].get("contributions", [])]
    assert "Autobiographie des Dichters" in titles_3178
    assert not any("Baden-Badener" in t for t in titles_3178)
    assert not any("Autobiographische Notiz" in t for t in titles_3178)


def test_metadata_lists_under_plays_are_not_contributions(rows_by_id, attested) -> None:
    pubs_796 = _pubs(rows_by_id, attested, 796)
    drei_dramen = next(p for p in pubs_796 if p.get("title") == "Drei Dramen")
    assert not any(
        "Erdgeist" in c.get("title", "") for c in drei_dramen.get("contributions", [])
    )


# 5. editionStatement must not be duplicated into note on the same span.


def test_edition_statement_is_not_duplicated_as_series_note(
    rows_by_id, attested
) -> None:
    pubs_4251 = _pubs(rows_by_id, attested, 4251)
    pub_1996 = next(p for p in pubs_4251 if p.get("year") == 1996)
    assert pub_1996["editionStatement"] == "Newly revised edition"
    assert "note" not in pub_1996


# 6. Flat pages with undated bold headers or undated imprints.


def test_flat_undated_header_and_imprint_bindings(rows_by_id) -> None:
    text_4563 = rows_by_id[4563]["content"]
    pub_4563 = extract_publisher(text_4563)
    loc_4563 = extract_location(text_4563)
    assert pub_4563 == "Kānūn-i Maʿrifat"
    assert loc_4563 == "Tihrān"
    assert not unbound_flat_fields(
        text_4563, {"publisher": pub_4563, "location": loc_4563}
    )

    text_2444 = rows_by_id[2444]["content"]
    pub_2444 = extract_publisher(text_2444)
    loc_2444 = extract_location(text_2444)
    assert pub_2444 == "Deutsche Blindenstudienanstalt"
    assert loc_2444 == "Marburg"
    assert not unbound_flat_fields(
        text_2444, {"publisher": pub_2444, "location": loc_2444}
    )
