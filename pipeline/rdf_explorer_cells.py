"""Build the unit index and detail shards for the holdings map of the local explorer."""

import json
from collections import defaultdict

import curation_case_529 as case
from rdf_explorer_evidence import FIELD_KEYS

KINDS = ["edition-page", "work-hub", "author-page", "other", "undetermined"]
VOLUMES = ["I", "A1", "A2"]
SHARD = 250
# Field codes shared by both sources; the interface names them.
EMPTY, RULE_GAP, RULE, LLM, OTHER, NO_FIELD = range(6)
PRINT_FIELDS = {"Jahr": "year", "Verlag": "publisher", "Ort": "place"}


def _spans(node, key=""):
    """Yield (start, end, field) for every located value below a wiki node."""
    if isinstance(node, dict):
        start, end = node.get("textStart"), node.get("textEnd")
        if isinstance(start, int) and isinstance(end, int) and "value" in node:
            yield start, end, key
        for name, child in node.items():
            yield from _spans(child, name if isinstance(child, list | dict) else key)
    elif isinstance(node, list):
        for child in node:
            yield from _spans(child, key)


def _print_spans(node):
    """Yield (start, end) for every located value below a print node."""
    if isinstance(node, dict):
        span = node.get("span")
        if isinstance(span, list) and len(span) == 2 and "value" in node:
            yield span[0], span[1]
        for child in node.values():
            yield from _print_spans(child)
    elif isinstance(node, list):
        for child in node:
            yield from _print_spans(child)


def _unread(length, spans):
    """Percentage of the text that no located value covers, or -1 without text."""
    if not length:
        return -1
    covered = bytearray(length)
    for start, end, _ in spans:
        for index in range(max(0, start), min(length, end)):
            covered[index] = 1
    return round(100 * (length - sum(covered)) / length)


def _dedupe(spans, length):
    seen = set()
    result = []
    for start, end, field in sorted(spans):
        if (start, end) in seen or not 0 <= start < end <= length:
            continue
        seen.add((start, end))
        result.append([start, end, field])
    return result


def _write_shards(folder, name, items):
    for offset in range(0, len(items), SHARD):
        (folder / f"{name}-{offset // SHARD}.json").write_text(
            json.dumps(items[offset : offset + SHARD], ensure_ascii=False),
            encoding="utf8",
        )


def build_cells(model, concordance, projection, output):
    """Write cells.json and the detail shards; return the index for checks."""
    one, many = set(), set()
    proposals = defaultdict(list)
    targets = {}
    for group in concordance["groups"]:
        targets[group["id"]] = group["targets"]
        pages = {claim["page"] for claim in group["claims"]}
        if group["targets"] == 1:
            one.update(pages)
        elif group["targets"] > 1:
            many.update(pages)
        for claim in group["claims"]:
            proposals[claim["page"]].append(
                dict(
                    print=group["id"],
                    target=claim["target"],
                    rule=claim["rule"],
                    fields=claim["fields"],
                )
            )

    wiki = dict(
        id=[],
        kind=[],
        title=[],
        year=[],
        type=[],
        reach=[],
        unread=[],
        fields={f: [] for f in FIELD_KEYS},
    )
    wiki_detail = []
    pages = sorted(model["pages"], key=lambda p: (KINDS.index(p["kind"]), p["id"]))
    for page in pages:
        row = projection[page["id"]]
        text = row.get("fullBibliographicEntry", "")
        layer_path = case.ROOT / f"docs/data/publications/{page['id']}.json"
        layer = (
            json.loads(layer_path.read_bytes())["publications"]
            if layer_path.exists()
            else []
        )
        spans = _dedupe(
            [*_spans(row.get("fieldEvidence", {})), *_spans(layer)], len(text)
        )
        wiki["id"].append(page["id"])
        wiki["kind"].append(KINDS.index(page["kind"]))
        wiki["title"].append(page["title"])
        year = row.get("year")
        wiki["year"].append(year if isinstance(year, int) else None)
        wiki["type"].append(row.get("entryType") or "")
        wiki["reach"].append((page["id"] in one) + 2 * (page["id"] in many))
        wiki["unread"].append(_unread(len(text), spans))
        for field, key in FIELD_KEYS.items():
            if field in page["values"]:
                method = page["profiles"][field]["method"]
                code = {"regex": RULE, "llm": LLM}.get(method, OTHER)
            else:
                gap = row.get("_provenance", {}).get(key)
                code = RULE_GAP if gap == "rule-gap" else EMPTY
            wiki["fields"][field].append(code)
        wiki_detail.append(
            dict(
                id=page["id"],
                text=text,
                spans=spans,
                publications=[
                    dict(
                        id=pub["id"],
                        year=pub.get("year"),
                        label=pub.get("editionStatement") or pub.get("publisher") or "",
                        start=pub["sourceSlice"].get("textStart"),
                        end=pub["sourceSlice"].get("textEnd"),
                    )
                    for pub in layer
                ],
                proposals=proposals.get(page["id"], []),
            )
        )

    printed = dict(
        id=[],
        volume=[],
        part=[],
        address=[],
        title=[],
        year=[],
        type=[],
        targets=[],
        unread=[],
        fields={f: [] for f in FIELD_KEYS},
    )
    print_detail = []
    claims = {group["id"]: group["claims"] for group in concordance["groups"]}
    for volume in VOLUMES:
        path = case.PRINT / f"records/entries-{volume}.jsonl"
        with path.open(encoding="utf8") as stream:
            for line in stream:
                record = json.loads(line)
                for obj in record.get("objects", []):
                    start, end = obj["span"]
                    spans = _dedupe(
                        [
                            (s - start, e - start, field)
                            for field, value in obj.items()
                            if field not in ("types", "inherited")
                            for s, e in _print_spans(value)
                            if (s, e) != (start, end)
                        ],
                        end - start,
                    )
                    imprint = (obj.get("imprints") or [{}])[0]
                    year = imprint.get("year", {}).get("value")
                    printed["id"].append(obj["id"])
                    printed["volume"].append(VOLUMES.index(volume))
                    printed["part"].append(obj["part"])
                    printed["address"].append(obj.get("address", ""))
                    printed["title"].append(obj.get("title", {}).get("value", ""))
                    printed["year"].append(year if isinstance(year, int) else None)
                    types = obj.get("types") or [{}]
                    printed["type"].append(types[0].get("value", ""))
                    printed["targets"].append(targets[obj["id"]])
                    printed["unread"].append(_unread(end - start, spans))
                    for field in FIELD_KEYS:
                        if field in PRINT_FIELDS:
                            value = imprint.get(PRINT_FIELDS[field])
                        elif field == "Seitenzahl":
                            value = obj.get("extent")
                        else:
                            printed["fields"][field].append(NO_FIELD)
                            continue
                        if not value:
                            code = EMPTY
                        else:
                            by = value.get("by") if isinstance(value, dict) else None
                            code = LLM if by == "llm" else RULE
                        printed["fields"][field].append(code)
                    print_detail.append(
                        dict(
                            id=obj["id"],
                            pdfPage=record["page"],
                            text=record["text"][start:end],
                            spans=spans,
                            proposals=[
                                dict(
                                    print=obj["id"],
                                    target=claim["target"],
                                    page=claim["page"],
                                    rule=claim["rule"],
                                    fields=claim["fields"],
                                )
                                for claim in claims[obj["id"]]
                            ],
                        )
                    )

    # Every unit stands exactly once, and the map partitions the same
    # populations the aggregate charts count.
    if len(set(wiki["id"])) != len(model["pages"]):
        raise ValueError("Wiki units do not match the explorer pages")
    if sorted(printed["id"]) != sorted(targets):
        raise ValueError("Print units do not match the concordance inventory")

    index = dict(
        kinds=KINDS,
        volumes=VOLUMES,
        fields=list(FIELD_KEYS),
        shard=SHARD,
        wiki=wiki,
        print=printed,
    )
    (output / "cells.json").write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    detail = output / "detail"
    detail.mkdir()
    _write_shards(detail, "wiki", wiki_detail)
    _write_shards(detail, "print", print_detail)
    return index
