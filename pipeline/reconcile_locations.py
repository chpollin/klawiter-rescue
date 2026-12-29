#!/usr/bin/env python3
"""
Reconcile locations from locations.json against Wikidata.

REFREEZING TOOL, NOT A PIPELINE STAGE. It calls live Wikidata services and
OVERWRITES docs/data/locations.json, a frozen, hash-bound Gate-2 input whose
SHA-256 is recorded in the Gate-2 manifest. Running it replaces that frozen
evidence; Gate 2 must be rebuilt and revalidated afterwards. It therefore
refuses to run without the explicit --i-am-refreezing switch.

Two-phase approach:
1. Wikidata Reconciliation API (fuzzy matching, multi-language)
2. SPARQL endpoint (structured metadata for matched Q-IDs)

Output: Updated locations.json with wikidataId, wikidataLabel, wikidataScore, countryQid.
Also writes locations_reconciliation_log.json for manual review.

wikidataId stays the QID of the matcher, because Gate 2 keeps it as the refused
candidate. The coordinates follow the decision: where it corrected the QID,
coordinatesFrom names the QID they belong to.

Usage: python pipeline/reconcile_locations.py --i-am-refreezing
       python pipeline/reconcile_locations.py --i-am-refreezing --coordinates-only
The second form asks no service. It reads the versioned Wikidata coordinates.
"""

import argparse
import json
import math
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib.config import (  # noqa: E402
    LOCATION_COORDINATES,
    LOCATION_DECISIONS,
    LOCATION_RECONCILIATION_LOG,
    LOCATIONS_JSON,
    write_json,
)

# Fix Windows console encoding
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LOCATIONS_PATH = Path(LOCATIONS_JSON)
LOG_PATH = Path(LOCATION_RECONCILIATION_LOG)
USER_AGENT = (
    "KlawitterBibliography/1.0 (https://github.com/chpollin/klawiter-rescue; research)"
)
RECON_BASE = "https://wikidata.reconci.link"
SPARQL_URL = "https://query.wikidata.org/sparql"
BATCH_SIZE = 20
DELAY_S = 2.0
MIN_SCORE = 70  # Minimum score for auto-accept
# Large cities have several defensible centres; beyond this it is another place.
MAX_DISTANCE_KM = 10


def distance_km(a: dict, b: dict) -> float:
    """Great-circle distance of two {lat, lng} points."""
    lat1, lng1, lat2, lng2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(h))


def load_decisions() -> dict[str, dict]:
    document = json.loads(Path(LOCATION_DECISIONS).read_text("utf-8"))
    return {item["subject"]: item for item in document["decisions"]}


def apply_coordinates(locations: dict, decisions: dict, places: dict) -> list[str]:
    """Move every place to its decided QID and return the names that moved.

    A place whose decision names no QID keeps its coordinates, and the map
    leaves it out.
    """
    moved = []
    for name, loc in locations.items():
        decision = decisions.get(name)
        matched = loc.get("wikidataId")
        qid = decision.get("qid") if decision else matched
        place = places.get(qid)
        if not place:
            continue
        loc.pop("coordinatesFrom", None)
        if matched and matched != qid:
            loc["coordinatesFrom"] = qid
            if place.get("countryQid"):
                loc["countryQid"] = place["countryQid"]
        if distance_km(loc, place) > MAX_DISTANCE_KM:
            loc["lat"], loc["lng"] = place["lat"], place["lng"]
            moved.append(name)
    return moved


def clean_name(name: str) -> list[str]:
    """Generate search variants for a location name."""
    variants = []
    clean = name.rstrip("?").strip()

    # Bracketed alternatives: "Tiranë (Tirana)" → ["Tiranë", "Tirana"]
    m = re.match(r"^(.+?)\s*[\[(](.+?)[\])]$", clean)
    if m:
        variants.append(m.group(1).strip())
        variants.append(m.group(2).strip())

    # Slash variants: "Moskva / Vladivostok" → ["Moskva", "Vladivostok"]
    if "/" in clean:
        for part in clean.split("/"):
            trimmed = part.strip().split(",")[0].strip()
            if len(trimmed) > 1:
                variants.append(trimmed)

    # State suffix: "San Francisco, CA" → "San Francisco"
    m2 = re.match(r"^(.+?),\s*[A-Z]{2,3}$", clean)
    if m2:
        variants.append(m2.group(1).strip())

    if clean not in variants:
        variants.append(clean)

    return list(dict.fromkeys(variants))  # dedupe, preserve order


def reconcile_batch(names: list[str], lang: str = "en") -> dict:
    """Query Wikidata Reconciliation API for a batch of names."""
    queries = {}
    for i, name in enumerate(names):
        queries[f"q{i}"] = {
            "query": name,
            "type": "Q486972",  # human settlement
            "limit": 3,
        }
    resp = requests.post(
        f"{RECON_BASE}/{lang}/api",
        data={"queries": json.dumps(queries)},
        headers={"User-Agent": USER_AGENT},
        timeout=60,
    )
    resp.raise_for_status()
    raw = resp.json()

    results = {}
    for i, name in enumerate(names):
        key = f"q{i}"
        hits = raw.get(key, {}).get("result", [])
        if hits:
            results[name] = hits
    return results


def sparql_metadata(qids: list[str]) -> dict:
    """Fetch coordinates and country for a batch of Q-IDs via SPARQL."""
    if not qids:
        return {}
    values = " ".join(f"wd:{q}" for q in qids)
    query = f"""
SELECT ?item ?coord ?countryItem WHERE {{
  VALUES ?item {{ {values} }}
  OPTIONAL {{ ?item wdt:P625 ?coord . }}
  OPTIONAL {{ ?item wdt:P17 ?countryItem . }}
}}
"""
    resp = requests.get(
        SPARQL_URL,
        params={"format": "json", "query": query},
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=60,
    )
    resp.raise_for_status()
    bindings = resp.json().get("results", {}).get("bindings", [])

    result = {}
    for b in bindings:
        uri = b.get("item", {}).get("value", "")
        qid = uri.split("/")[-1] if uri else None
        if not qid:
            continue

        coord = None
        wkt = b.get("coord", {}).get("value", "")
        m = re.match(r"Point\(([-\d.]+)\s+([-\d.]+)\)", wkt)
        if m:
            coord = {"lng": float(m.group(1)), "lat": float(m.group(2))}

        country_uri = b.get("countryItem", {}).get("value", "")
        country_qid = country_uri.split("/")[-1] if country_uri else None

        result[qid] = {"coord": coord, "countryQid": country_qid}

    return result


def pick_best_match(hits_by_lang: dict) -> dict | None:
    """Pick the best match from multi-language results: exact match first, then highest score."""
    all_hits = []
    for lang, hits in hits_by_lang.items():
        for h in hits:
            all_hits.append({**h, "_lang": lang})

    if not all_hits:
        return None

    # Prefer match=True, then highest score
    all_hits.sort(
        key=lambda h: (h.get("match", False), h.get("score", 0)), reverse=True
    )
    return all_hits[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--i-am-refreezing",
        action="store_true",
        help=(
            "Confirm that you intend to overwrite the frozen, hash-bound "
            "Gate-2 input docs/data/locations.json with live Wikidata results."
        ),
    )
    parser.add_argument(
        "--coordinates-only",
        action="store_true",
        help="Keep the matches and only set the coordinates, without network.",
    )
    args = parser.parse_args()
    if not args.i_am_refreezing:
        print(
            "REFUSED: this tool overwrites docs/data/locations.json, a frozen "
            "Gate-2 input whose SHA-256 is recorded in the Gate-2 manifest.\n"
            "Run again with --i-am-refreezing only if you intend to replace "
            "that frozen evidence, then rebuild and revalidate Gate 2.",
            file=sys.stderr,
        )
        sys.exit(2)

    locations = json.loads(LOCATIONS_PATH.read_text("utf-8"))
    print(f"Loaded {len(locations)} locations.")
    decisions = load_decisions()
    if args.coordinates_only:
        places = json.loads(Path(LOCATION_COORDINATES).read_text("utf-8"))["places"]
        moved = apply_coordinates(locations, decisions, places)
        write_json(str(LOCATIONS_PATH), locations, indent=2)
        print(f"Moved {len(moved)}: {', '.join(moved)}")
        return
    batch_failures = 0

    # Phase 1: Reconciliation API (multi-language)
    name_to_key = defaultdict(list)  # search_name → [original_keys]
    for key in locations:
        for variant in clean_name(key):
            name_to_key[variant].append(key)

    unique_names = list(name_to_key.keys())
    print(f"{len(unique_names)} unique search names.")

    # Reconcile in two languages: English + German
    all_results = defaultdict(dict)  # search_name → {lang: hits}

    for lang in ["en", "de"]:
        print(f"\nReconciling against {lang} endpoint...")
        batches = [
            unique_names[i : i + BATCH_SIZE]
            for i in range(0, len(unique_names), BATCH_SIZE)
        ]

        for bi, batch in enumerate(batches):
            print(
                f"  Batch {bi + 1}/{len(batches)} ({len(batch)} names)...",
                end=" ",
                flush=True,
            )
            try:
                results = reconcile_batch(batch, lang)
                matched = sum(1 for v in results.values() if v)
                print(f"{matched} matches")
                for name, hits in results.items():
                    all_results[name][lang] = hits
            except Exception as e:
                print(f"ERROR: {e}")
                batch_failures += 1
                if "429" in str(e):
                    print("  Rate limited, waiting 10s...")
                    time.sleep(10)
            time.sleep(DELAY_S)

    # Pick best match per original location key
    matches = {}  # original_key → {id, name, score, match}
    log = []

    for search_name, original_keys in name_to_key.items():
        hits_by_lang = all_results.get(search_name, {})
        if not hits_by_lang:
            continue

        for orig_key in original_keys:
            if orig_key in matches:
                continue  # already matched via another variant
            best = pick_best_match(hits_by_lang)
            if best and best.get("score", 0) >= MIN_SCORE:
                matches[orig_key] = {
                    "wikidataId": best["id"],
                    "wikidataLabel": best["name"],
                    "wikidataScore": round(best.get("score", 0)),
                    "matchExact": best.get("match", False),
                }
                log.append(
                    {
                        "location": orig_key,
                        "searchName": search_name,
                        "status": "matched",
                        **matches[orig_key],
                    }
                )
            elif best:
                log.append(
                    {
                        "location": orig_key,
                        "searchName": search_name,
                        "status": "low_score",
                        "wikidataId": best["id"],
                        "wikidataLabel": best["name"],
                        "wikidataScore": round(best.get("score", 0)),
                    }
                )

    # Log unmatched
    for key in locations:
        if key not in matches and not any(item["location"] == key for item in log):
            log.append({"location": key, "status": "unmatched"})

    matched_count = len(matches)
    total = len(locations)
    print(
        f"\nPhase 1 results: {matched_count}/{total} matched ({matched_count / total * 100:.1f}%)"
    )

    # Phase 2: SPARQL metadata for matched Q-IDs
    print("\nFetching SPARQL metadata...")
    all_qids = list(
        {m["wikidataId"] for m in matches.values()}
        | {d["qid"] for d in decisions.values() if d.get("qid")}
    )
    metadata = {}
    for i in range(0, len(all_qids), 50):
        batch = all_qids[i : i + 50]
        print(f"  SPARQL batch {i // 50 + 1} ({len(batch)} Q-IDs)...")
        try:
            batch_meta = sparql_metadata(batch)
            metadata.update(batch_meta)
        except Exception as e:
            print(f"  ERROR: {e}")
        time.sleep(1)

    print(f"  Metadata for {len(metadata)}/{len(all_qids)} Q-IDs.")

    # Phase 3: Update locations.json
    for key, match in matches.items():
        loc = locations[key]
        loc["wikidataId"] = match["wikidataId"]
        loc["wikidataLabel"] = match["wikidataLabel"]
        loc["wikidataScore"] = match["wikidataScore"]

        meta = metadata.get(match["wikidataId"], {})
        if meta.get("countryQid"):
            loc["countryQid"] = meta["countryQid"]

    places = {
        qid: {**meta["coord"], "countryQid": meta["countryQid"]}
        for qid, meta in metadata.items()
        if meta["coord"]
    }
    moved = apply_coordinates(locations, decisions, places)

    # Write results (atomic, LF-canonical bytes; these files are hash-bound
    # Gate-2 inputs).
    write_json(str(LOCATIONS_PATH), locations, indent=2)
    write_json(str(LOG_PATH), log, indent=2)

    if batch_failures:
        print(
            f"\nWARNING: {batch_failures} reconciliation batch(es) failed; "
            "the refrozen data is incomplete. Inspect the log before "
            "rebuilding Gate 2.",
            file=sys.stderr,
        )
        sys.exit(1)

    print("\nDone.")
    print(f"  Matched: {matched_count}/{total} ({matched_count / total * 100:.1f}%)")
    print(f"  Coordinate updates: {len(moved)}")
    print(f"  Log: {LOG_PATH}")
    print(f"  Updated: {LOCATIONS_PATH}")

    # Summary of unmatched
    unmatched = [item for item in log if item["status"] == "unmatched"]
    low_score = [item for item in log if item["status"] == "low_score"]
    if low_score:
        print(f"\n  Low score ({len(low_score)}, need review):")
        for item in low_score[:10]:
            print(
                f"    {item['location']} → {item['wikidataId']} ({item['wikidataLabel']}) score={item['wikidataScore']}"
            )
    if unmatched:
        print(f"\n  Unmatched ({len(unmatched)}):")
        for item in unmatched[:10]:
            print(f"    {item['location']}")


if __name__ == "__main__":
    main()
