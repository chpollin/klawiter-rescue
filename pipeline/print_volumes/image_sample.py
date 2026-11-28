"""Freeze a print-boundary image sample and render the local evidence.

Run with uv run --locked --group print python pipeline/print_volumes/image_sample.py.
This script uses the known PDF inventory and never reads parser outputs.
"""

import hashlib
import json
import random
from contextlib import closing
from pathlib import Path

from _common import DERIVED_DIR, PRINT_DIR, SECTIONS, VOLUMES
from _heldout import BENCH, held_out_pages

PILOT = DERIVED_DIR / "bench" / "image-pilot"
SEED = 20261128
RENDER_SCALE = 1.8
HARD_PARTS = {
    "I": {"A", "E", "G", "K", "M"},
    "A1": {"H", "K", "M", "N"},
    "A2": {"A", "B", "D", "F", "G", "H", "K", "P"},
}


def _sample(volume: str, pages: int, rng: random.Random) -> list[dict]:
    excluded = held_out_pages().get(volume, frozenset())
    parts = SECTIONS["volumes"][volume]["parts"]
    body = {
        page: part
        for part, kind, first, last, *_ in parts
        if kind == "body"
        for page in range(first, last + 1)
        if page not in excluded
    }
    changes = {p for _, _, first, last, *_ in parts for p in (first, last)}
    pools = (
        ("section edge", set(body) & changes, 3),
        (
            "complex body",
            {p for p, part in body.items() if part in HARD_PARTS[volume]},
            7,
        ),
        (
            "other body",
            {p for p, part in body.items() if part not in HARD_PARTS[volume]},
            8,
        ),
        ("apparatus", set(range(1, pages + 1)) - set(body) - excluded, 2),
    )
    selected: set[int] = set()
    rows: list[dict] = []
    for stratum, pool, count in pools:
        draw = rng.sample(sorted(pool - selected), count)
        selected.update(draw)
        for index, page in enumerate(draw):
            calibration = index == 0
            rows.append(
                {
                    "volume": volume,
                    "page": page,
                    "phase": "calibration" if calibration else "evaluation",
                    "stratum": stratum,
                    "section": body.get(page, "apparatus"),
                }
            )
    return sorted(rows, key=lambda row: row["page"])


def render(pilot: Path = PILOT) -> None:
    import pypdfium2 as pdfium

    for benchmark in (BENCH / "sample.json", BENCH / "v2" / "sample.json"):
        if not benchmark.is_file():
            raise FileNotFoundError(
                f"Existing benchmark manifest required: {benchmark}"
            )
    rng = random.Random(SEED)
    rows: list[dict] = []
    sources: dict[str, dict] = {}
    for volume in VOLUMES:
        spec = SECTIONS["volumes"][volume]
        path = PRINT_DIR / spec["file"]
        with path.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        if not digest.startswith(spec["sha256"]):
            raise ValueError(f"Unexpected PDF fingerprint for {volume}: {digest}")
        with closing(pdfium.PdfDocument(path)) as pdf:
            sources[volume] = {"sha256": digest, "pages": len(pdf)}
            rows.extend(_sample(volume, len(pdf), rng))

    manifest = {"seed": SEED, "sources": sources, "targets": rows}
    pilot.mkdir(parents=True, exist_ok=True)
    target = pilot / "manifest.json"
    if target.exists() and json.loads(target.read_text(encoding="utf-8")) != manifest:
        raise ValueError(f"Frozen manifest differs: {target}")
    if not target.exists():
        target.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for volume in VOLUMES:
        spec = SECTIONS["volumes"][volume]
        out = pilot / "pages" / volume
        out.mkdir(parents=True, exist_ok=True)
        with closing(pdfium.PdfDocument(PRINT_DIR / spec["file"])) as pdf:
            # Context pages are retained even when they are not scoring targets.
            pages = {
                neighbor
                for row in rows
                if row["volume"] == volume
                for neighbor in range(row["page"] - 1, row["page"] + 2)
                if 1 <= neighbor <= len(pdf)
            }
            for page in sorted(pages):
                image = out / f"{page:04}.png"
                if not image.exists():
                    with closing(pdf[page - 1]) as sheet:
                        sheet.render(scale=RENDER_SCALE).to_pil().convert("RGB").save(
                            image
                        )
    print(f"OK {len(rows)} targets frozen in {target}")


if __name__ == "__main__":
    render()
