"""Real-record regression tests for parser defects found in the 2026-12-24 blind audit."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

from lib.patterns import find_location, find_translator  # noqa: E402
from lib.publications import (  # noqa: E402
    build_page_publications,
    load_attested_places,
    statement_bindings,
)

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


def test_double_p_unnumbered_extent_on_page_792(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 792-2005-a states '261p/(3)p.' and must not truncate to '261p'."""
    layer = _build(stage02_rows, 792, attested)
    pub = next(
        p for p in layer["publications"] if p["id"] == "klawiter:publication/792-2005-a"
    )
    assert pub.get("extent") == {"raw": "261p/(3)p.", "numbered": 261, "unnumbered": 3}


def test_review_of_book_does_not_leak_extent_or_translator_on_page_4490(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 4490 is a newspaper review ('This is a review of ...'); reviewed book fields stay out."""
    layer = _build(stage02_rows, 4490, attested)
    pub = layer["publications"][0]
    assert "extent" not in pub
    assert not pub.get("credits")


def test_bracketed_film_coimprints_split_cleanly_on_page_3563(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 3563 header 'Ring-Film [Wien] / Kammerspiel-Film [Hamburg]' yields both imprints."""
    layer = _build(stage02_rows, 3563, attested)
    pub = layer["publications"][0]
    assert pub.get("imprints") == [
        {"publisher": "Ring-Film", "place": "Wien"},
        {"publisher": "Kammerspiel-Film", "place": "Hamburg"},
    ]
    assert pub.get("places") == ["Wien", "Hamburg"]
    assert pub.get("publisher") == "Ring-Film"


def test_see_reference_does_not_become_container_on_page_323(
    stage02_rows: dict[int, dict], attested: set[str]
) -> None:
    """Page 323 has a book followed by '''See:''' ... in ''Börsenblatt...''; no container."""
    layer = _build(stage02_rows, 323, attested)
    pub = layer["publications"][0]
    assert "container" not in pub


def test_source_citation_does_not_override_place_and_translator_on_page_1660(
    stage02_rows: dict[int, dict],
) -> None:
    """Page 1660 is Locarno (2009) by Mattia Montavani; 'Source: ... Frankfurt am Main' stays out."""
    text = stage02_rows[1660]["content"]
    loc = find_location(text)
    assert loc is not None and loc[0] == "Locarno"
    tr = find_translator(text)
    assert tr is not None and tr[0] == "Mattia Montavani"
    bindings = statement_bindings(text)
    assert "Locarno" in bindings["places"]
    assert "Frankfurt am Main" not in bindings["places"]
    assert bindings["translator"] == "Mattia Montavani"
