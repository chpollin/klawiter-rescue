"""Coverage and domain-classification checks for the Klawiter TEI export.

Verifies exact word-character conservation, sensitivity to dropped source
anchors, determinism, and regression bounds against the committed coverage
baseline in ``.github/tei-coverage-baseline.json``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

lxml_etree = pytest.importorskip("lxml.etree")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import export_tei  # noqa: E402
from lib.tei_coverage import CATEGORIES, analyze_root, analyze_tei  # noqa: E402

BASELINE_PATH = ROOT / ".github" / "tei-coverage-baseline.json"
FULL_TEI_PATH = export_tei.OUT_PUBLIC / "klawiter-all.xml"
SENTINEL_PAGES = (40, 912, 1685, 4992, 5167, 6527)


def _synthetic_tei(*, drop_seg: bool = False) -> lxml_etree._Element:
    seg_xml = (
        "Verlag Beispiel"
        if drop_seg
        else '<seg xml:id="src-wiki-1-s1">Verlag Beispiel</seg>'
    )
    xml = f"""
    <TEI xmlns="http://www.tei-c.org/ns/1.0">
      <text>
        <body>
          <listBibl>
            <biblStruct xml:id="SZDKLA.1.1">
              <monogr>
                <respStmt>
                  <resp>Translated by</resp>
                  <persName source="#src-wiki-1-s2">Ada Example</persName>
                </respStmt>
                <imprint>
                  <publisher source="#src-wiki-1-s1">Verlag Beispiel</publisher>
                  <date source="#string-range(//*[@xml:id='src-wiki-1-text'],0,4)">1936</date>
                </imprint>
              </monogr>
            </biblStruct>
          </listBibl>
        </body>
      </text>
      <standOff>
        <listBibl type="sources">
          <bibl type="wikiPage" subtype="edition-page" xml:id="src-wiki-1">
            <quote xml:id="src-wiki-1-text">1936: {seg_xml}, Wien
Translated by <seg xml:id="src-wiki-1-s2">Ada Example</seg>.
*2nd edition. 10,000 copies.
See: [[Other Page]]
Contents:
Missed Story, pp. 10-20</quote>
          </bibl>
          <bibl type="wikiPage" subtype="author-page" xml:id="src-wiki-2">
            <quote xml:id="src-wiki-2-text">Author biography without headered publications.</quote>
          </bibl>
        </listBibl>
      </standOff>
    </TEI>
    """
    return lxml_etree.fromstring(xml.encode("utf-8"))


def test_conservation_and_category_routing() -> None:
    report = analyze_root(_synthetic_tei())
    totals = report["totals"]
    assert totals["totalWordChars"] > 0
    assert (
        totals["coveredWordChars"] + totals["uncoveredWordChars"]
        == totals["totalWordChars"]
    )
    cat_sum = sum(entry["wordChars"] for entry in report["categories"].values())
    assert cat_sum == totals["uncoveredWordChars"]
    assert set(report["categories"]) == set(CATEGORIES)
    assert report["categories"]["exported_credit_labels"]["wordChars"] > 0
    assert report["categories"]["reprint_and_impression_history"]["wordChars"] > 0
    assert report["categories"]["see_crossrefs"]["wordChars"] > 0
    assert report["categories"]["missed_contents_or_citations"]["wordChars"] > 0
    assert report["categories"]["author_page_unsegmented"]["wordChars"] > 0


def test_dropping_a_seg_lowers_coverage() -> None:
    full = analyze_root(_synthetic_tei(drop_seg=False))
    mutated = analyze_root(_synthetic_tei(drop_seg=True))
    assert mutated["totals"]["coveredWordChars"] < full["totals"]["coveredWordChars"]
    assert (
        mutated["totals"]["uncoveredWordChars"] > full["totals"]["uncoveredWordChars"]
    )
    assert (
        mutated["totals"]["coveredWordChars"] + mutated["totals"]["uncoveredWordChars"]
        == full["totals"]["totalWordChars"]
    )


def test_overlapping_string_range_and_seg_do_not_double_count() -> None:
    xml = """
    <TEI xmlns="http://www.tei-c.org/ns/1.0">
      <text><body><listBibl>
        <biblStruct xml:id="SZDKLA.1.1"><monogr><imprint>
          <publisher source="#src-wiki-1-s1 #string-range(//*[@xml:id='src-wiki-1-text'],0,10)">Alpha</publisher>
        </imprint></monogr></biblStruct>
      </listBibl></body></text>
      <standOff><listBibl type="sources">
        <bibl type="wikiPage" subtype="edition-page" xml:id="src-wiki-1">
          <quote xml:id="src-wiki-1-text"><seg xml:id="src-wiki-1-s1">Alpha Beta</seg> Gamma</quote>
        </bibl>
      </listBibl></standOff>
    </TEI>
    """
    report = analyze_root(lxml_etree.fromstring(xml.encode("utf-8")))
    assert report["totals"]["totalWordChars"] == len("AlphaBetaGamma")
    assert report["totals"]["coveredWordChars"] == len("AlphaBeta")
    assert report["totals"]["uncoveredWordChars"] == len("Gamma")


def test_analysis_is_deterministic() -> None:
    first = analyze_root(_synthetic_tei())
    second = analyze_root(_synthetic_tei())
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_sentinel_pages_hold_recovered_coverage_floor() -> None:
    """In-memory TEI build over sentinel pages fails on any new extraction gap."""
    assert BASELINE_PATH.is_file(), (
        f"Missing committed TEI coverage baseline: {BASELINE_PATH}"
    )
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    root = lxml_etree.fromstring(
        export_tei.serialize(export_tei.build(list(SENTINEL_PAGES)))
    )
    report = analyze_root(root, sentinel_pages=SENTINEL_PAGES)
    totals = report["totals"]
    assert (
        totals["coveredWordChars"] + totals["uncoveredWordChars"]
        == totals["totalWordChars"]
    )
    assert (
        sum(entry["wordChars"] for entry in report["categories"].values())
        == totals["uncoveredWordChars"]
    )
    for page_id in SENTINEL_PAGES:
        key = str(page_id)
        expected = baseline["sentinels"][key]
        observed = report["sentinels"][key]
        assert observed["coveredWordChars"] >= expected["coveredWordChars"], (
            f"Sentinel page {page_id} lost TEI coverage: "
            f"{observed['coveredWordChars']} < {expected['coveredWordChars']}"
        )
        assert observed["categories"].get(
            "missed_contents_or_citations", 0
        ) <= expected["categories"].get("missed_contents_or_citations", 0), (
            f"Sentinel page {page_id} gained missed contents/citations: "
            f"{observed['categories'].get('missed_contents_or_citations', 0)} > "
            f"{expected['categories'].get('missed_contents_or_citations', 0)}"
        )


def test_full_corpus_tei_coverage_matches_baseline() -> None:
    """When the full TEI export is built, enforce corpus-wide coverage ratchets."""
    if not FULL_TEI_PATH.is_file():
        pytest.skip("Full TEI export not built (run pipeline/export_tei.py)")
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    report = analyze_tei(FULL_TEI_PATH, sentinel_pages=SENTINEL_PAGES)
    totals = report["totals"]
    assert (
        totals["coveredWordChars"] + totals["uncoveredWordChars"]
        == totals["totalWordChars"]
    )
    assert (
        sum(entry["wordChars"] for entry in report["categories"].values())
        == totals["uncoveredWordChars"]
    )
    assert totals["coveredWordChars"] >= baseline["totals"]["coveredWordChars"], (
        f"Corpus TEI coverage dropped: {totals['coveredWordChars']} < "
        f"{baseline['totals']['coveredWordChars']}"
    )
    for guard_cat in ("missed_contents_or_citations", "unclassified_residual"):
        assert (
            report["categories"][guard_cat]["wordChars"]
            <= baseline["categories"][guard_cat]["wordChars"]
        ), (
            f"Uncaptured category {guard_cat} grew: "
            f"{report['categories'][guard_cat]['wordChars']} > "
            f"{baseline['categories'][guard_cat]['wordChars']}"
        )
    for kind, expected_kind in baseline["byPageKind"].items():
        observed_kind = report["byPageKind"][kind]
        assert observed_kind["coveredWordChars"] >= expected_kind["coveredWordChars"], (
            f"Coverage for {kind} dropped: {observed_kind['coveredWordChars']} < "
            f"{expected_kind['coveredWordChars']}"
        )
