"""Audit print and Wiki merge candidates and replay a reversible local trial.

Run uv run --locked python pipeline/print_volumes/merge_lab.py after p03, p07
and the Wiki projection. Output stays in the ignored print report directory.
"""

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

from _common import VOLUMES, write_report
from p07b_overlap import CLAIMS, KLAWITER, PUBLICATIONS, RECORDS

IDENTITY = "samePublicationAs"
PART_RELATIONS = frozenset({"contains", "containedIn"})
BIBLIOGRAPHIC = frozenset({"title", "year", "place", "publisher"})
FIELDS = (
    "title",
    "subtitle",
    "year",
    "place",
    "publisher",
    "extent",
    "language",
    "printing",
    "relation",
)
CASE_212 = ("claim:4ddaf4f4627f4dde", "claim:806a5ba38c391c6a")
CASE_AMOK = ("claim:8b469145d01a0ded", "claim:e35f4d09d4f9ce1e")
CASE_PART = "claim:30ae5bd47d418e37"


def _jsonl(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8") as stream:
        yield from (json.loads(line) for line in stream if line.strip())


def _hash(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in paths:
        with path.open("rb") as handle:
            item = hashlib.file_digest(handle, "sha256")
        digest.update(path.name.encode())
        digest.update(b"\0")
        digest.update(item.digest())
    return digest.hexdigest()


def _normalize(value: str | int | None) -> str:
    return " ".join(
        re.findall(
            r"[^\W_]+", unicodedata.normalize("NFKC", str(value or "")).casefold()
        )
    )


def _wiki(paths: list[Path]) -> tuple[dict[str, dict], dict[str, dict]]:
    source = json.loads(KLAWITER.read_text(encoding="utf-8"))
    main_entries = [
        row
        for row in source["entries"]
        if row.get("pageNamespace", 0) == 0 and row.get("sourcePageId") is not None
    ]
    entries = {row["sourcePageId"]: row for row in main_entries}
    if len(entries) != len(main_entries):
        raise ValueError("Repeated Wiki source page identifier")
    records = {}
    structured = set()
    for path in paths:
        layer = json.loads(path.read_text(encoding="utf-8"))
        page = layer["sourcePageId"]
        for row in layer["publications"]:
            if row["id"] in records:
                raise ValueError(f"Repeated Wiki publication identifier: {row['id']}")
            structured.add(page)
            entry = entries[page]
            records[row["id"]] = {
                "source_page": page,
                "source_text": entry.get("sourceTextId"),
                "title": row.get("title"),
                "year": row.get("year"),
                "place": " / ".join(row.get("places") or []),
                "publisher": row.get("publisher"),
                "extent": (row.get("extent") or {}).get("numbered"),
                "language": row.get("language") or entry.get("language"),
                "printing": row.get("editionStatement"),
            }
    pages = {}
    for page, row in entries.items():
        key = f"klawiter:entry/{page}"
        pages[key] = {
            "source_page": page,
            "source_text": row.get("sourceTextId"),
            "title": row.get("title"),
            "year": row.get("year"),
            "place": row.get("location"),
            "publisher": row.get("publisher"),
            "extent": row.get("pageCount"),
            "language": row.get("language"),
        }
        if page not in structured:
            records[key] = pages[key]
    return records, pages


def _value(node: dict, key: str) -> str | int | None:
    return (node.get(key) or {}).get("value")


def _print(paths: list[Path]) -> dict[str, dict]:
    records = {}
    anchors: set[tuple[str, tuple[int, int]]] = set()
    for path in paths:
        for record in _jsonl(path):
            for row in record["objects"]:
                key = row["id"]
                anchor = record["id"], tuple(row["span"])
                if key in records or anchor in anchors:
                    raise ValueError(f"Repeated print identifier or passage: {key}")
                anchors.add(anchor)
                inherited = row.get("inherited") or {}
                imprints = row.get("imprints") or []
                imprint = imprints[0] if len(imprints) == 1 else {}
                extent = (row.get("extent") or {}).get("parts") or []
                first_extent = next(
                    (part for part in extent if part["kind"] == "counted"), {}
                )
                records[key] = {
                    "source_record": record["id"],
                    "source_sha256": record["sha256"],
                    "source_span": row["span"],
                    "volume": record["volume"],
                    "page": record["page"],
                    "title": _value(row, "title"),
                    "subtitle": _value(row, "subtitle"),
                    "year": _value(imprint, "year"),
                    "place": _value(imprint, "place"),
                    "publisher": _value(imprint, "publisher"),
                    "extent": _value(first_extent, "text"),
                    "language": _value(row, "language")
                    or _value(inherited, "language"),
                    "printing": " / ".join(
                        str(_value(note, "text"))
                        for note in row.get("edition_notes", [])
                        if note["kind"] in {"thousand", "printing"}
                    ),
                    "relation": _value(row.get("relation") or {}, "kind"),
                }
    return records


def _blocks(
    records: dict[str, dict], fields: tuple[str, ...]
) -> tuple[int, list[list[str]]]:
    index: dict[tuple, list[str]] = defaultdict(list)
    for key, row in records.items():
        values = tuple(_normalize(row.get(field)) for field in fields)
        if all(values):
            index[values].append(key)
    return sum(map(len, index.values())), sorted(
        sorted(ids) for ids in index.values() if len(ids) > 1
    )


def _conflicts(members: list[str], records: dict[str, dict]) -> dict:
    differences = {}
    for field in FIELDS:
        values = {key: records.get(key, {}).get(field) for key in members}
        if len({_normalize(v) for v in values.values() if _normalize(v)}) > 1:
            differences[field] = values
    return differences


def _field_preview(
    members: list[str], records: dict[str, dict], differences: dict
) -> dict:
    result = {}
    for field in FIELDS:
        readings = {
            key: records.get(key, {}).get(field)
            for key in members
            if _normalize(records.get(key, {}).get(field))
        }
        if not readings:
            continue
        if field in differences:
            status = "conflict"
        elif len(readings) == 1:
            status = "single_source_proposal"
        else:
            status = "agreement"
        result[field] = {"status": status, "readings": readings}
    return result


def _components(pairs: Iterator[tuple[str, str]]) -> list[list[str]]:
    neighbors: dict[str, set[str]] = defaultdict(set)
    for left, right in pairs:
        neighbors[left].add(right)
        neighbors[right].add(left)
    seen: set[str] = set()
    groups = []
    for seed in sorted(neighbors):
        if seed in seen:
            continue
        members, pending = {seed}, [seed]
        while pending:
            fresh = neighbors[pending.pop()] - members
            members.update(fresh)
            pending.extend(fresh)
        seen.update(members)
        groups.append(sorted(members))
    return groups


def _pair(claim: dict) -> tuple[str, str]:
    return claim["subject"], claim["object"]


def preview(
    selected: list[dict],
    excluded: list[dict],
    parts: set[tuple[str, str]],
    records: dict[str, dict],
) -> dict:
    """Replay synthetic selections. Reject an entire conflicting component."""
    if any(claim["predicate"] != IDENTITY for claim in (*selected, *excluded)):
        raise ValueError("Preview accepts edition identity proposals only")
    negative = {_pair(claim) for claim in excluded}
    active = [claim for claim in selected if _pair(claim) not in negative]
    groups, blocked = [], []
    for members in _components(_pair(claim) for claim in active):
        member_set = set(members)
        links = [c for c in active if set(_pair(c)) <= member_set]
        reasons = set()
        if sum(key.startswith("klawiter:") for key in members) > 1:
            reasons.add("multiple_wiki_targets")
        if any(
            key.startswith("klawiter:entry/") and key != "klawiter:entry/212"
            for key in members
        ):
            reasons.add("wiki_publication_scope_unresolved")
        for left, right in (
            (left, right)
            for left in members
            if not left.startswith("klawiter:")
            for right in members
            if right.startswith("klawiter:")
        ):
            if (left, right) in parts:
                reasons.add("part_whole_proposal")
            if (left, right) in negative:
                reasons.add("excluded_identity_reachable")
        differences = _conflicts(members, records)
        if "year" in differences:
            reasons.add("different_read_years")
        row = {
            "members": members,
            "identity_claims": sorted({link["id"] for link in links}),
            "conflicting_readings": differences,
        }
        if reasons:
            blocked.append({**row, "reasons": sorted(reasons)})
        else:
            # Content identifier for a replay, not a persistent publication URI.
            key = hashlib.sha256(json.dumps(members).encode()).hexdigest()[:20]
            groups.append(
                {
                    "preview_id": f"trial:{key}",
                    "fields": _field_preview(members, records, differences),
                    **row,
                }
            )
    return {
        "selected": sorted({claim["id"] for claim in selected}),
        "excluded": sorted({claim["id"] for claim in excluded}),
        "groups": groups,
        "blocked": blocked,
    }


def audit(
    selected_ids: tuple[str, ...] = (), excluded_ids: tuple[str, ...] = ()
) -> dict:
    publication_files = sorted(PUBLICATIONS.glob("*.json"))
    print_files = [RECORDS / f"entries-{volume}.jsonl" for volume in VOLUMES]
    if not publication_files:
        raise ValueError("Missing Wiki publication layer")
    wiki, wiki_pages = _wiki(publication_files)
    printed = _print(print_files)
    records = wiki_pages | wiki | printed
    all_claim_ids: set[str] = set()
    edges: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    claims = {}
    counts: Counter = Counter()
    named_wiki: set[str] = set()
    named_wiki_pages: set[str] = set()
    named_print: set[str] = set()
    typed_evidence_issues: list[dict] = []
    sample_ids = {*CASE_212, *CASE_AMOK, CASE_PART, *selected_ids, *excluded_ids}
    for claim in _jsonl(CLAIMS):
        key = claim["id"]
        if key in all_claim_ids or claim["state"] != "proposed":
            raise ValueError(f"Duplicate or non-proposed concordance claim: {key}")
        all_claim_ids.add(key)
        predicate = claim["predicate"]
        counts[predicate] += 1
        named_wiki.add(claim["object"])
        page = claim["evidence"].get("wiki_page")
        if page is not None:
            named_wiki_pages.add(f"klawiter:entry/{page}")
        if claim["subject"] in printed:
            named_print.add(claim["subject"])
        if predicate in (IDENTITY, *PART_RELATIONS):
            edges[(*_pair(claim), predicate)].append(key)
            witness = printed.get(claim["subject"], {})
            anchor = claim["evidence"]["print"]
            issues = []
            if (anchor["record"], anchor["sha256"]) != (
                witness.get("source_record"),
                witness.get("source_sha256"),
            ):
                issues.append("print_anchor_missing_or_changed")
            if claim["object"] not in records:
                issues.append("wiki_endpoint_missing")
            if issues:
                typed_evidence_issues.append({"claim": key, "issues": issues})
        if key in sample_ids:
            claims[key] = claim

    by_source = {}
    for source, rows in (("wiki", wiki), ("print", printed)):
        by_source[source] = {"records": len(rows)}
        for label, fields in (
            ("title_year", ("title", "year")),
            ("imprint", tuple(sorted(BIBLIOGRAPHIC))),
        ):
            eligible, groups = _blocks(rows, fields)
            by_source[source][label] = {
                "eligible_records": eligible,
                "candidate_groups": len(groups),
                "candidate_records": sum(map(len, groups)),
                "groups": [
                    {
                        "members": members,
                        "different_readings": _conflicts(members, rows),
                    }
                    for members in groups
                ],
            }
    by_source["wiki"]["wiki_page_records_without_page_claim"] = sorted(
        wiki_pages.keys()
        - named_wiki
        - named_wiki_pages
        - {
            f"klawiter:entry/{wiki[key]['source_page']}"
            for key in wiki.keys() & named_wiki
        }
    )
    by_source["print"]["objects_without_object_claim"] = sorted(
        printed.keys() - named_print
    )

    directed_parts = {(left, right) for left, right, p in edges if p in PART_RELATIONS}
    identity = {(left, right) for left, right, p in edges if p == IDENTITY}
    groups = _components(iter(identity))
    targets_by_print: dict[str, set[str]] = defaultdict(set)
    for left, right in identity:
        targets_by_print[left].add(right)

    if missing := sample_ids - claims.keys():
        raise ValueError(f"Unknown concordance claim IDs: {', '.join(sorted(missing))}")
    if any(
        claims[key]["predicate"] != IDENTITY for key in (*selected_ids, *excluded_ids)
    ):
        raise ValueError("Select and withdraw accept edition identity proposals only")
    for key in sorted(sample_ids):
        claim = claims[key]
        evidence = claim["evidence"]["print"]
        witness = printed[claim["subject"]]
        if (evidence["record"], evidence["sha256"]) != (
            witness["source_record"],
            witness["source_sha256"],
        ):
            raise ValueError(f"Stale print evidence for {key}")

    case_212 = [claims[key] for key in CASE_212]
    case_amok = [claims[key] for key in CASE_AMOK]
    part = claims[CASE_PART]
    optional_trial = {}
    if selected_ids or excluded_ids:
        optional_trial["custom_selection"] = preview(
            [claims[key] for key in selected_ids],
            [claims[key] for key in excluded_ids],
            directed_parts,
            records,
        )
    return {
        "status": "local-experiment",
        "input_sha256": {
            "wiki_projection": _hash([KLAWITER]),
            "wiki_publications": _hash(publication_files),
            "print_records": _hash(print_files),
            "concordance": _hash([CLAIMS]),
        },
        "within_sources": by_source,
        "concordance": {
            "proposed_claim_rows_by_predicate": dict(counts),
            "typed_edges": [
                {
                    "subject": left,
                    "object": right,
                    "predicate": predicate,
                    "state": "proposed",
                    "claim_ids": sorted(ids),
                }
                for (left, right, predicate), ids in sorted(edges.items())
            ],
            "distinct_identity_pairs": len(identity),
            "identity_pairs_also_typed_as_part_whole": len(identity & directed_parts),
            "typed_evidence_issues": typed_evidence_issues,
            "print_objects_with_multiple_identity_targets": sum(
                len(ids) > 1 for ids in targets_by_print.values()
            ),
            "naive_closure_experiment": {
                "connected_components": len(groups),
                "components_with_multiple_wiki_targets": sum(
                    sum(key.startswith("klawiter:") for key in group) > 1
                    for group in groups
                ),
                "largest_members": len(max(groups, key=len, default=[])),
            },
        },
        "replay": {
            **optional_trial,
            "case_212_both_proposals_selected": preview(
                case_212, [], directed_parts, records
            ),
            "case_212_second_proposal_withdrawn": preview(
                case_212, case_212[1:], directed_parts, records
            ),
            "amok_competing_editions": preview(case_amok, [], directed_parts, records),
            "part_whole_kept_directional": {
                "claim_id": part["id"],
                "subject": part["subject"],
                "predicate": part["predicate"],
                "object": part["object"],
                "state": part["state"],
            },
            "support": {
                key: {
                    "state": claim["state"],
                    "producer": claim["producer"],
                    "print_anchor": claim["evidence"]["print"],
                    "wiki_anchor": records.get(claim["object"], {}),
                    "wiki_line_role": claim["evidence"].get("line_role"),
                }
                for key, claim in claims.items()
            },
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--select", action="append", default=[], metavar="CLAIM_ID")
    parser.add_argument("--withdraw", action="append", default=[], metavar="CLAIM_ID")
    args = parser.parse_args()
    trial = bool(args.select or args.withdraw)
    report = write_report(
        "merge_lab_custom" if trial else "merge_lab",
        audit(tuple(args.select), tuple(args.withdraw)),
    )
    print(f"OK {report}")


if __name__ == "__main__":
    main()
