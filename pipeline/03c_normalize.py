#!/usr/bin/env python3
"""
Step 03c: Normalize extracted fields.

Applies auditable normalization rules via external mapping tables.
Does NOT invent data — only standardizes existing values or rejects garbage.

Input:  data/intermediate/03b_llm_enriched.csv (or 03_parsed.csv)
Output: data/intermediate/03c_normalized.csv
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib.config import (
    PARSED_FIELDS,
    PIPELINE_DATA_DIR,
    STEP_03_OUTPUT,
    STEP_03B_OUTPUT,
    STEP_03C_OUTPUT,
    load_csv,
    setup_logging,
    write_csv,
)
from lib.encoding import (
    fix_encoding,
    has_damaged_letter,
    has_mojibake,
    source_value,
)

log = setup_logging("normalize")

DATA_DIR = PIPELINE_DATA_DIR


# --- Mapping loaders ---


def load_json(filename):
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        # Fail fast: a missing table would silently no-op the normalization
        # of a data-integrity step. The tables are versioned in pipeline/data/.
        raise FileNotFoundError(
            f"Required normalization table is missing: {path}. "
            "Restore it from the repository instead of running without it."
        )
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# --- Normalization functions ---

TRANSLATOR_SUFFIX_RE = re.compile(
    r"\.\s*(Afterword|Foreword|Introduction|Preface|Edited|Cover|"
    r"Postface|Nachwort|Vorwort|Einleitung).*$",
    re.IGNORECASE,
)

# Page-count plausibility bounds (independent of config.MAX_VALID_YEAR, which is
# dynamic year+5; these are fixed so the reject behavior is stable over time).
MAX_PLAUSIBLE_PAGE_COUNT = 2000
YEAR_LIKE_MIN = 1800
YEAR_LIKE_MAX = 2030


def normalize_location(value, loc_map):
    """Map location variants to canonical form."""
    if not value or not loc_map:
        return value
    return loc_map.get(value, value)


def normalize_all_locations(value, loc_map):
    """Normalize each location in a JSON-serialized list."""
    if not value or not loc_map:
        return value
    try:
        locs = json.loads(value)
        normalized = [loc_map.get(loc, loc) for loc in locs]
        return json.dumps(
            list(dict.fromkeys(normalized))
        )  # deduplicate, preserve order
    except (json.JSONDecodeError, TypeError):
        return value


def clean_publisher(value, reject_patterns):
    """Reject garbage publisher values. Returns value or empty string.

    The table's patterns are case-sensitive and spell out the cases they mean
    ("^(Company|House|company|house)$"); read without case, the locator
    pattern "^p\\.\\s" refused names opening with an initial ("P. A. Norstedt
    Förlag", page 5056; "P. S. King & Son", page 6930).
    """
    if not value:
        return value
    value = re.sub(r"'{2,3}", "", value).strip()
    for pattern in reject_patterns:
        if re.search(pattern, value):
            return ""
    return value


def normalize_publisher(value, pub_map):
    """Map publisher variants to canonical form."""
    if not value or not pub_map:
        return value
    # Reverse lookup: check if value is in any variant list
    for canonical, variants in pub_map.items():
        if value in variants:
            return canonical
    return value


def clean_translator(value):
    """Fix mojibake and strip non-person suffixes from translator field."""
    if not value:
        return value
    # Fix mojibake
    if has_mojibake(value):
        value = fix_encoding(value)
    # Strip afterword/foreword suffixes
    cleaned = TRANSLATOR_SUFFIX_RE.sub("", value).strip().rstrip(".,;:")
    return cleaned if len(cleaned) >= 3 else value


def validate_page_count(value):
    """Reject implausible page counts (outliers and year-like values)."""
    if not value:
        return value
    try:
        n = int(value)
    except (ValueError, TypeError):
        return value
    if n > MAX_PLAUSIBLE_PAGE_COUNT:
        return ""
    if YEAR_LIKE_MIN <= n <= YEAR_LIKE_MAX:
        return ""
    return value


# Value fields read from the dump text. Stage 01 keeps the text in the dump's
# form (the escaped quote \" included) because reviewed selectors and hashes address it; a value
# leaves that form here, before the mapping tables compare it. The JSON list
# fields are unescaped per item.
UNESCAPED_SCALAR_FIELDS = (
    "page_title",
    "redirect_target",
    "title",
    "original_title",
    "publisher",
    "location",
    "translator",
)
UNESCAPED_LIST_FIELDS = (
    "all_locations",
    "see_also",
    "reprints",
    "translations",
    "content_items",
)


def unescape_row(row):
    """Bring every value field of a row out of the dump form (source_value)."""
    for field in UNESCAPED_SCALAR_FIELDS:
        if row.get(field):
            row[field] = source_value(row[field])
    for field in UNESCAPED_LIST_FIELDS:
        if row.get(field):
            items = json.loads(row[field])
            flat = [source_value(item) for item in items]
            if flat != items:
                row[field] = json.dumps(flat, ensure_ascii=False)
    return row


# Published flat values; page_title and redirect_target are source identifiers
# that stay as the dump gives them.
DAMAGE_CHECKED_SCALAR_FIELDS = (
    "title",
    "original_title",
    "publisher",
    "location",
    "translator",
)


def gap_damaged_values(row):
    """Empty every flat value that keeps a letter whose bytes were lost.

    No repair restores the letter, and guessing it would put a reading into
    the record that the source does not carry. The field names go to
    encoding_damaged_fields, from which stage 05 writes a review hint; a list
    loses only its damaged items.
    """
    damaged = []
    for field in DAMAGE_CHECKED_SCALAR_FIELDS:
        if has_damaged_letter(row.get(field, "")):
            row[field] = ""
            damaged.append(field)
    for field in UNESCAPED_LIST_FIELDS:
        if not row.get(field):
            continue
        items = json.loads(row[field])
        kept = [item for item in items if not has_damaged_letter(item)]
        if len(kept) != len(items):
            row[field] = json.dumps(kept, ensure_ascii=False) if kept else ""
            damaged.append(field)
    row["encoding_damaged_fields"] = json.dumps(damaged) if damaged else ""
    return damaged


# --- Main ---


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Normalize deterministic or LLM-enriched parsed fields."
    )
    parser.add_argument(
        "--input",
        choices=("03", "03b"),
        default="03b",
        help="Select the parsed input explicitly; stale intermediates are never auto-selected.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    input_path = STEP_03B_OUTPUT if args.input == "03b" else STEP_03_OUTPUT
    rows = load_csv(input_path)
    log.info(f"Loaded {len(rows)} entries from {os.path.basename(input_path)}")

    # Load mapping tables (load_json fails fast when one is missing)
    loc_map = load_json("location_normalize.json")
    pub_reject = load_json("publisher_reject_patterns.json")
    reject_patterns = pub_reject.get("patterns", [])
    pub_map = load_json("publisher_normalize.json")

    # Counters
    stats = {
        "location_normalized": 0,
        "publisher_rejected": 0,
        "publisher_normalized": 0,
        "translator_cleaned": 0,
        "pagecount_rejected": 0,
    }

    damaged_values = 0
    for row in rows:
        unescape_row(row)
        damaged_values += len(gap_damaged_values(row))

        # Location
        old_loc = row.get("location", "")
        row["location"] = normalize_location(old_loc, loc_map)
        if row["location"] != old_loc and old_loc:
            stats["location_normalized"] += 1
        row["all_locations"] = normalize_all_locations(
            row.get("all_locations", ""), loc_map
        )

        # Publisher: reject garbage, then normalize variants
        old_pub = row.get("publisher", "")
        row["publisher"] = clean_publisher(old_pub, reject_patterns)
        if row["publisher"] != old_pub and old_pub:
            stats["publisher_rejected"] += 1
        if row["publisher"] and pub_map:
            old_pub2 = row["publisher"]
            row["publisher"] = normalize_publisher(old_pub2, pub_map)
            if row["publisher"] != old_pub2:
                stats["publisher_normalized"] += 1

        # Translator
        old_tr = row.get("translator", "")
        row["translator"] = clean_translator(old_tr)
        if row["translator"] != old_tr and old_tr:
            stats["translator_cleaned"] += 1

        # Page count
        old_pc = row.get("page_count", "")
        row["page_count"] = validate_page_count(old_pc)
        if row["page_count"] != old_pc and old_pc:
            stats["pagecount_rejected"] += 1

    # Write output
    write_csv(STEP_03C_OUTPUT, rows, PARSED_FIELDS)

    log.info(f"Wrote {len(rows)} entries to {os.path.basename(STEP_03C_OUTPUT)}")
    log.info(f"Values emptied for a lost byte: {damaged_values}")
    log.info("Normalization stats:")
    for key, count in stats.items():
        log.info(f"  {key}: {count}")


if __name__ == "__main__":
    main()
