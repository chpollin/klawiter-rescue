"""Validate frozen blind identity readings, then compare them with p07.

Run after collecting every answer shard. Reports are exploratory LLM proposals.
No answer is saved to an editorial journal and no link is approved.
"""

import csv
import json
import re
import sqlite3
import unicodedata
from collections import Counter
from contextlib import closing
from pathlib import Path

from _common import PROJECT_ROOT, VOLUMES
from blind_identity import PILOT, STRATA, _hash
from blind_wiki_search import INDEX, SOURCE
from p07b_overlap import CLAIMS, PUBLICATIONS, _jsonl

STATES = ("same", "part", "different_edition", "none_found", "unresolved")
PARTS = ("contains", "containedIn")
REVIEW_ACTIONS = {
    "same_target_not_proposed": "review_new_identity_candidate",
    "part_edge_not_proposed": "review_part_whole_direction",
    "same_page_target_proposed": "scope_wiki_publication",
    "same_page_other_scope": "scope_wiki_publication",
    "different_edition": "check_edition_difference",
    "unresolved": "resolve_conflicting_evidence",
    "wiki_evidence_unverified": "repair_evidence_anchor",
}


def _read(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _validation(
    case: dict, answer: dict, wiki_publications: dict[str, int], db: sqlite3.Connection
) -> list[str]:
    state, target = answer["state"], answer.get("target")
    if state not in STATES:
        raise ValueError(f"Unknown state in {case['case']}: {state}")
    if (
        answer.get("print_page") not in case["pdf_pages"]
        or not isinstance(answer.get("print_quote"), str)
        or not answer["print_quote"].strip()
        or not isinstance(answer.get("reason"), str)
        or not answer["reason"].strip()
    ):
        raise ValueError(f"Missing print evidence or reason in {case['case']}")
    queries = answer.get("queries")
    if (
        not isinstance(queries, list)
        or any(not isinstance(q, str) or not q.strip() for q in queries)
        or len({q.casefold().strip() for q in queries})
        < (2 if state == "none_found" else 1)
    ):
        raise ValueError(f"Missing independent queries in {case['case']}")
    if state == "part" and answer.get("direction") not in PARTS:
        raise ValueError(f"Missing part-whole direction in {case['case']}")
    if state == "none_found" and target is not None:
        raise ValueError(
            f"Unexpected target in a no-counterpart search: {case['case']}"
        )
    if state in {"same", "part", "different_edition"} and not target:
        raise ValueError(f"Missing Wiki target in {case['case']}")
    if not target:
        return []
    page = answer.get("wiki_page")
    issue = []
    if type(page) is not int or (
        target != f"klawiter:entry/{page}" and wiki_publications.get(target) != page
    ):
        issue.append("wiki_identifier_not_verified")
    row = db.execute("select text from wiki where rowid = ?", (page,)).fetchone()
    if row is None:
        issue.append("wiki_page_not_found")
    elif not _contains_quote(row[0], answer.get("wiki_quote") or ""):
        issue.append("wiki_quote_not_located")
    return issue


def _contains_quote(text: str, quote: str) -> bool:
    def normalized(value: str) -> str:
        return " ".join(
            re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value.casefold()))
        )

    excerpt = normalized(quote)
    return bool(excerpt and f" {excerpt} " in f" {normalized(text)} ")


def classification(
    answer: dict,
    candidates: set[str],
    part_edges: set[tuple[str, str]],
    wiki_publications: dict[str, int],
) -> str:
    state = answer["state"]
    if state not in {"same", "part"}:
        return state
    target = answer["target"]
    if state == "part":
        return (
            "part_edge_proposed"
            if (answer["direction"], target) in part_edges
            else "part_edge_not_proposed"
        )
    if target in candidates:
        return (
            "same_scoped_target_proposed"
            if target in wiki_publications
            else "same_page_target_proposed"
        )
    page = answer["wiki_page"]
    if f"klawiter:entry/{page}" in candidates or any(
        wiki_publications.get(candidate) == page for candidate in candidates
    ):
        return "same_page_other_scope"
    return "same_target_not_proposed"


def _summaries(rows: list[dict]) -> list[dict]:
    summaries = []
    selections = [("all", "all", rows)]
    selections += [
        (
            volume,
            stratum,
            [
                row
                for row in rows
                if (volume == "all" or row["volume"] == volume)
                and (stratum == "all" or row["stratum"] == stratum)
            ],
        )
        for volume in ("all", *VOLUMES)
        for stratum in ("all", *STRATA)
        if (volume, stratum) != ("all", "all")
    ]
    for volume, stratum, group in selections:
        counts = Counter(row["comparison"] for row in group)
        for value, numerator in sorted(counts.items()):
            summaries.append(
                {
                    "volume": volume,
                    "stratum": stratum,
                    "classification": value,
                    "numerator": numerator,
                    "denominator": len(group),
                    "share": numerator / len(group),
                }
            )
    return summaries


def _queue(rows: list[dict]) -> list[dict]:
    tasks = []
    for row in rows:
        action = REVIEW_ACTIONS.get(row["comparison"])
        if not action:
            continue
        answer = row["answer"]
        tasks.append(
            {
                "case": answer["case"],
                "action": action,
                "source_object": row["source_object"],
                "print_page": answer["print_page"],
                "wiki_target": answer.get("target"),
                "direction": answer.get("direction"),
                "prior_identity_candidates": len(row["candidate_ids"]),
                "state": "proposed",
            }
        )
    return sorted(tasks, key=lambda row: (row["action"], row["case"]))


def score(pilot: Path = PILOT) -> None:
    key = _read(pilot / "key.json")
    keys = key["cases"]
    for name, digest in key["input_sha256"].items():
        if _hash(PROJECT_ROOT / name) != digest:
            raise ValueError(f"Frozen input changed: {name}")
    wiki_publications = {}
    layers = sorted(PUBLICATIONS.glob("*.json"))
    if {p.name: _hash(p) for p in layers} != key["wiki_publication_sha256"]:
        raise ValueError("Frozen Wiki publication layer changed")
    for path in layers:
        layer = _read(path)
        for row in layer["publications"]:
            wiki_publications[row["id"]] = layer["sourcePageId"]

    packets = {
        row["case"]: row
        for volume in VOLUMES
        for row in _read(pilot / f"blind-{volume}.json")
    }
    answers = {}
    for path in sorted(pilot.glob("answers-*.json")):
        for answer in _read(path):
            case = answer["case"]
            if case in answers or case not in packets:
                raise ValueError(f"Duplicate or unexpected case {case}: {path.name}")
            answers[case] = (path.name, answer)
    if missing := keys.keys() - answers.keys():
        raise ValueError(f"Blind readings incomplete: {', '.join(sorted(missing))}")
    if keys.keys() != packets.keys():
        raise ValueError("Blind packets and key do not cover the same cases")

    part_edges = {row["object"]: set() for row in keys.values()}
    for edge in _jsonl(CLAIMS):
        if edge["predicate"] in PARTS and edge["subject"] in part_edges:
            part_edges[edge["subject"]].add((edge["predicate"], edge["object"]))

    rows = []
    with closing(sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("select sha256 from input").fetchone() != (_hash(SOURCE),):
            raise ValueError("Wiki text index no longer matches the source")
        for case, (shard, answer) in sorted(answers.items()):
            record = keys[case]
            candidates = set(record["candidates"])
            issues = _validation(packets[case], answer, wiki_publications, db)
            comparison = classification(
                answer, candidates, part_edges[record["object"]], wiki_publications
            )
            rows.append(
                {
                    "volume": packets[case]["volume"],
                    "stratum": record["stratum"],
                    "source_object": record["object"],
                    "comparison": comparison
                    if not issues
                    else "wiki_evidence_unverified",
                    "comparison_before_evidence_check": comparison,
                    "evidence_issues": issues,
                    "answer_shard": shard,
                    "answer": answer,
                    "candidate_ids": sorted(candidates),
                }
            )
    metrics = _summaries(rows)
    queue = _queue(rows)
    report = {
        "state": "agent_proposals",
        "sampling": "equal strata, diagnostic only; no corpus-wide rate",
        "reviewed_cases": len(rows),
        "wiki_source_sha256": _hash(SOURCE),
        "key_sha256": _hash(pilot / "key.json"),
        "answer_sha256": {name: _hash(pilot / name) for name, _ in answers.values()},
        "metrics": metrics,
        "review_queue": queue,
        "cases": rows,
    }
    out = pilot / "comparison.json"
    tmp = out.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(out)
    for name, data in (("metrics", metrics), ("review-queue", queue)):
        target = pilot / f"{name}.csv"
        tmp = target.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle, fieldnames=list(data[0]) if data else ["case"]
            )
            writer.writeheader()
            writer.writerows(data)
        tmp.replace(target)
    print(f"OK {len(rows)} blind answers; {out}")


if __name__ == "__main__":
    score()
