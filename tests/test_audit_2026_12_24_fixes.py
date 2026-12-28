"""Real-record regression tests for parser defects found in the 2026-12-24 blind audit."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

from lib.patterns import find_location, find_translator  # noqa: E402
from lib.publications import (  # noqa: E402
    statement_bindings,
)


def test_double_p_unnumbered_extent_on_page_792(build_layer) -> None:
    """Page 792-2005-a states '261p/(3)p.' and must not truncate to '261p'."""
    layer = build_layer(792)
    pub = next(
        p for p in layer["publications"] if p["id"] == "klawiter:publication/792-2005-a"
    )
    assert pub.get("extent") == {"raw": "261p/(3)p.", "numbered": 261, "unnumbered": 3}


def test_review_of_book_does_not_leak_extent_or_translator_on_page_4490(
    build_layer,
) -> None:
    """Page 4490 is a newspaper review ('This is a review of ...'); reviewed book fields stay out."""
    layer = build_layer(4490)
    pub = layer["publications"][0]
    assert "extent" not in pub
    assert not pub.get("credits")


def test_bracketed_film_coimprints_split_cleanly_on_page_3563(build_layer) -> None:
    """Page 3563 header 'Ring-Film [Wien] / Kammerspiel-Film [Hamburg]' yields both imprints."""
    layer = build_layer(3563)
    pub = layer["publications"][0]
    assert pub.get("imprints") == [
        {"publisher": "Ring-Film", "place": "Wien"},
        {"publisher": "Kammerspiel-Film", "place": "Hamburg"},
    ]
    assert pub.get("places") == ["Wien", "Hamburg"]
    assert pub.get("publisher") == "Ring-Film"


def test_see_reference_does_not_become_container_on_page_323(build_layer) -> None:
    """Page 323 has a book followed by '''See:''' ... in ''Börsenblatt...''; no container."""
    layer = build_layer(323)
    pub = layer["publications"][0]
    assert "container" not in pub


def test_source_citation_does_not_override_place_and_translator_on_page_1660(
    source_row,
) -> None:
    """Page 1660 is Locarno (2009) by Mattia Montavani; 'Source: ... Frankfurt am Main' stays out."""
    text = source_row(1660)["content"]
    loc = find_location(text)
    assert loc is not None and loc[0] == "Locarno"
    tr = find_translator(text)
    assert tr is not None and tr[0] == "Mattia Montavani"
    bindings = statement_bindings(text)
    assert "Locarno" in bindings["places"]
    assert "Frankfurt am Main" not in bindings["places"]
    assert bindings["translator"] == "Mattia Montavani"
