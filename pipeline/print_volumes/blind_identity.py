"""Freeze and render a local Wiki/print identity audit.

Run uv run --locked --group print python pipeline/print_volumes/blind_identity.py.
Give reviewers only their volume's blind packet, images and Wiki sources.
"""

import hashlib
import json
import random
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from _common import DERIVED_DIR, PRINT_DIR, PROJECT_ROOT, SECTIONS, VOLUMES
from _heldout import (
    BENCH,
    BLIND_KEY,
    BLIND_KEY_2,
    REVIEW_HARD,
    REVIEW_SAMPLE,
    SAMPLES,
    is_held_out,
)
from p07b_overlap import CLAIMS, KLAWITER, PUBLICATIONS, RECORDS, _jsonl

PILOT = DERIVED_DIR / "curation" / "blind-identity"
SEED = 21220261128
PER_STRATUM = 10
STRATA = ("zero", "one", "multiple")
EXAMPLES = frozenset({"I/A/1", "I/D/19", "A2/C/p147l36", "A2/G/p564l2"})


def _hash(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _dump(path: Path, data: dict | list) -> None:
    payload = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != payload:
            raise ValueError(f"Frozen input changed: {path}")
        return
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)


def _dev_entries(path: Path) -> set[str]:
    data = json.loads(path.read_text(encoding="utf-8"))["units"]
    return {entry for p in data.values() for ids in p.values() for entry in ids}


def _stratum(count: int) -> str:
    return STRATA[min(count, 2)]


def _records() -> tuple[dict, dict]:
    excluded = _dev_entries(SAMPLES / "dev-sample.json") | EXAMPLES
    for marker in (
        BLIND_KEY,
        BLIND_KEY_2,
        REVIEW_SAMPLE,
        REVIEW_HARD,
        BENCH / "sample.json",
        BENCH / "v2" / "sample.json",
    ):
        if not marker.is_file():
            raise FileNotFoundError(f"Existing evaluation marker required: {marker}")
    previous = BENCH / "image-pilot" / "manifest.json"
    image_pages: dict[str, set[int]] = defaultdict(set)
    for row in json.loads(previous.read_text(encoding="utf-8"))["targets"]:
        image_pages[row["volume"]].add(row["page"])
    index: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for edge in _jsonl(CLAIMS):
        if edge["predicate"] == "samePublicationAs":
            index[edge["subject"]][edge["object"]].append(edge["id"])
    rng = random.Random(SEED)
    keys, frames, packets = {}, {}, {}
    for volume in VOLUMES:
        pools: dict[str, list[tuple[dict, dict]]] = {s: [] for s in STRATA}
        for record in _jsonl(RECORDS / f"entries-{volume}.jsonl"):
            if (
                record["kind"] != "entry"
                or record["id"] in excluded
                or is_held_out(record)
            ):
                continue
            if any(
                page in image_pages[volume]
                for page in range(record["page"], record["page_end"] + 1)
            ):
                continue
            for obj in record["objects"]:
                types = {t["value"] for t in obj.get("types", [])}
                if "reference" in types or (
                    "collection" in types and not obj.get("address")
                ):
                    continue
                pools[_stratum(len(index.get(obj["id"], ())))].append((record, obj))

        frames[volume] = {s: len(pools[s]) for s in STRATA}
        chosen, parents = [], set()
        for stratum in reversed(STRATA):
            pool = pools[stratum]
            rng.shuffle(pool)
            count = 0
            for record, obj in pool:
                if record["id"] in parents:
                    continue
                parents.add(record["id"])
                chosen.append((stratum, record, obj))
                count += 1
                if count == PER_STRATUM:
                    break
            if count != PER_STRATUM:
                raise ValueError(f"Insufficient distinct entries in {volume}/{stratum}")

        rng.shuffle(chosen)
        packet = []
        for number, (stratum, record, obj) in enumerate(chosen, start=1):
            key = f"{volume}-{number:02d}"
            pages = list(range(record["page"], record["page_end"] + 1))
            keys[key] = {
                "object": obj["id"],
                "entry": record["id"],
                "source_sha256": record["sha256"],
                "stratum": stratum,
                "candidates": dict(index.get(obj["id"], {})),
            }
            packet.append(
                {
                    "case": key,
                    "volume": volume,
                    "pdf_pages": pages,
                    "object": obj["id"],
                    "entry": record["id"],
                    "object_span": obj["span"],
                    "print_passage": obj["text"],
                    "entry_context": record["text"][:400] if obj["span"][0] > 0 else "",
                }
            )
        packets[volume] = packet
    return {"seed": SEED, "cases": keys, "frame_sizes": frames}, packets


def draw(pilot: Path = PILOT) -> None:
    import pypdfium2 as pdfium

    key, packets = _records()
    key["input_sha256"] = {
        path.relative_to(PROJECT_ROOT).as_posix(): _hash(path)
        for path in [
            CLAIMS,
            KLAWITER,
            *(RECORDS / f"entries-{v}.jsonl" for v in VOLUMES),
        ]
    }
    key["wiki_publication_sha256"] = {
        p.name: _hash(p) for p in sorted(PUBLICATIONS.glob("*.json"))
    }
    if not key["wiki_publication_sha256"]:
        raise ValueError("The Wiki publication layer is required")
    key["pdf_sha256"] = {}
    for volume in VOLUMES:
        spec = SECTIONS["volumes"][volume]
        path = PRINT_DIR / spec["file"]
        digest = _hash(path)
        if not digest.startswith(spec["sha256"]):
            raise ValueError(f"Unexpected PDF fingerprint: {volume}")
        key["pdf_sha256"][volume] = digest

    pilot.mkdir(parents=True, exist_ok=True)
    _dump(pilot / "key.json", key)
    for volume, packet in packets.items():
        _dump(pilot / f"blind-{volume}.json", packet)
        out = pilot / "pages" / volume
        out.mkdir(parents=True, exist_ok=True)
        pages = {p for row in packet for p in row["pdf_pages"]}
        with closing(
            pdfium.PdfDocument(PRINT_DIR / SECTIONS["volumes"][volume]["file"])
        ) as pdf:
            for page in sorted(pages):
                image = out / f"{page:04}.png"
                if not image.exists():
                    with closing(pdf[page - 1]) as sheet:
                        with closing(sheet.render(scale=1.65)) as bitmap:
                            bitmap.to_pil().convert("RGB").save(image)
    print(f"OK {len(key['cases'])} frozen cases in {pilot}")


if __name__ == "__main__":
    draw()
