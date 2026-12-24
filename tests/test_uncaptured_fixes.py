"""Real-record regression tests for overlooked fields recovered in Aufgabe 2.

Every test reads an actual source text from the wiki dump (via stage 02 or
verbatim excerpts) and asserts that the reading rule captures the existing
data-model field rather than leaving it only in unparsed full text.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

from lib.publications import (  # noqa: E402
    build_page_publications,
    load_attested_places,
)
from lib.value_spans import display_form  # noqa: E402

STAGE_02 = ROOT / "data/intermediate/02_encoding_fixed.csv"


@pytest.fixture(scope="module")
def attested() -> set[str]:
    return load_attested_places()


@pytest.fixture(scope="module")
def stage02_rows() -> dict[int, dict]:
    if not STAGE_02.is_file():
        pytest.skip("stage 02 CSV not built")
    csv.field_size_limit(10**7)
    rows: dict[int, dict] = {}
    with STAGE_02.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rows[int(row["page_id"])] = row
    return rows


def _build(rows: dict[int, dict], page_id: int, attested: set[str]) -> dict:
    row = rows[page_id]
    text = row["content"]
    cats = []
    for line in text.splitlines():
        if "[[Category:" in line:
            start = line.find("[[Category:") + len("[[Category:")
            end = line.find("]]", start)
            if end > start:
                cats.append(line[start:end])
    layer = build_page_publications(
        page_id=page_id,
        text=text,
        page_title=row["page_title"],
        categories=cats,
        attested_places=attested,
    )
    assert layer is not None, f"expected publication layer on page {page_id}"
    return layer


def test_contains_heading_and_nodot_extent_on_page_6527(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 6527 uses '466p' (no trailing dot) and '''Contains:''' with two <lst> blocks."""
    layer = _build(stage02_rows, 6527, attested)
    pub0, pub1 = layer["publications"][0], layer["publications"][1]
    assert pub0.get("extent", {}).get("numbered") == 466
    assert pub1.get("extent", {}).get("numbered") == 469
    titles0 = [c["title"] for c in pub0.get("contributions", [])]
    assert "Entkettung" in titles0
    assert "An die Zukunft" in titles0
    assert len(pub0.get("contributions", [])) == 9


def test_localized_contents_heading_and_plain_online_note_on_page_5167(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 5167 uses '''Mục lục [Contents]:''' and a plain-text online note line."""
    layer = _build(stage02_rows, 5167, attested)
    pub = layer["publications"][0]
    contribs = pub.get("contributions", [])
    assert len(contribs) == 6
    assert contribs[0]["title"] == "Nỗi sợ"
    assert contribs[0]["pageStart"] == 5
    assert contribs[0]["pageEnd"] == 73
    assert (
        pub.get("online", {}).get("note") == "Title page and contents published online"
    )


def test_plain_contents_and_outside_credits_and_unknown_pages_on_page_4992(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 4992 has plain 'Contents:', 'pp. ??', and credits outside brackets."""
    layer = _build(stage02_rows, 4992, attested)
    pub0, pub1 = layer["publications"][0], layer["publications"][1]
    c0 = pub0.get("contributions", [])
    assert len(c0) == 7
    assert c0[0]["title"] == "Murabbiya"
    assert c0[0].get("pages") == "??"
    assert "pageStart" not in c0[0]
    assert c0[0].get("note") == "Die Gouvernante"
    assert any(
        cr["role"] == "translator" and cr["name"] == "Sharif Tolibov"
        for cr in c0[0].get("credits", [])
    )
    # Second edition uses non-bold 'Contents:'
    c1 = pub1.get("contributions", [])
    assert len(c1) == 7
    assert c1[0]["title"] == "Murabbiya"


def test_roman_numeral_contribution_pages_and_coimprint_spans_on_page_912(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 912 has Roman-numeral contribution pages and repeated 'New York' in co-imprints."""
    layer = _build(stage02_rows, 912, attested)
    pub = layer["publications"][0]
    by_title = {c["title"]: c for c in pub.get("contributions", [])}
    assert by_title["Table of Contents"].get("pages") == "vii-viii"
    assert "pageStart" not in by_title["Table of Contents"]
    assert by_title["Introduction"].get("pages") == "xi-xv"
    # Co-imprint sub-regions resolve both 'New York' places without gap='repeated'
    imprint_spans = pub.get("valueSpans", {}).get("imprints", [])
    ny_spans = [s for s in imprint_spans if s["value"] == "New York"]
    assert len(ny_spans) == 2
    assert all("textStart" in s and "gap" not in s for s in ny_spans)
    assert ny_spans[0]["textStart"] != ny_spans[1]["textStart"]


def test_mixed_roman_to_arabic_pages_do_not_invent_arabic_start_on_page_94(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 94 has 'Erasmus [XI chapters], pp. (vi)-170'; pages is kept without false pageStart=170."""
    layer = _build(stage02_rows, 94, attested)
    pub = layer["publications"][0]
    erasmus = [c for c in pub.get("contributions", []) if c["title"] == "Erasmus"]
    assert erasmus
    assert erasmus[0].get("pages") == "(vi)-170"
    assert "pageStart" not in erasmus[0]
    assert "pageEnd" not in erasmus[0]


def test_nodot_extent_with_trailing_slash_and_comma(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Pages 40 ('212/(1)p,') and 413-2005-d ('187p,') capture extent."""
    layer40 = _build(stage02_rows, 40, attested)
    assert layer40["publications"][0].get("extent", {}).get("numbered") == 212
    layer413 = _build(stage02_rows, 413, attested)
    pub413 = next(
        p
        for p in layer413["publications"]
        if p["id"] == "klawiter:publication/413-2005-d"
    )
    assert pub413.get("extent", {}).get("numbered") == 187


def test_published_online_plain_note_on_page_1685(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 1685-2003-a has 'Published online:' directly above the URL."""
    layer = _build(stage02_rows, 1685, attested)
    pub = next(
        p
        for p in layer["publications"]
        if p["id"] == "klawiter:publication/1685-2003-a"
    )
    assert pub.get("online", {}).get("note") == "Published online"
    note_spans = [
        s
        for s in pub.get("valueSpans", {}).get("online", [])
        if s.get("part") == "note"
    ]
    assert note_spans and "textStart" in note_spans[0]
    # Verify span maps cleanly into display text
    disp = display_form(stage02_rows[1685]["content"]).text
    s0 = note_spans[0]
    assert disp[s0["textStart"] : s0["textEnd"]] == "Published online"
