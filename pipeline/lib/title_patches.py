"""Validate released edition title additions for the script pipeline.

Stage 05 replays only the dedicated release directory against fresh publication
layers. Use validate_title_patches on a local export before release. The hash
binds the raw wiki slice, while offsets address its displayed text.
"""

import json
import re
from datetime import datetime
from pathlib import Path

from export_tei import load_edition_ids

from lib.config import CORRECTIONS_DIR
from lib.producers import PERSON, producer_class

TITLE_DIR = Path(CORRECTIONS_DIR) / "titles"
_FIELDS = {
    "pageId",
    "publicationId",
    "teiId",
    "field",
    "action",
    "oldValue",
    "newValue",
    "sourceSha256",
    "source",
    "edited_by",
    "edited_at",
}


def _unique_keys(items: list[tuple[str, object]]) -> dict:
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate JSON key")
    return obj


def _read(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
    if (
        not isinstance(data, dict)
        or set(data) != {"titlePatchVersion", "patches"}
        or type(data["titlePatchVersion"]) is not int
        or data["titlePatchVersion"] != 1
        or not isinstance(data["patches"], list)
        or not data["patches"]
    ):
        raise ValueError("Expected titlePatchVersion 1 and non-empty patches")
    return data["patches"]


def _bind(
    patch: dict, texts: dict, layers: dict, edition_ids: dict
) -> tuple[dict, dict]:
    if not isinstance(patch, dict) or set(patch) != _FIELDS:
        raise ValueError("Unexpected or missing title patch fields")
    page, key = patch["pageId"], patch["publicationId"]
    if (
        type(page) is not int
        or page <= 0
        or not isinstance(key, str)
        or not key.startswith(f"klawiter:publication/{page}-")
        or key not in edition_ids
        or edition_ids[key] != patch["teiId"]
    ):
        raise ValueError(f"Unknown or inconsistent title target {page}/{key}")
    if (
        patch["field"] != "title"
        or patch["action"] != "add"
        or patch["oldValue"] is not None
        or patch["source"] != "human"
        or not isinstance(patch["edited_by"], str)
        or producer_class(patch["edited_by"]) != PERSON
    ):
        raise ValueError(f"{key} requires a human title addition")
    stamp = patch["edited_at"]
    if not isinstance(stamp, str) or not re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|\+00:00)", stamp
    ):
        raise ValueError(f"{key} requires a UTC timestamp")
    datetime.fromisoformat(stamp)

    layer = layers.get(page, {})
    matches = [p for p in layer.get("publications", []) if p["id"] == key]
    if len(matches) != 1 or layer.get("sourcePageId", page) != page:
        raise ValueError(f"{key} is missing or ambiguous on page {page}")
    pub = matches[0]
    if (
        pub.get("title") is not None
        or "title" in pub["provenance"]
        or "title" in pub["valueSpans"]
    ):
        raise ValueError(f"{key} already has a title or title evidence")
    cut = pub.get("sourceSlice") or {}
    text = texts.get(page)
    start, end = cut.get("textStart"), cut.get("textEnd")
    digest = patch["sourceSha256"]
    if (
        not isinstance(digest, str)
        or not re.fullmatch("[0-9a-f]{64}", digest)
        or digest != cut.get("sha256")
        or not isinstance(text, str)
        or type(start) is not int
        or type(end) is not int
        or not 0 <= start < end <= len(text)
    ):
        raise ValueError(f"{key} has a missing or stale source slice")
    title = patch["newValue"]
    if not isinstance(title, str) or not title or title != title.strip():
        raise ValueError(
            f"{key} requires a non-empty title without surrounding whitespace"
        )
    pos = text.find(title, start, end)
    if pos < 0 or text.find(title, pos + 1, end) >= 0:
        raise ValueError(f"{key} requires a unique exact title within its slice")
    return pub, {"value": title, "textStart": pos, "textEnd": pos + len(title)}


def _prepare(
    paths: list[Path],
    records: list[dict],
    layers: dict[int, dict],
    edition_ids: dict[str, str],
) -> list[tuple[dict, dict]]:
    texts = {r["sourcePageId"]: r.get("fullBibliographicEntry") for r in records}
    changes = []
    seen = set()
    for path in paths:
        try:
            for patch in _read(path):
                pub, span = _bind(patch, texts, layers, edition_ids)
                if pub["id"] in seen:
                    raise ValueError(f"Duplicate title decision for {pub['id']}")
                seen.add(pub["id"])
                changes.append((pub, span))
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
    return changes


def validate_title_patches(
    path: Path,
    records: list[dict],
    layers: dict[int, dict],
    edition_ids: dict[str, str],
) -> int:
    """Check a candidate export against the delivered pages without changing them."""
    return len(_prepare([path], records, layers, edition_ids))


def apply_title_patches(
    records: list[dict], layers: dict[int, dict], directory: Path = TITLE_DIR
) -> int:
    """Check the entire release before applying any addition to a fresh layer."""
    paths = sorted(directory.glob("*.json"))
    if not paths:
        return 0
    changes = _prepare(paths, records, layers, load_edition_ids())
    for pub, span in changes:
        pub["title"] = span["value"]
        pub["provenance"]["title"] = "editor"
        pub["valueSpans"]["title"] = [span]
    return len(changes)
