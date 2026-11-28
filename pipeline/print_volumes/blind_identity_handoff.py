"""Prepare and validate a local editorial handoff for the blind identity audit.

Run with uv run --locked python pipeline/print_volumes/blind_identity_handoff.py.
Read packet.json and fill responses.csv under the ignored handoff directory.
Then pass --responses PATH to validate answers against the same evidence run.
For an unlisted Wiki counterpart, enter its page ID as klawiter:entry/<ID>
and copy an edition-specific source passage of at least eight words.
The handoff records no project decisions and does not modify source data.
"""

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import defaultdict
from collections.abc import Iterator
from contextlib import closing, contextmanager
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from _common import PRINT_DIR, SECTIONS, VOLUMES
from blind_identity import PILOT, _dump, _hash
from blind_identity_compare import PARTS, STATES, _contains_quote, _read
from blind_wiki_search import INDEX, SOURCE
from p07b_overlap import CLAIMS, PUBLICATIONS, RECORDS, _jsonl

FORM = (
    "run_id",
    "case",
    "outcome",
    "wiki_target",
    "direction",
    "edition_quote",
    "reason",
    "reviewer",
)
EDITION_OUTCOMES = frozenset({"same", "part", "different_edition"})
MIN_NEW_QUOTE_WORDS = 8


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _by_id(rows: list[dict], key: str) -> dict[str, dict]:
    index = {row[key]: row for row in rows}
    if len(index) != len(rows):
        raise ValueError(f"Duplicate {key} in frozen blind inputs")
    return index


def _queue(pilot: Path, report: dict) -> dict[str, dict]:
    queue = _by_id(report["review_queue"], "case")
    with (pilot / "review-queue.csv").open(encoding="utf-8-sig", newline="") as handle:
        csv_rows = _by_id(list(csv.DictReader(handle)), "case")
    expected = {
        case: {key: "" if value is None else str(value) for key, value in row.items()}
        for case, row in queue.items()
    }
    if csv_rows != expected:
        raise ValueError("review-queue.csv does not match comparison.json")
    return queue


def _claims(objects: set[str], key: dict) -> dict[str, list[dict]]:
    if (
        _hash(CLAIMS)
        != key["input_sha256"]["data/print/derived/claims/concordance.jsonl"]
    ):
        raise ValueError("Concordance has changed since the blind run")
    claims: dict[str, list[dict]] = defaultdict(list)
    for row in _jsonl(CLAIMS):
        if row["subject"] in objects and row["predicate"] in (
            "samePublicationAs",
            *PARTS,
        ):
            claims[row["subject"]].append(row)
    return claims


def _print_records(entries: set[str]) -> dict[str, dict]:
    return {
        row["id"]: row
        for volume in VOLUMES
        for row in _jsonl(RECORDS / f"entries-{volume}.jsonl")
        if row["id"] in entries
    }


def _print_evidence(pilot: Path, blind: dict, key: dict, record: dict) -> dict:
    volume = blind["volume"]
    start, end = blind["object_span"]
    obj = next((x for x in record["objects"] if x["id"] == blind["object"]), None)
    if (
        blind["object"] != key["object"]
        or blind["entry"] != key["entry"]
        or not obj
        or obj["span"] != [start, end]
        or record["text"][start:end] != blind["print_passage"]
        or _digest(record["text"]) != key["source_sha256"]
        or blind["pdf_pages"] != list(range(record["page"], record["page_end"] + 1))
    ):
        raise ValueError(f"Print evidence changed for {blind['case']}")
    pages = []
    for number in blind["pdf_pages"]:
        image = pilot / "pages" / volume / f"{number:04}.png"
        pages.append(
            {
                "page": number,
                "image": "../" + image.relative_to(pilot).as_posix(),
                "image_sha256": _hash(image),
            }
        )
    return {
        "volume": volume,
        "record": key["entry"],
        "record_sha256": key["source_sha256"],
        "object": key["object"],
        "span": [start, end],
        "passage": blind["print_passage"],
        "entry_context": blind["entry_context"],
        "pdf_pages": pages,
    }


@contextmanager
def _pinned_wiki(digest: str) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("select sha256 from input").fetchone() != (digest,):
            raise ValueError("Wiki search index belongs to another blind run")
        if _hash(SOURCE) != digest:
            raise ValueError("Wiki source has changed since the blind run")
        yield db


def _wiki_evidence(
    db: sqlite3.Connection, target: str, page: int, quotes: list[str], key: dict
) -> dict:
    row = db.execute("select title, text from wiki where rowid = ?", (page,)).fetchone()
    if row is None:
        raise ValueError(f"Missing Wiki source page {page} for {target}")
    title, text = row
    scope = None
    if target.startswith("klawiter:publication/"):
        path = PUBLICATIONS / f"{page}.json"
        if _hash(path) != key["wiki_publication_sha256"][path.name]:
            raise ValueError(f"Wiki publication layer changed for page {page}")
        layer = _read(path)
        publication = next(
            (x for x in layer["publications"] if x["id"] == target), None
        )
        if layer["sourcePageId"] != page or publication is None:
            raise ValueError(f"Missing scoped publication {target}")
        scope = publication["sourceSlice"]
        excerpt = text[scope["start"] : scope["end"]]
        if _digest(excerpt) != scope["sha256"]:
            raise ValueError(f"Changed Wiki publication slice for {target}")
    elif target != f"klawiter:entry/{page}":
        raise ValueError(f"Wiki target {target} does not belong to page {page}")

    return {
        "page": page,
        "title": title,
        "page_sha256": _digest(text),
        "verified_quotes": sorted(
            {q for q in quotes if q and _contains_quote(text, q)}
        ),
        "publication_slice": scope,
    }


def _case(
    pilot: Path,
    task: dict,
    row: dict,
    blind: dict,
    key: dict,
    claims: list[dict],
    records: dict[str, dict],
    db: sqlite3.Connection,
    run: dict,
) -> dict:
    case = task["case"]
    if (
        task["source_object"] != row["source_object"]
        or row["source_object"] != key["object"]
    ):
        raise ValueError(f"Case sources disagree for {case}")
    pairs = defaultdict(list)
    for claim in claims:
        if claim["predicate"] == "samePublicationAs":
            pairs[claim["object"]].append(claim["id"])
    if (
        {target: sorted(ids) for target, ids in pairs.items()}
        != {target: sorted(ids) for target, ids in key["candidates"].items()}
        or task["prior_identity_candidates"] != len(pairs)
        or sorted(pairs) != sorted(row["candidate_ids"])
    ):
        raise ValueError(f"Frozen identity suggestions disagree for {case}")
    answer = row["answer"]
    sources: dict[tuple[str, int], list[str]] = defaultdict(list)
    if answer["target"]:
        sources[answer["target"], answer["wiki_page"]].append(answer["wiki_quote"])
    for suggestion in claims:
        evidence = suggestion["evidence"]
        sources[suggestion["object"], evidence["wiki_page"]].append(
            evidence["wiki_line"]
        )
    wiki = {
        target: _wiki_evidence(db, target, page, quotes, run)
        for (target, page), quotes in sources.items()
    }
    return {
        "case": case,
        "task": task["action"],
        "print": _print_evidence(pilot, blind, key, records[key["entry"]]),
        "wiki": wiki,
        "agent_proposal": answer,
        "original_suggestions": sorted(claims, key=lambda item: item["id"]),
    }


def prepare(pilot: Path = PILOT) -> dict:
    report, key = (_read(pilot / name) for name in ("comparison.json", "key.json"))
    if report["key_sha256"] != _hash(pilot / "key.json"):
        raise ValueError("comparison.json belongs to another frozen key")
    answer_hashes = {path.name: _hash(path) for path in pilot.glob("answers-*.json")}
    if answer_hashes != report["answer_sha256"]:
        raise ValueError("Blind answers have changed since the comparison")
    queue = _queue(pilot, report)
    cases = _by_id(
        [dict(row, case=row["answer"]["case"]) for row in report["cases"]], "case"
    )
    blind = _by_id(
        [row for volume in VOLUMES for row in _read(pilot / f"blind-{volume}.json")],
        "case",
    )
    claims = _claims({row["source_object"] for row in queue.values()}, key)
    records = _print_records({key["cases"][case]["entry"] for case in queue})
    for volume, digest in key["pdf_sha256"].items():
        if _hash(PRINT_DIR / SECTIONS["volumes"][volume]["file"]) != digest:
            raise ValueError(f"Print volume {volume} changed since the blind run")
    with _pinned_wiki(report["wiki_source_sha256"]) as db:
        tasks = [
            _case(
                pilot,
                task,
                cases[case],
                blind[case],
                key["cases"][case],
                claims[task["source_object"]],
                records,
                db,
                key,
            )
            for case, task in queue.items()
        ]
    packet = {
        "schema_version": 1,
        "source_hashes": {
            name: _hash(pilot / name)
            for name in ("comparison.json", "key.json", "review-queue.csv")
        },
        "pdf_sha256": key["pdf_sha256"],
        "wiki_source_sha256": report["wiki_source_sha256"],
        "tasks": tasks,
    }
    return dict(
        packet, run_id=_digest(json.dumps(packet, sort_keys=True, ensure_ascii=False))
    )


def _discover_wiki(row: dict, packet: dict) -> dict:
    case, target, quote = row["case"], row["wiki_target"], row["edition_quote"]
    match = re.fullmatch(r"klawiter:entry/([1-9][0-9]{0,18})", target)
    if match is None or (page := int(match[1])) >= 2**63:
        raise ValueError(
            f"{case}: choose a Wiki target in the evidence packet or submit an "
            "unlisted page as klawiter:entry/<positive ID> with an edition quote"
        )
    if len(re.findall(r"[^\W_]+", quote)) < MIN_NEW_QUOTE_WORDS:
        raise ValueError(
            f"{case}: copy an edition quote of at least {MIN_NEW_QUOTE_WORDS} words "
            "for an unlisted Wiki page"
        )
    digest = packet["wiki_source_sha256"]
    with _pinned_wiki(digest) as db:
        evidence = _wiki_evidence(db, target, page, [quote], packet)
    if not evidence["verified_quotes"]:
        raise ValueError(f"{case}: edition quote not found in Wiki source page {page}")
    return dict(evidence, wiki_source_sha256=digest)


def _validate_outcome(row: dict, task: dict, packet: dict) -> dict | None:
    outcome = row["outcome"]
    if outcome not in STATES or not row["reviewer"] or not row["reason"]:
        raise ValueError(f"{row['case']}: supply an outcome, reviewer and reason")
    direction = row["direction"]
    if (outcome == "part" and direction not in PARTS) or (
        outcome != "part" and direction
    ):
        raise ValueError(
            f"{row['case']}: direction is required only for a part outcome"
        )
    target, quote = row["wiki_target"], row["edition_quote"]
    if outcome not in EDITION_OUTCOMES:
        if target or quote:
            raise ValueError(
                f"{row['case']}: unresolved or absent counterparts must stay unlinked"
            )
        return None
    evidence = task["wiki"].get(target)
    if evidence is None:
        return _discover_wiki(row, packet)
    if evidence["publication_slice"]:
        if quote:
            raise ValueError(
                f"{row['case']}: omit the edition quote for a scoped publication"
            )
    elif not quote or quote not in {
        value.strip() for value in evidence["verified_quotes"]
    }:
        raise ValueError(f"{row['case']}: copy a verified quote for the edition scope")
    return None


def validate_answers(packet: dict, rows: list[dict]) -> list[dict]:
    index = _by_id(packet["tasks"], "case")
    seen = set()
    answers = []
    for raw in rows:
        if raw.keys() != set(FORM) or any(
            not isinstance(value, str) for value in raw.values()
        ):
            raise ValueError("Unexpected or incomplete response CSV columns")
        row = {field: raw[field].strip() for field in FORM}
        case = row["case"]
        if row["run_id"] != packet["run_id"]:
            raise ValueError(f"{case}: stale response run ID")
        if case not in index or case in seen:
            raise ValueError(f"Unknown or duplicate response case: {case}")
        seen.add(case)
        if any(row[field] for field in FORM[2:]):
            evidence = _validate_outcome(row, index[case], packet)
            answers.append(
                dict(row, discovered_wiki_evidence=evidence) if evidence else row
            )
    return answers


def write_handoff(pilot: Path, packet: dict, response_path: Path | None) -> int:
    output = pilot / "handoff"
    output.mkdir(exist_ok=True)
    _dump(output / "packet.json", packet)
    form = output / "responses.csv"
    if not form.exists():
        with form.open("x", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(FORM)
            writer.writerows(
                (packet["run_id"], row["case"], *("" for _ in FORM[2:]))
                for row in packet["tasks"]
            )
    if response_path is None:
        return 0
    source = response_path.read_bytes()
    with StringIO(source.decode("utf-8-sig"), newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != list(FORM):
            raise ValueError("Response CSV header does not match the form")
        answers = validate_answers(packet, list(reader))
    with TemporaryDirectory(dir=output) as directory:
        path = Path(directory) / "validated-responses.json"
        _dump(
            path,
            {
                "run_id": packet["run_id"],
                "response_sha256": hashlib.sha256(source).hexdigest(),
                "state": "validated_handoff",
                "responses": answers,
            },
        )
        path.replace(output / path.name)
    return len(answers)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--responses", type=Path, help="CSV containing human review answers"
    )
    args = parser.parse_args()
    try:
        packet = prepare()
        count = write_handoff(PILOT, packet, args.responses)
    except (OSError, ValueError, KeyError, csv.Error, sqlite3.Error) as exc:
        parser.exit(1, f"FEHLER Blind identity handoff: {exc}\n")
    print(
        f"OK {len(packet['tasks'])} handoff cases, {count} validated responses in {PILOT / 'handoff'}"
    )


if __name__ == "__main__":
    main()
