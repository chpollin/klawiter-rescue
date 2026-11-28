"""Compare independent image annotations with printed entry boundaries.

Run uv run --locked --group print --group analysis python
pipeline/print_volumes/image_compare.py. The frozen image sample, annotations
and existing p01/p03 outputs must exist first. Reports stay in the ignored
print directory. The same script scores calibration or evaluation separately.
"""

import argparse
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from _common import DERIVED_DIR, VOLUMES, load_lines
from image_sample import PILOT, RENDER_SCALE

READERS = ("terra", "sol")
COMPARISONS = (("terra", "pipeline"), ("sol", "pipeline"), ("terra", "sol"))


def load_json(path: Path) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def _annotation_files(pilot: Path, reader: str, phase: str) -> list[Path]:
    shards = sorted(pilot.glob(f"{reader}-{phase}-*.json"))
    return shards or [pilot / f"{reader}-{phase}.json"]


def _read_annotations(
    pilot: Path, reader: str, phase: str, targets: dict[tuple[str, int], dict]
) -> dict[tuple[str, int], dict]:
    inputs = _annotation_files(pilot, reader, phase)
    pages = {}
    for file in inputs:
        rows = load_json(file)
        if not isinstance(rows, list):
            raise ValueError(f"Expected an array in {file}")
        for row in rows:
            key = row["volume"], row["page"]
            if key in pages or key not in targets:
                raise ValueError(f"Duplicate or unexpected annotation {key} in {file}")
            starts = row["starts"]
            continuation = row["continuation"]
            if not isinstance(starts, list) or (
                continuation is not None and type(continuation) is not bool
            ):
                raise ValueError(f"Bad page annotation {key} in {file}")
            for mark in starts:
                if (
                    type(mark["y"]) not in (int, float)
                    or not 0 <= mark["y"] <= 1000
                    or not isinstance(mark["prefix"], str)
                    or not mark["prefix"].strip()
                    or type(mark["uncertain"]) is not bool
                    or (mark["uncertain"] and not mark.get("reason"))
                ):
                    raise ValueError(f"Bad boundary annotation {key} in {file}")
            pages[key] = row
    missing = targets.keys() - pages.keys()
    if missing:
        raise ValueError(f"Missing {reader} annotations: {sorted(missing)}")
    return pages


def _pipeline(
    pilot: Path, targets: dict[tuple[str, int], dict]
) -> dict[tuple[str, int], dict]:
    from PIL import Image

    pages = {key: {"starts": [], "continuation": False} for key in targets}
    for volume in VOLUMES:
        heights = {}
        for key in targets:
            if key[0] == volume:
                with Image.open(pilot / "pages" / volume / f"{key[1]:04}.png") as img:
                    heights[key[1]] = img.height / RENDER_SCALE
        lines = {
            (line["page"], line["line"]): line
            for line in load_lines(volume)
            if line["page"] in heights
        }
        path = DERIVED_DIR / "records" / f"entries-{volume}.jsonl"
        with path.open(encoding="utf-8") as source:
            for raw in source:
                record = json.loads(raw)
                if record["kind"] != "entry":
                    continue
                start = record["page"]
                for page in range(start + 1, record["page_end"] + 1):
                    if (volume, page) in pages:
                        pages[volume, page]["continuation"] = True
                if start not in heights:
                    continue
                line = lines[start, record["line"]]
                center = (line["top"] + line["bottom"]) / 2
                pages[volume, start]["starts"].append(
                    {
                        "id": record["id"],
                        "y": round(center * 1000 / heights[start], 2),
                        "prefix": " ".join(line["text"].split()[:6]),
                        "uncertain": False,
                    }
                )
    return pages


def _words(text: str) -> list[str]:
    folded = unicodedata.normalize("NFKD", text.casefold())
    return re.findall(
        r"[^\W_]+", "".join(c for c in folded if not unicodedata.combining(c))
    )


def _without_address(words: list[str]) -> list[str]:
    if len(words) >= 4 and re.fullmatch(r"[a-r](?:a[12])?", words[0]):
        if re.fullmatch(r"\d+[a-z]?", words[1]):
            return words[2:]
    if len(words) >= 3 and re.fullmatch(r"\d{1,4}[a-z]?", words[0]):
        return words[1:]
    return words


def _compatible(left: dict, right: dict) -> tuple[bool, bool]:
    first = _words(left["prefix"])
    second = _words(right["prefix"])
    if not first or not second:
        return False, False
    distance = abs(left["y"] - right["y"])
    if distance > 35:
        return False, False
    exact = approximate = False
    for a, b in ((first, second), (_without_address(first), _without_address(second))):
        near = min(len(a), len(b), 4)
        p = " ".join(a[:near])
        q = " ".join(b[:near])
        exact |= near >= 2 and p == q
        similarity = SequenceMatcher(None, p, q, autojunk=False).ratio()
        approximate |= distance <= 15 and near >= 2 and similarity >= 0.78
    return exact, approximate


def _mutual_unique(edges: set[tuple[int, int]], matched: list[tuple[int, int]]) -> None:
    used_left = {i for i, _ in matched}
    used_right = {j for _, j in matched}
    pending = {(i, j) for i, j in edges if i not in used_left and j not in used_right}
    left: dict[int, list[int]] = defaultdict(list)
    right: dict[int, list[int]] = defaultdict(list)
    for i, j in sorted(pending):
        left[i].append(j)
        right[j].append(i)
    matched.extend(
        (i, js[0]) for i, js in left.items() if len(js) == len(right[js[0]]) == 1
    )


def compare(left: list[dict], right: list[dict]) -> dict:
    exact, approximate = set(), set()
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            same, close = _compatible(a, b)
            if same:
                exact.add((i, j))
            if close:
                approximate.add((i, j))
    matched: list[tuple[int, int]] = []
    _mutual_unique(exact, matched)
    _mutual_unique(exact | approximate, matched)
    used_left = {i for i, _ in matched}
    used_right = {j for _, j in matched}
    ambiguous = {
        (i, j)
        for i, j in exact | approximate
        if i not in used_left and j not in used_right
    }
    return {
        "matches": [[left[i], right[j]] for i, j in sorted(matched)],
        "left_only": [mark for i, mark in enumerate(left) if i not in used_left],
        "right_only": [mark for j, mark in enumerate(right) if j not in used_right],
        "ambiguous_pairs": [[left[i], right[j]] for i, j in sorted(ambiguous)],
    }


def _report(
    pilot: Path, phase: str, pages: list[dict], discrepancies: list[dict]
) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    frame = pd.DataFrame(pages)
    output = pilot / phase
    output.mkdir(exist_ok=True)
    frame.to_csv(output / "page-counts.csv", index=False)
    (output / "discrepancies.json").write_text(
        json.dumps(discrepancies, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    metrics = []
    for dimension in ("all", "volume", "section", "stratum"):
        grouped = frame.assign(
            all="all", section=frame.volume + "/" + frame.section
        ).groupby([dimension, "left", "right", "rule"], sort=True)
        for (group, left, right, rule), rows in grouped:
            for metric, n, d in (
                ("left_starts_matched", "matched", "left_starts"),
                ("right_starts_matched", "matched", "right_starts"),
                ("continuation_agreement", "continuation_same", "continuation_known"),
                (
                    "left_continuations_matched",
                    "continuation_both_true",
                    "continuation_left_true",
                ),
                (
                    "right_continuations_matched",
                    "continuation_both_true",
                    "continuation_right_true",
                ),
            ):
                numerator = int(rows[n].sum())
                denominator = int(rows[d].sum())
                metrics.append(
                    {
                        "group_by": dimension,
                        "group": group,
                        "left": left,
                        "right": right,
                        "rule": rule,
                        "pages": len(rows),
                        "metric": metric,
                        "numerator": numerator,
                        "denominator": denominator,
                        "value": numerator / denominator if denominator else None,
                    }
                )
    stats = pd.DataFrame(metrics)
    stats.to_csv(output / "metrics.csv", index=False)

    plot = stats[
        (stats.group_by == "volume")
        & (stats.rule == "clear")
        & stats.metric.isin(["left_starts_matched", "right_starts_matched"])
    ]
    figure, axes = plt.subplots(
        1, 3, figsize=(9.5, 3), sharex=True, layout="constrained"
    )
    for axis, volume in zip(axes, VOLUMES, strict=True):
        rows = plot[plot.group == volume].reset_index(drop=True)
        labels = [
            f"{row.left} → {row.right}"
            if row.metric == "left_starts_matched"
            else f"{row.right} → {row.left}"
            for row in rows.itertuples()
        ]
        axis.barh(labels, rows.value, color=["#346875", "#84a8ab"] * 3)
        for y, row in enumerate(rows.itertuples()):
            if row.denominator:
                axis.text(
                    max(0.02, row.value - 0.02),
                    y,
                    f"{row.numerator}/{row.denominator}",
                    ha="right" if row.value > 0.19 else "left",
                    va="center",
                    fontsize=8,
                    color="white" if row.value > 0.19 else "black",
                )
        axis.invert_yaxis()
        axis.set_xlim(0, 1)
        axis.xaxis.set_major_formatter(lambda value, pos: f"{value:.0%}")
        axis.set_title(volume)
        axis.spines[["top", "right"]].set_visible(False)
    figure.suptitle("Übereinstimmende Eintragsanfänge")
    pdf_metadata = {"CreationDate": None}
    figure.savefig(output / "boundary-comparison.png", dpi=180)
    figure.savefig(output / "boundary-comparison.pdf", metadata=pdf_metadata)
    plt.close(figure)

    clear = frame[(frame.rule == "clear") & (frame.right == "pipeline")].copy()
    clear["only_image"] = clear.left_starts - clear.matched
    clear["only_pipeline"] = clear.right_starts - clear.matched
    totals = clear.groupby(["volume", "left"], sort=False)[
        ["only_image", "only_pipeline"]
    ].sum()
    totals.index = [f"{volume} / {reader}" for volume, reader in totals.index]
    totals.columns = ["Nur Bildlesung", "Nur Pipeline"]
    axis = totals.plot.barh(figsize=(6.2, 3.1), color=["#477c89", "#ad613d"])
    axis.invert_yaxis()
    axis.set_xlabel("Eintragsanfänge ohne Zuordnung")
    axis.set_ylabel("")
    axis.spines[["top", "right"]].set_visible(False)
    axis.figure.tight_layout()
    axis.figure.savefig(output / "unmatched-boundaries.png", dpi=180)
    axis.figure.savefig(output / "unmatched-boundaries.pdf", metadata=pdf_metadata)
    plt.close(axis.figure)

    paths = [pilot / "manifest.json"]
    paths.extend(
        file for reader in READERS for file in _annotation_files(pilot, reader, phase)
    )
    for volume in VOLUMES:
        paths.append(DERIVED_DIR / f"lines-{volume}.jsonl")
        paths.append(DERIVED_DIR / "records" / f"entries-{volume}.jsonl")
    provenance = {}
    for path in paths:
        with path.open("rb") as handle:
            provenance[path.name] = hashlib.file_digest(handle, "sha256").hexdigest()
    (output / "input-sha256.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
    )
    print(f"OK {len(frame) // (2 * len(COMPARISONS))} scored pages: {output}")


def score(pilot: Path, phase: str) -> None:
    manifest = load_json(pilot / "manifest.json")
    targets = {
        (row["volume"], row["page"]): row
        for row in manifest["targets"]
        if row["phase"] == phase
    }
    if not targets:
        raise ValueError(f"No targets for {phase}")
    annotations = {
        reader: _read_annotations(pilot, reader, phase, targets) for reader in READERS
    }
    annotations["pipeline"] = _pipeline(pilot, targets)
    counts, discrepancies = [], []
    for key, target in targets.items():
        for left, right in COMPARISONS:
            a, b = annotations[left][key], annotations[right][key]
            for rule in ("clear", "include_uncertain"):
                first = [
                    m for m in a["starts"] if rule != "clear" or not m["uncertain"]
                ]
                second = [
                    m for m in b["starts"] if rule != "clear" or not m["uncertain"]
                ]
                comparison = compare(first, second)
                known = a["continuation"] is not None and b["continuation"] is not None
                same = known and a["continuation"] == b["continuation"]
                meta = {**target, "left": left, "right": right, "rule": rule}
                counts.append(
                    {
                        **meta,
                        "left_starts": len(first),
                        "right_starts": len(second),
                        "matched": len(comparison["matches"]),
                        "ambiguous_pairs": len(comparison["ambiguous_pairs"]),
                        "continuation_known": int(known),
                        "continuation_same": int(same),
                        "continuation_both_true": int(
                            known and a["continuation"] and b["continuation"]
                        ),
                        "continuation_left_true": int(known and a["continuation"]),
                        "continuation_right_true": int(known and b["continuation"]),
                    }
                )
                if comparison["left_only"] or comparison["right_only"] or not same:
                    discrepancies.append(
                        {
                            **meta,
                            **comparison,
                            "continuation": [a["continuation"], b["continuation"]],
                        }
                    )
    _report(pilot, phase, counts, discrepancies)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--phase", choices=("evaluation", "calibration"), default="evaluation"
    )
    args = parser.parse_args()
    score(PILOT, args.phase)
