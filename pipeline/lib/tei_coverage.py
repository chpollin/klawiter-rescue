"""Measure and classify source-text coverage in a Klawiter TEI export.

Regime: script pipeline. Replaces the one-off local measurement script with a
reproducible, path-independent module over any TEI document built by
``pipeline/export_tei.py`` (either the full corpus ``data/output/tei/klawiter-all.xml``
or a page subset built in tests).

Data flow: reads ``<standOff>/<listBibl type="sources">/<bibl type="wikiPage">``
and every ``@source`` pointer in the document (both ``#src-wiki-<id>-s<n>`` seg
elements and ``#string-range(//*[@xml:id='src-wiki-<id>-text'],start,len)``
pointers). Computes exact word-character totals per page and ``wikiPageKind``,
and partitions every uncovered line deterministically into one domain category
using page kind and an active section-heading state machine.

Design decisions:
- Coverage is measured on ``\\w`` characters inside ``<quote>`` and measures
  text-to-field coverage, never factual accuracy.
- Exact conservation holds at every level:
  ``covered + uncovered == total`` and ``sum(categories) == uncovered``.
- Text exported in ``<respStmt>/<resp>`` currently carries no ``@source`` in
  ``docs/schema/klawiter-tei.rng``; it is reported in its own category
  (``exported_credit_labels``) so it is never confused with a reading gap.

Usage:
    python -m uv run python pipeline/lib/tei_coverage.py
    python -m uv run python pipeline/lib/tei_coverage.py --tei PATH --out PATH
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from lxml import etree

TEI_NS = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"

_WORD_CHAR_RE = re.compile(r"\w")
_STRING_RANGE_RE = re.compile(
    r"#string-range\(//\*\[@xml:id='(src-wiki-\d+-text)'\],(\d+),(\d+)\)"
)

# Section-heading state machine for uncaptured lines within a source page.
_SECTION_STATES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "contents",
        re.compile(
            r"^(?:Contents|Contains(?:\s+[^:\n]{0,60})?|"
            r"[^:\n]{1,40}\s*\[Contents\])\s*:?\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "reprints",
        re.compile(
            r"^(?:Reprinted\b|Reprints?\b|Reprint of\b|First reprint\b|"
            r"First printed\b|Editions(?:/Reprints)?\b|Impressions?\b|"
            r"Book editions\b|Printed editions\b|Reserialization\b|"
            r"[A-Z][a-z]+ Editions/Reprints\b|[^\n]{0,80}also printed in\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "translations",
        re.compile(
            r"^(?:Translations?\b|[A-Z][a-z]+\s+translation\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "reviews_secondary",
        re.compile(
            r"^(?:Reviews?\b|Illustrated reviews?\b|Excerpts?\b|Some excerpts?\b|"
            r"Secondary Literature\b|Individual Stor(?:y|ies)\b|"
            r"Film\b|Radio\b|Television\b|Theater\b|Dramatic Readings?\b|"
            r"Adaptations?\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "correspondence",
        re.compile(
            r"^(?:Correspondence|Correspondance|Letters(?:/| and )Excerpts)\b", re.I
        ),
    ),
    (
        "archival",
        re.compile(r"^(?:Original Manuscripts?|Manuscripts?|Page Proofs?)\b", re.I),
    ),
)

_STRUCTURAL_HEADING_RE = re.compile(
    r"^(?:Contents|Contains|Reprinted in|First printed in|Editions(?:/Reprints)?|"
    r"Reprints?|Translations?|Reviews?|Excerpts?|Some excerpts|See(?: also)?|"
    r"Volumes?|Individual Stor(?:y|ies)|Secondary Literature|Original Manuscripts?|"
    r"Correspondence|Correspondance|Autobiography|Biography|Published online|"
    r"Impressions?|Book editions|Dramatic Readings?|Film|Radio|Television|Theater|"
    r"Adaptations?|Notes?|NB|Anhang|Appendix|Photographs|Illustrations?|"
    r"German|English|French|Italian|Spanish|Russian|Chinese|Japanese|Portuguese|"
    r"Polish|Czech|Hungarian|Dutch|Swedish|Danish|Norwegian|Turkish|Arabic|Hebrew|"
    r"Greek|Bulgarian|Romanian|Serbian|Croatian|Korean|Persian|Albanian|Catalan|"
    r"Estonian|Slovak|Slovenian|Ukrainian|Lithuanian|Latvian|Finnish|Georgian|"
    r"Armenian|Azerbaijani|Vietnamese|Uzbek|Mongolian|Kazakh|Hindi|Urdu|Bengali|"
    r"Sindhi|Marathi|Tamil|Malayalam|Gujarati|Punjabi|Esperanto|Yiddish|Icelandic|"
    r"Faeroese|Macedonian|Bosnian|Serbo-Croatian)\s*:?\.?$",
    re.IGNORECASE,
)

_REPRINT_BULLET_RE = re.compile(
    r"^(?:\*|:+\*?)\s*(?:▫[.\s]*)?(?:\d+(?:st|nd|rd|th)|\d+\.|New|Revised|Reprinted|"
    r"Reissue|1st|2nd|3rd|[\d.,]+\s*[-–]\s*[\d.,]+\.\s*Tsd\.|[\d,]+\s+copies|"
    r"(?:1[89]|20)\d{2}\b|British|American|German|French|Paperback|Hardcover|"
    r"Pocket|Licensed|Deluxe)",
    re.IGNORECASE,
)
_EDITION_HEADER_LINE_RE = re.compile(r"^(?:\[(?:ca\.\s*)?(?:1[789]|20)\d{2}|▫\s*[:.])")
_REPRINT_LINE_RE = re.compile(
    r"^(?:[:*]+\s*)?(?:\[\d+\]\.?\s*)?(?:Reprinted|First printed|Also printed|"
    r"Published in|Serialized|Reserialized|Excerpted|Reissued|Licensed edition)\b",
    re.IGNORECASE,
)
_VOLUME_SUBHEAD_RE = re.compile(
    r"^(?:Vol\.?|Band|Bd\.|Volume|Part|Teil|Tome|Libro|Livro|Book)\s+"
    r"(?:\d+|[IVXLCDM]+|l)\b",
    re.IGNORECASE,
)
_SEE_CROSSREF_RE = re.compile(r"^(?:[:*]+\s*)?(?:\[?See(?:\s+also)?\b|s\.\s)", re.I)
_ARCHIVAL_RE = re.compile(
    r"\b(?:manuscript|typescript|handwritten|autograph|shelf\s*(?:number|mark)|"
    r"Literaturarchiv|Archive|Nachlass|Microfilm|Beinecke|Houghton|Marbach|"
    r"Reed Library|Fredonia|Stefan Zweig Centre|auction|Sotheby|Christie|"
    r"Antiquariat|Katalog|lot\s+\d+)\b",
    re.IGNORECASE,
)
_CORRESP_RE = re.compile(
    r"\b(?:\d+\s+(?:letters?|postcards?|cards?|telegrams?|items?)\b|"
    r"Briefwechsel|letter(?:s)?\s+(?:to|from)\b|postcard(?:s)?\s+(?:to|from)\b|"
    r"dated\s+\d{1,2}\s+[A-Z][a-z]+\s+\d{4})\b",
    re.IGNORECASE,
)
_EDITORIAL_PHYSICAL_RE = re.compile(
    r"\b(?:Cover|Dust\s*(?:jacket|cover)|Jacket|Design|Layout|Typography|Binding|"
    r"Frontispiece|Portrait|Photograph|Illustration|Illustrated|Plates?|Woodcut|"
    r"Lithograph|Etching|Drawings?|Directed by|Screenplay|Produced by|Music by|"
    r"Cast|Starring|Narrated by|Read by|ISBN|ISSN|OCLC|pbk|hardcover|hardback|"
    r"paperback|cloth|linen|leather|wraps|wrapper|leaves|facsimile|copies|"
    r"numbered|signed|deluxe|limited|braille|cassette|CD|DVD|audio|MP3|LP|"
    r"e-?book|Kindle|computer file|online|www\.|https?://|Copyright|Licensed|"
    r"Dedicated|Dedication|Gratitude|NB:|Note:|This\s+(?:is|was|edition|volume|"
    r"work|book|translation|article|review|essay|story)|Contains|Includes|"
    r"Originally|First\s+published|Review of|Based on|Here entitled|Also available|"
    r"Foreword|Afterword|Preface|Introduction|Notes by|Annotations by|"
    r"Translated|Edited|Compiled|Adapted|Selected|Revised|Arranged)\b",
    re.IGNORECASE,
)
_MISSED_CONTENTS_LINE_RE = re.compile(
    r",\s*(?:pp?\.\s*(?:\(?(?:\d+|[ivxlcdm]+)\)?|\?\?)|cols?\.\s*\d+)",
    re.IGNORECASE,
)
_CITATION_CUE_RE = re.compile(
    r",\s*pp?\.\s*\(?\d|\b(?:1[89]|20)\d{2}\b|"
    r"\b(?:Verlag|Press\b|Publish|Édition|Editore|Editorial|Editora|Izdatel|"
    r"Chubanshe|Wydawnictwo)\b",
)

# Closed taxonomy in reporting order.
CATEGORIES: tuple[str, ...] = (
    "exported_credit_labels",
    "structural_headings_and_glue",
    "author_page_unsegmented",
    "other_and_undetermined_pages",
    "reprint_and_impression_history",
    "translations_section_remainder",
    "secondary_lit_and_reviews",
    "multivolume_subdivisions",
    "correspondence_and_letter_lists",
    "archival_and_auction_notes",
    "see_crossrefs",
    "editorial_and_physical_notes",
    "missed_contents_or_citations",
    "unclassified_residual",
)


def _word_chars(text: str) -> int:
    return len(_WORD_CHAR_RE.findall(text))


def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not intervals:
        return []
    ordered = sorted(intervals)
    merged = [ordered[0]]
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _collect_string_ranges(root: etree._Element) -> dict[str, list[tuple[int, int]]]:
    """Extract all #string-range(...) pointers targeting a quote xml:id."""
    ranges: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for elem in root.iter():
        if not isinstance(elem.tag, str):
            continue
        source_attr = elem.get("source")
        if not source_attr or "string-range(" not in source_attr:
            continue
        for match in _STRING_RANGE_RE.finditer(source_attr):
            qid = match.group(1)
            start = int(match.group(2))
            length = int(match.group(3))
            if length > 0:
                ranges[qid].append((start, start + length))
    return ranges


def _collect_resp_labels_by_page(root: etree._Element) -> dict[int, set[str]]:
    """Collect exported <resp> text labels per source page ID."""
    by_page: dict[int, set[str]] = defaultdict(set)
    for struct in root.iter(f"{TEI_NS}biblStruct"):
        xml_id = struct.get(XML_ID) or ""
        if not xml_id.startswith("SZDKLA."):
            continue
        parts = xml_id.split(".")
        if len(parts) < 2 or not parts[1].isdigit():
            continue
        page_id = int(parts[1])
        for resp in struct.iter(f"{TEI_NS}resp"):
            text = " ".join("".join(resp.itertext()).split())
            if text:
                by_page[page_id].add(text)
    return by_page


def _quote_coverage(
    quote: etree._Element, extra_ranges: list[tuple[int, int]]
) -> tuple[str, list[tuple[int, int]]]:
    """Reconstruct exact quote text and merged covered character intervals."""
    parts: list[str] = []
    intervals: list[tuple[int, int]] = []
    offset = 0

    def walk(elem: etree._Element, inside_seg: bool) -> None:
        nonlocal offset
        now_inside = inside_seg or (elem.tag == f"{TEI_NS}seg")
        if elem.text:
            start = offset
            offset += len(elem.text)
            parts.append(elem.text)
            if now_inside:
                intervals.append((start, offset))
        for child in elem:
            if isinstance(child.tag, str):
                walk(child, now_inside)
            if child.tail:
                start = offset
                offset += len(child.tail)
                parts.append(child.tail)
                if now_inside:
                    intervals.append((start, offset))

    walk(quote, False)
    full_text = "".join(parts)
    text_len = len(full_text)
    for start, end in extra_ranges:
        clamped_start = max(0, min(start, text_len))
        clamped_end = max(clamped_start, min(end, text_len))
        if clamped_end > clamped_start:
            intervals.append((clamped_start, clamped_end))
    return full_text, _merge_intervals(intervals)


def _mask_covered(full_text: str, covered: list[tuple[int, int]]) -> str:
    """Replace covered intervals with a placeholder while keeping newlines."""
    if not covered:
        return full_text
    out: list[str] = []
    cursor = 0
    for start, end in covered:
        if start > cursor:
            out.append(full_text[cursor:start])
        # Preserve line breaks inside covered spans so line splitting stays exact.
        seg_text = full_text[start:end]
        out.append("\n".join("▫" for _ in seg_text.split("\n")))
        cursor = end
    if cursor < len(full_text):
        out.append(full_text[cursor:])
    return "".join(out)


def _detect_section(clean_line: str) -> str | None:
    for state, pattern in _SECTION_STATES:
        if pattern.match(clean_line):
            return state
    return None


def _strip_exported_resp_labels(line: str, resp_labels: set[str]) -> tuple[str, int]:
    """Count word chars in line explained by exported <resp> credit labels."""
    if not resp_labels:
        return line, 0
    remaining = line
    matched_w = 0
    for label in sorted(resp_labels, key=len, reverse=True):
        if len(label) < 4:
            continue
        pattern = re.compile(rf"(?<!\w){re.escape(label)}(?!\w)")
        hits = list(pattern.finditer(remaining))
        if hits:
            matched_w += len(hits) * _word_chars(label)
            remaining = pattern.sub("▫", remaining)
    return remaining, matched_w


def _classify_line(
    clean_line: str,
    raw_uncov_line: str,
    page_kind: str,
    section: str | None,
    has_layer_pubs: bool,
) -> str:
    w = _word_chars(clean_line)
    if w <= 3 and len(clean_line) <= 18:
        return "structural_headings_and_glue"
    if _STRUCTURAL_HEADING_RE.match(clean_line):
        return "structural_headings_and_glue"
    if _SEE_CROSSREF_RE.match(clean_line):
        return "see_crossrefs"
    if (
        _REPRINT_BULLET_RE.match(raw_uncov_line)
        or _REPRINT_BULLET_RE.match(clean_line)
        or _REPRINT_LINE_RE.match(clean_line)
    ):
        return "reprint_and_impression_history"
    if _VOLUME_SUBHEAD_RE.match(clean_line):
        return "multivolume_subdivisions"

    # Page-kind level intentional full-text boundaries.
    if page_kind == "author-page" and not has_layer_pubs:
        return "author_page_unsegmented"
    if page_kind in ("other", "undetermined") and not has_layer_pubs:
        return "other_and_undetermined_pages"

    # Section-context routing.
    if section == "reprints":
        return "reprint_and_impression_history"
    if section == "reviews_secondary":
        return "secondary_lit_and_reviews"
    if section == "correspondence":
        return "correspondence_and_letter_lists"
    if section == "archival":
        return "archival_and_auction_notes"
    if section == "contents":
        if _MISSED_CONTENTS_LINE_RE.search(clean_line) or _CITATION_CUE_RE.search(
            clean_line
        ):
            return "missed_contents_or_citations"
        return "editorial_and_physical_notes"
    if section == "translations":
        return "translations_section_remainder"

    # Unsectioned lines inside publication / author pages.
    if page_kind == "author-page":
        return "author_page_unsegmented"
    if _ARCHIVAL_RE.search(clean_line):
        return "archival_and_auction_notes"
    if _CORRESP_RE.search(clean_line):
        return "correspondence_and_letter_lists"
    if _EDITORIAL_PHYSICAL_RE.search(clean_line):
        return "editorial_and_physical_notes"
    if _MISSED_CONTENTS_LINE_RE.search(clean_line):
        if page_kind == "work-hub":
            return "secondary_lit_and_reviews"
        return "missed_contents_or_citations"
    if _CITATION_CUE_RE.search(clean_line):
        if page_kind == "work-hub":
            return "secondary_lit_and_reviews"
        return "editorial_and_physical_notes"
    if "▫" in raw_uncov_line and w <= 6:
        return "structural_headings_and_glue"
    return "unclassified_residual"


def analyze_root(root: etree._Element, *, sentinel_pages: tuple[int, ...] = ()) -> dict:
    """Measure coverage and classify all uncovered lines for a TEI root element."""
    string_ranges = _collect_string_ranges(root)
    resp_by_page = _collect_resp_labels_by_page(root)

    # Which pages have at least one biblStruct in text/body/listBibl.
    pages_with_pubs: set[int] = set()
    for struct in root.iter(f"{TEI_NS}biblStruct"):
        xml_id = struct.get(XML_ID) or ""
        if xml_id.startswith("SZDKLA."):
            parts = xml_id.split(".")
            if len(parts) >= 2 and parts[1].isdigit():
                pages_with_pubs.add(int(parts[1]))

    total_w = 0
    covered_w = 0
    uncovered_w = 0
    page_count = 0
    by_kind: dict[str, dict[str, int]] = defaultdict(
        lambda: {"pages": 0, "total_word_chars": 0, "covered_word_chars": 0}
    )
    by_category: Counter[str] = Counter({cat: 0 for cat in CATEGORIES})
    by_category_lines: Counter[str] = Counter({cat: 0 for cat in CATEGORIES})
    examples: dict[str, list[dict]] = defaultdict(list)
    sentinels: dict[str, dict] = {}
    sentinel_set = set(sentinel_pages)

    for bibl in root.iter(f"{TEI_NS}bibl"):
        if bibl.get("type") != "wikiPage":
            continue
        sid = bibl.get(XML_ID) or ""
        if not sid.startswith("src-wiki-"):
            continue
        page_id = int(sid.removeprefix("src-wiki-"))
        page_kind = bibl.get("subtype") or "unknown"
        quote = bibl.find(f"{TEI_NS}quote")
        if quote is None:
            continue
        page_count += 1
        qid = quote.get(XML_ID) or f"{sid}-text"
        full_text, merged = _quote_coverage(quote, string_ranges.get(qid, []))
        page_total = _word_chars(full_text)
        page_cov = sum(_word_chars(full_text[s:e]) for s, e in merged)
        page_uncov = page_total - page_cov

        total_w += page_total
        covered_w += page_cov
        uncovered_w += page_uncov
        by_kind[page_kind]["pages"] += 1
        by_kind[page_kind]["total_word_chars"] += page_total
        by_kind[page_kind]["covered_word_chars"] += page_cov

        masked = _mask_covered(full_text, merged)
        section: str | None = None
        page_cats: Counter[str] = Counter()
        resp_labels = resp_by_page.get(page_id, set())
        has_pubs = page_id in pages_with_pubs

        for raw_line in masked.splitlines():
            stripped_pre = raw_line.strip()
            if _EDITION_HEADER_LINE_RE.match(stripped_pre):
                section = None
            line_w = _word_chars(raw_line)
            if line_w == 0:
                continue
            stripped = stripped_pre
            clean_full = re.sub(r"▫+", " ", stripped).strip()
            new_section = _detect_section(clean_full)
            if new_section is not None:
                section = new_section
                by_category["structural_headings_and_glue"] += line_w
                by_category_lines["structural_headings_and_glue"] += 1
                page_cats["structural_headings_and_glue"] += line_w
                continue

            remainder, resp_w = _strip_exported_resp_labels(stripped, resp_labels)
            if resp_w > 0:
                counted_resp = min(resp_w, line_w)
                by_category["exported_credit_labels"] += counted_resp
                by_category_lines["exported_credit_labels"] += 1
                page_cats["exported_credit_labels"] += counted_resp
                rem_w = line_w - counted_resp
                if rem_w == 0:
                    continue
                clean_rem = re.sub(r"▫+", " ", remainder).strip()
                cat = _classify_line(clean_rem, remainder, page_kind, section, has_pubs)
                by_category[cat] += rem_w
                by_category_lines[cat] += 1
                page_cats[cat] += rem_w
                if len(examples[cat]) < 8:
                    examples[cat].append(
                        {
                            "pageId": page_id,
                            "kind": page_kind,
                            "wordChars": rem_w,
                            "line": remainder[:180],
                        }
                    )
                continue

            cat = _classify_line(clean_full, stripped, page_kind, section, has_pubs)
            by_category[cat] += line_w
            by_category_lines[cat] += 1
            page_cats[cat] += line_w
            if len(examples[cat]) < 8:
                examples[cat].append(
                    {
                        "pageId": page_id,
                        "kind": page_kind,
                        "wordChars": line_w,
                        "line": stripped[:180],
                    }
                )

        if page_id in sentinel_set:
            sentinels[str(page_id)] = {
                "pageKind": page_kind,
                "totalWordChars": page_total,
                "coveredWordChars": page_cov,
                "uncoveredWordChars": page_uncov,
                "categories": dict(sorted(page_cats.items())),
            }

    kind_summary = {}
    for kind in sorted(by_kind):
        entry = by_kind[kind]
        tot = entry["total_word_chars"]
        cov = entry["covered_word_chars"]
        kind_summary[kind] = {
            "pages": entry["pages"],
            "totalWordChars": tot,
            "coveredWordChars": cov,
            "uncoveredWordChars": tot - cov,
            "coveredPct": round(100.0 * cov / tot, 2) if tot else 0.0,
        }

    category_summary = {}
    for cat in CATEGORIES:
        w = by_category[cat]
        category_summary[cat] = {
            "wordChars": w,
            "lines": by_category_lines[cat],
            "pctOfUncovered": round(100.0 * w / uncovered_w, 2) if uncovered_w else 0.0,
            "pctOfTotal": round(100.0 * w / total_w, 2) if total_w else 0.0,
        }

    return {
        "totals": {
            "pages": page_count,
            "totalWordChars": total_w,
            "coveredWordChars": covered_w,
            "uncoveredWordChars": uncovered_w,
            "coveredPct": round(100.0 * covered_w / total_w, 2) if total_w else 0.0,
            "uncoveredPct": round(100.0 * uncovered_w / total_w, 2) if total_w else 0.0,
        },
        "byPageKind": kind_summary,
        "categories": category_summary,
        "sentinels": dict(sorted(sentinels.items(), key=lambda kv: int(kv[0]))),
        "examples": {cat: examples[cat] for cat in CATEGORIES if examples[cat]},
    }


def analyze_tei(tei_path: Path, *, sentinel_pages: tuple[int, ...] = ()) -> dict:
    """Parse a TEI XML file and return its coverage analysis report."""
    if not tei_path.is_file():
        raise FileNotFoundError(
            f"TEI file not found: {tei_path}. Build it with pipeline/export_tei.py first."
        )
    parser = etree.XMLParser(huge_tree=True, no_network=True)
    root = etree.parse(str(tei_path), parser).getroot()
    return analyze_root(root, sentinel_pages=sentinel_pages)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    pipeline_dir = Path(__file__).resolve().parent.parent
    if str(pipeline_dir) not in sys.path:
        sys.path.insert(0, str(pipeline_dir))
    import export_tei  # noqa: E402

    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument(
        "--tei",
        type=Path,
        default=export_tei.OUT_PUBLIC / "klawiter-all.xml",
        help="Path to the TEI XML export (default: data/output/tei/klawiter-all.xml).",
    )
    cli.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to write the JSON report.",
    )
    args = cli.parse_args()
    report = analyze_tei(args.tei)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.out.with_suffix(args.out.suffix + ".tmp")
        tmp.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        tmp.replace(args.out)
        print(f"OK wrote coverage report to {args.out}")
    else:
        print(json.dumps(report["totals"], ensure_ascii=False, indent=2))
        for cat, stats in report["categories"].items():
            print(
                f"  {cat:34s}: {stats['wordChars']:8d} w "
                f"({stats['pctOfUncovered']:5.2f}% uncov, {stats['lines']:6d} lines)"
            )


if __name__ == "__main__":
    main()
