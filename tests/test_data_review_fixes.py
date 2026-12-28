"""Targeted regression tests for the 2026-11-29 data-review fixes (Batch A & B)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "pipeline"))
sys.path.insert(0, str(PROJECT_ROOT / "pipeline" / "print_volumes"))

from lib.page_kinds import classify_wiki_page  # noqa: E402
from lib.patterns import find_explicit_language, find_page_count  # noqa: E402
from lib.publications import first_statement_span  # noqa: E402
from p14_gate import (  # noqa: E402
    LEAK_WORDS,
    published_data_leak_failures,
    shingle_hash,
)


def test_flat_jsonld_marks_llm_producers_and_historical_study_author() -> None:
    dataset = json.loads(
        (PROJECT_ROOT / "data" / "output" / "klawiter.jsonld").read_text(
            encoding="utf-8"
        )
    )
    by_id = {entry["sourcePageId"]: entry for entry in dataset["entries"]}

    # Batch A1: LLM-filled values carry provenanceClass 'llm'. The parser itself reads place
    # and publisher of page 212 from "Bucureşti: Editura Ştiinţifică, 1996".
    p212 = by_id[212]
    prov212 = {
        item["provenanceField"]: item["provenanceClass"]
        for item in p212.get("fieldProvenance", [])
    }
    assert prov212.get("publisher") == "regex"
    assert prov212.get("location") == "regex"
    assert prov212.get("year") == "regex"
    prov1168 = {
        item["provenanceField"]: item["provenanceClass"]
        for item in by_id[1168].get("fieldProvenance", [])
    }
    assert prov1168.get("location") == "llm"

    # Batch A2: all 535 historical-study pages carry schema:Book and Stefan Zweig as author.
    hist = [e for e in dataset["entries"] if e.get("entryType") == "historical-study"]
    assert len(hist) == 535
    for entry in hist:
        assert "schema:Book" in entry["@type"]
        assert "klawiter:HistoricalStudyEntry" in entry["@type"]
        assert entry.get("author", {}).get("name") == "Stefan Zweig"

    # Translation and film pages keep their existing rules untouched.
    assert by_id[892]["author"]["name"] == "Stefan Zweig"
    films = [e for e in dataset["entries"] if e.get("entryType") == "film"]
    assert films and all("schema:Movie" in e["@type"] for e in films)


def test_gate1_id_mapping_artifact_is_present_and_manifest_linked() -> None:
    manifest = json.loads(
        (PROJECT_ROOT / "data" / "output" / "editions" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    mapping_path = PROJECT_ROOT / "data" / "output" / "editions" / "id-mapping.json"
    assert mapping_path.is_file()
    assert "id-mapping.json" in manifest["artifacts"]
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    assert mapping["algorithmFrom"] == "1.5"
    assert mapping["algorithmTo"] == "1.6"
    assert mapping["movedCount"] == len(mapping["mappings"])
    assert manifest["counts"]["movedEditionIds"] == mapping["movedCount"]


def test_page_6415_main_page_is_structure_page_without_year(ns0_by_id) -> None:
    kind = classify_wiki_page("Stefan Zweig Bibliography", "1930-2016", [])
    assert kind["wikiPageKind"] == "other"
    assert kind["wikiPageKindRule"] == "main-page"
    entry = ns0_by_id[6415]
    assert entry["wikiPageKind"] == "other"
    assert not entry.get("year")


def test_explicit_language_handles_repeated_lines_mandarin_and_bracket_note() -> None:
    repeated = "Language: Spanish\nSome note\nLanguage: Spanish\n"
    found = find_explicit_language(repeated)
    assert found is not None and found[0] == "Spanish"

    mandarin = "Language: Mandarin\n"
    found_m = find_explicit_language(mandarin)
    assert found_m is not None and found_m[0] == "Mandarin"

    bracketed = "Language: Bulgarian [Also available in German]\n"
    found_b = find_explicit_language(bracketed)
    assert found_b is not None and found_b[0] == "Bulgarian"


def test_headerless_extent_binds_to_first_statement_and_ignores_locators() -> None:
    text = (
        "\"Review\" in ''Die Zukunft'', pp. 311-312, p. 2.\n\n"
        "Review of ''Verhaeren''. 168p.\n"
    )
    span = first_statement_span(text)
    assert span is not None
    assert find_page_count(text[span[0] : span[1]]) is None


def test_published_data_leak_scan_catches_non_exempt_field_only() -> None:
    words = tuple(f"tok{i}" for i in range(LEAK_WORDS))
    phrase = " ".join(words)
    pset = {words}

    # Exempt wiki source-text field passes.
    ok_doc = json.dumps({"fullBibliographicEntry": phrase})
    assert published_data_leak_failures({"docs/data/sample.json": ok_doc}, pset) == []

    # Non-exempt field fails with file and field name.
    bad_doc = json.dumps({"publisher": phrase})
    hits = published_data_leak_failures({"docs/data/sample.json": bad_doc}, pset)
    assert len(hits) == 1
    assert "docs/data/sample.json:publisher" in hits[0]

    # A run pinned as Wiki text passes in the named file alone.
    pins = {"docs/data/sample.json": frozenset({shingle_hash(words)})}
    both = {"docs/data/sample.json": bad_doc, "docs/data/other.json": bad_doc}
    hits = published_data_leak_failures(both, pset, wiki_excerpts=pins)
    assert [h.split(":")[0] for h in hits] == ["docs/data/other.json"]
