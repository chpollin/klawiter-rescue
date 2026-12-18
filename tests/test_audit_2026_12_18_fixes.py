"""Regression tests for the 2026-12-18 Wiki extraction audit fixes."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest
from lib.editions import parse_header_line
from lib.patterns import (
    credited_name,
    extract_language_from_title,
    find_translator,
    find_year,
)
from lib.publications import (
    _split_imprint,
    _title,
    build_page_publications,
    load_attested_places,
)
from lib.value_spans import display_form, entry_holds, record_evidence
from lib.wiki_parser import extract_categories

parse_entries = importlib.import_module("03_parse_entries")
PUBLICATIONS_DIR = Path(__file__).parent.parent / "docs" / "data" / "publications"


def _pub_file(page_id: int) -> dict:
    return json.loads(
        (PUBLICATIONS_DIR / f"{page_id}.json").read_text(encoding="utf-8")
    )


# 1. Malformed single-bracket categories


def test_single_bracket_category_extracted_and_stripped() -> None:
    text = (
        '"Revolte gegen die Zeit" in [[Der Zwang]] [2020], pp. 85-92\n\n'
        "[Category:Secondary Literature / Authors (German)]]"
    )
    cats, cleaned = extract_categories(text)
    assert cats == ["Secondary Literature / Authors (German)"]
    assert "Category:" not in cleaned


@pytest.mark.parametrize(
    ("page_id", "expected_cat"),
    [
        (41, "Collected Works (German / Fischer Verlag)"),
        (6781, "Secondary Literature / Authors (German)"),
        (7225, "Secondary Literature / Authors (Bulgarian)"),
    ],
)
def test_single_bracket_category_recovered_in_corpus(
    ns0_by_id: dict, page_id: int, expected_cat: str
) -> None:
    entry = ns0_by_id[page_id]
    assert expected_cat in entry.get("categories", [])


# 2. Bold-italic, curly-quote and post-header inline titles in publication layer


def test_title_handles_bold_italic_curly_quotes_and_typo_italic() -> None:
    assert _title("'''''Die Dramen'''''. Edited by Richard Friedenthal.")[0] == (
        "Die Dramen"
    )
    assert _title("“Legenden” in [[Sternstunden]] [1977]")[0] == "Legenden"
    assert _title("''Magellan. Der Mann und seine Tat'''. New edition.")[0] == (
        "Magellan. Der Mann und seine Tat"
    )
    # Bold section headings are not italic titles.
    assert _title("'''Reprinted in:''' some note") is None


def test_publication_layer_titles_and_spans_on_audited_pages() -> None:
    attested = load_attested_places()

    # Bold-italic (p. 24, p. 279)
    p24 = _pub_file(24)["publications"][0]
    assert p24["title"] == "Die Dramen"
    assert "textStart" in p24["valueSpans"]["title"][0]

    p279_1943 = next(
        p for p in _pub_file(279)["publications"] if p["id"].endswith("279-1943-a")
    )
    assert p279_1943["title"] == "Schachnovelle"
    assert "textStart" in p279_1943["valueSpans"]["title"][0]

    # Curly quotes (p. 33)
    p33_1977 = next(
        p for p in _pub_file(33)["publications"] if p["id"].endswith("33-1977-a")
    )
    assert p33_1977["title"] == "Legenden"
    assert "textStart" in p33_1977["valueSpans"]["title"][0]

    # Post-header inline italic (p. 190)
    p190_2000 = next(
        p for p in _pub_file(190)["publications"] if p["id"].endswith("190-2000-a")
    )
    assert p190_2000["title"] == "Hommes et destins"
    assert "textStart" in p190_2000["valueSpans"]["title"][0]

    # Verify valueSpans hold against display_form for inline title
    sample = "'''[2000]: Éditions Belford, Paris'''. ''Hommes et destins''. 226p."
    layer = build_page_publications(190, sample, "Hommes et destins", [], attested)
    pub = layer["publications"][0]
    assert pub["title"] == "Hommes et destins"
    assert entry_holds(pub["valueSpans"]["title"][0], display_form(sample).text)


# 3. Non-publisher placeholder phrases and trailing dashes


@pytest.mark.parametrize(
    "header",
    [
        "'''[1937]: Prepublication serializations'''",
        "'''[1948]: Publisher not indicated, Tel-Aviv'''",
        "'''[1966]: No publisher indicated, Beograd/Sarajevo/Strasbourg'''",
        "'''[1900s]: No publisher or city indicated'''",
        "'''[1990]: Company not indicated, West Germany'''",
        "'''[2009]: Production Company [not indicated], Portugal'''",
    ],
)
def test_non_publisher_placeholders_dropped(header: str) -> None:
    fields = parse_header_line(header)[0]
    publisher, _, _, _ = _split_imprint(fields, {"Tel-Aviv", "Portugal"})
    assert publisher is None


def test_trailing_dash_stripped_from_publisher() -> None:
    fields = parse_header_line("'''[2005]: Editora Temas e Debates - , Lisboa'''")[0]
    publisher, places, _, _ = _split_imprint(fields, {"Lisboa"})
    assert publisher == "Editora Temas e Debates"
    assert places == ["Lisboa"]


@pytest.mark.parametrize(
    ("page_id", "pub_index"),
    [
        (34, 1),
        (378, 2),
        (1818, 7),
        (2846, 1),
        (3158, 1),
        (3353, 1),
        (3481, 1),
        (4628, 1),
        (4643, 1),
    ],
)
def test_placeholder_publishers_absent_in_corpus(page_id: int, pub_index: int) -> None:
    pub = _pub_file(page_id)["publications"][pub_index - 1]
    assert "publisher" not in pub


@pytest.mark.parametrize("page_id", [2301, 2759])
def test_trailing_dash_cleaned_in_corpus(page_id: int) -> None:
    pub = _pub_file(page_id)["publications"][2]
    assert pub["publisher"] == "Editora Temas e Debates"
    assert "textStart" in pub["valueSpans"]["publisher"][0]


# 4. Translator name with inline bracketed expansion


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Translated by Ton [Antonius Bernardus Maria] Naaijkens. Edited by Paul.",
            "Ton [Antonius Bernardus Maria] Naaijkens",
        ),
        (
            "Translated by Reinier P[ieter] Sterkenburg. 69p.",
            "Reinier P[ieter] Sterkenburg",
        ),
        (
            "Translated by Halbo C[hristiaan] Kool. 60 leaves.",
            "Halbo C[hristiaan] Kool",
        ),
        (
            "Translated by Stefan Zweig and Friedrike [sic] Marie [sic] Winternitz-Zweig. Foreword by Henri Barbusse.",
            "Stefan Zweig and Friedrike [sic] Marie [sic] Winternitz-Zweig",
        ),
        # Must still stop before bibliographic brackets
        ("Translated by Alzir Hella [1980].", "Alzir Hella"),
        (
            "Translated by Benjamin W. Huebsch [The Royal Game] and Eden Paul.",
            "Benjamin W. Huebsch",
        ),
        ("Edited by Heinz Lunzer [Wien] in collaboration with X.", "Heinz Lunzer"),
    ],
)
def test_credited_name_handles_inline_brackets(text: str, expected: str) -> None:
    idx = text.index(" by ") + 4
    assert credited_name(text, idx) == expected


@pytest.mark.parametrize(
    ("page_id", "expected"),
    [
        (5032, "Ton [Antonius Bernardus Maria] Naaijkens"),
        (5054, "Reinier P[ieter] Sterkenburg"),
        (5055, "Reinier P[ieter] Sterkenburg"),
        (5060, "Reinier P[ieter] Sterkenburg"),
        (5062, "Reinier P[ieter] Sterkenburg"),
        (5073, "Halbo C[hristiaan] Kool"),
        (5079, "Reinier P[ieter] Sterkenburg"),
    ],
)
def test_translator_bracket_expansions_in_corpus(
    ns0_by_id: dict, page_id: int, expected: str
) -> None:
    assert ns0_by_id[page_id]["translator"] == expected


def test_translator_sic_expansion_on_page_3268() -> None:
    pub = _pub_file(3268)["publications"][0]
    trans = next(c for c in pub["credits"] if c["role"] == "translator")
    assert (
        trans["name"] == "Stefan Zweig and Friedrike [sic] Marie [sic] Winternitz-Zweig"
    )


# 5. Language fallback from page title suffix ' / <Language>'


def test_extract_language_from_title() -> None:
    assert extract_language_from_title("Zuozhe xu / Chinese") == "Chinese"
    assert extract_language_from_title("Relgis, Eugen / Rumanian") == "Rumanian"
    assert extract_language_from_title("Angst / Film") is None
    assert extract_language_from_title("Schachnovelle") is None


def test_title_language_fallback_records_page_title_evidence() -> None:
    row = {
        "page_id": "6180",
        "page_namespace": "0",
        "page_title": "Zuozhe xu / Chinese",
        "content": '"Zuozhe xu" in [[Test]] [Beijing, 1983], p. 1\n[[Category:Forewords and Afterwords]]',
    }
    parsed = parse_entries.process_entry(row)
    assert parsed["language"] == "Chinese"
    assert parsed["language_iso"] == "zh"
    spans = json.loads(parsed["field_spans"] or "{}")
    display = display_form(row["content"])
    ev = record_evidence(
        {"language": parsed["language"], "languageCode": parsed["language_iso"]},
        spans,
        display,
        row["page_title"],
    )
    assert ev["language"] == [{"value": "Chinese", "gap": "page-title"}]
    assert ev["languageCode"] == [{"value": "zh", "gap": "page-title"}]


@pytest.mark.parametrize(
    ("page_id", "lang", "iso"),
    [
        (1195, "Chinese", "zh"),
        (4418, "French", "fr"),
        (4420, "Rumanian", "ro"),
        (4421, "German", "de"),
        (4422, "English", "en"),
        (4423, "Spanish", "es"),
        (5202, "Dutch", "nl"),
        (6158, "Chinese", "zh"),
        (6179, "Chinese", "zh"),
        (6180, "Chinese", "zh"),
    ],
)
def test_foreword_title_languages_recovered_in_corpus(
    ns0_by_id: dict, page_id: int, lang: str, iso: str
) -> None:
    entry = ns0_by_id[page_id]
    assert entry["language"] == lang
    assert entry["languageCode"] == iso


# 6. Year parser misses (p. 5365 and p. 1151)


def test_year_not_blanked_across_sentence_boundary() -> None:
    text = (
        "\"Running 'Amok' at DPAC\" [Kuala Lampur]. "
        'Alexis adapted "Schachnovelle" on May 4, 2018. '
        "This article first appeared on April 30, 2018 in ''The Edge Malaysia'' [Kuala Lampur]"
    )
    assert find_year(text)[0] == 2018


def test_year_recovered_when_glued_to_month() -> None:
    text = (
        "\"Title\" in ''Shijie wenxue'' [Beijing], No. 4 [25 August1980], pp. 280-284."
    )
    found = find_year(text)
    assert found is not None
    assert found[0] == 1980
    assert text[found[1][0] : found[1][1]] == "1980"


@pytest.mark.parametrize(("page_id", "expected_year"), [(5365, 2018), (1151, 1980)])
def test_year_misses_recovered_in_corpus(
    ns0_by_id: dict, page_id: int, expected_year: int
) -> None:
    assert ns0_by_id[page_id]["year"] == expected_year
    assert find_translator("Translated by Reinier P[ieter] Sterkenburg.")[0] == (
        "Reinier P[ieter] Sterkenburg"
    )
