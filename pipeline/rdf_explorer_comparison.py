"""Build the local RDF Explorer's joint book-field and date counts.

Use the same source populations and field readings as the statistical analysis.
Only aggregate counts leave this module. The explorer serves them from the
ignored print tree alongside its other local projections.
"""

import json
import sys
from collections.abc import Iterable
from pathlib import Path

FIELDS = ("Jahr", "Ort", "Verlag", "Umfang")
VOLUMES = {"I": "Hauptband", "A1": "Addendum I", "A2": "Addendum II"}


def _cube(
    source_id: str,
    label: str,
    unit: str,
    observations: Iterable[tuple[object, ...]],
    periods: tuple[str, ...],
) -> dict:
    # The print analysis scripts use sibling imports in their own entry points.
    from explore_statistics import _mask, _period

    counts = [[0] * (1 << len(FIELDS)) for _ in periods]
    total = 0
    for values in observations:
        counts[periods.index(_period(values[0]))][int(_mask(*values), 2)] += 1
        total += 1
    return {
        "id": source_id,
        "label": label,
        "unit": unit,
        "total": total,
        "counts": counts,
    }


def _wiki_books(rows: Iterable[dict], book_fields: tuple[str, ...]) -> Iterable[tuple]:
    seen = set()
    for row in rows:
        if (
            row.get("pageNamespace") != 0
            or row.get("wikiPageKind") != "edition-page"
            or "schema:Book" not in row["@type"]
        ):
            continue
        ident = row["sourcePageId"]
        if ident in seen:
            raise ValueError(f"Duplicate Wiki book page: {ident}")
        seen.add(ident)
        yield tuple(row.get(field) for field in book_fields)


def _print_books(path: Path, volume: str) -> Iterable[tuple]:
    from _fields import summary

    records = set()
    objects = set()
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            ident = record["id"]
            if ident in records or record["volume"] != volume:
                raise ValueError(f"Unexpected print record in {path.name}: {ident}")
            records.add(ident)
            for obj in record["objects"]:
                if not any(t["value"] == "book_edition" for t in obj.get("types", ())):
                    continue
                ident = obj["id"]
                if ident in objects:
                    raise ValueError(
                        f"Duplicate print book object in {path.name}: {ident}"
                    )
                objects.add(ident)
                fields = summary(obj)
                yield (
                    fields["year"],
                    fields["place"],
                    fields["publisher"],
                    obj.get("extent"),
                )


def comparison_data(projection_raw: bytes, print_root: Path) -> dict:
    """Count field masks by publication period in each source population."""
    print_scripts = str(Path(__file__).with_name("print_volumes"))
    sys.path.insert(0, print_scripts)
    try:
        from explore_statistics import BOOK_FIELDS, PERIODS

        wiki_rows = json.loads(projection_raw)["entries"]
        sources = [
            _cube(
                "wiki",
                "Wiki",
                "Wiki-Buchseiten",
                _wiki_books(wiki_rows, BOOK_FIELDS),
                PERIODS,
            )
        ]
        for volume, label in VOLUMES.items():
            path = print_root / "records" / f"entries-{volume}.jsonl"
            sources.append(
                _cube(
                    volume,
                    label,
                    "Druck-Buchausgaben",
                    _print_books(path, volume),
                    PERIODS,
                )
            )
    finally:
        sys.path.remove(print_scripts)

    return {
        "fields": list(FIELDS),
        "periods": [period.replace("-", "–") for period in PERIODS],
        "sources": sources,
    }
