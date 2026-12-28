"""Real-record regression tests for overlooked fields recovered in Aufgabe 2.

Every test reads an actual source text from the wiki dump (via stage 02 or
verbatim excerpts) and asserts that the reading rule captures the existing
data-model field rather than leaving it only in unparsed full text.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

from lib.value_spans import display_form  # noqa: E402


def test_contains_heading_and_nodot_extent_on_page_6527(build_layer) -> None:
    """Page 6527 uses '466p' (no trailing dot) and '''Contains:''' with two <lst> blocks."""
    layer = build_layer(6527)
    pub0, pub1 = layer["publications"][0], layer["publications"][1]
    assert pub0.get("extent", {}).get("numbered") == 466
    assert pub1.get("extent", {}).get("numbered") == 469
    titles0 = [c["title"] for c in pub0.get("contributions", [])]
    assert "Entkettung" in titles0
    assert "An die Zukunft" in titles0
    assert len(pub0.get("contributions", [])) == 9


def test_localized_contents_heading_and_plain_online_note_on_page_5167(
    build_layer,
) -> None:
    """Page 5167 uses '''Mục lục [Contents]:''' and a plain-text online note line."""
    layer = build_layer(5167)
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
    build_layer,
) -> None:
    """Page 4992 has plain 'Contents:', 'pp. ??', and credits outside brackets."""
    layer = build_layer(4992)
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
    build_layer,
) -> None:
    """Page 912 has Roman-numeral contribution pages and repeated 'New York' in co-imprints."""
    layer = build_layer(912)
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
    build_layer,
) -> None:
    """Page 94 has 'Erasmus [XI chapters], pp. (vi)-170'; pages is kept without false pageStart=170."""
    layer = build_layer(94)
    pub = layer["publications"][0]
    erasmus = [c for c in pub.get("contributions", []) if c["title"] == "Erasmus"]
    assert erasmus
    assert erasmus[0].get("pages") == "(vi)-170"
    assert "pageStart" not in erasmus[0]
    assert "pageEnd" not in erasmus[0]


def test_nodot_extent_with_trailing_slash_and_comma(build_layer) -> None:
    """Pages 40 ('212/(1)p,') and 413-2005-d ('187p,') capture extent."""
    layer40 = build_layer(40)
    assert layer40["publications"][0].get("extent", {}).get("numbered") == 212
    layer413 = build_layer(413)
    pub413 = next(
        p
        for p in layer413["publications"]
        if p["id"] == "klawiter:publication/413-2005-d"
    )
    assert pub413.get("extent", {}).get("numbered") == 187


def test_published_online_plain_note_on_page_1685(build_layer, source_row) -> None:
    """Page 1685-2003-a has 'Published online:' directly above the URL."""
    layer = build_layer(1685)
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
    disp = display_form(source_row(1685)["content"]).text
    s0 = note_spans[0]
    assert disp[s0["textStart"] : s0["textEnd"]] == "Published online"
