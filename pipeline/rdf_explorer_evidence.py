"""Read field evidence and concordance rows for the local research explorer."""

import hashlib
import json
from collections import defaultdict

import curation_case_529 as case
from rdflib import Literal

FIELD_KEYS = {
    "Jahr": "year",
    "Sprache": "languageCode",
    "Verlag": "publisher",
    "Übersetzer": "translator",
    "Ort": "location",
    "Seitenzahl": "pageCount",
}


def field_profiles(page, flat, row, fields):
    profiles = {}
    source_id = flat.value(page, case.LEGACY.sourceTextId, any=False)
    same_record = source_id is not None and str(source_id) == str(
        row.get("sourceTextId")
    )
    text = row.get("fullBibliographicEntry", "")
    for field, predicate in fields.items():
        key = FIELD_KEYS[field]
        labels = []
        for term in sorted(flat.objects(page, predicate)):
            name = (
                term
                if isinstance(term, Literal)
                else flat.value(term, case.SCHEMA.name)
            )
            labels.append(str(name if name is not None else term))
        method = row.get("_provenance", {}).get(key, "unknown")
        value = row.get(key)
        same = (
            same_record
            and len(labels) == 1
            and value is not None
            and labels[0] == str(value)
        )
        if row and labels and not same:
            method = "unmatched"
        source = "none"
        excerpt = ""
        locator = ""
        for item in row.get("fieldEvidence", {}).get(key, []):
            if not same or str(item.get("value")) != labels[0]:
                continue
            start, end = item.get("textStart"), item.get("textEnd")
            if (
                isinstance(start, int)
                and isinstance(end, int)
                and 0 <= start < end <= len(text)
            ):
                source = "passage"
                excerpt = text[max(0, start - 45) : min(len(text), end + 45)]
                locator = f"{start}–{end}"
                break
            source = item.get("gap") or "none"
            if source == "category-markup":
                excerpt = " / ".join(row.get("categories", []))
                if "rawStart" in item and "rawEnd" in item:
                    locator = f"{item['rawStart']}–{item['rawEnd']} (Markup)"
        profiles[field] = dict(
            labels=labels,
            method=method,
            source=source,
            excerpt=excerpt,
            locator=locator,
        )
    return profiles


def merge_inventory():
    rows = defaultdict(list)
    titles = {}
    for file in sorted((case.PRINT / "jsonld").rglob("*.jsonld")):
        for node in json.loads(file.read_bytes())["@graph"]:
            types = node.get("type", [])
            if "kp:PrintObject" in ([types] if isinstance(types, str) else types):
                rows[node["id"]]
                title = node.get("title", {})
                titles[node["id"]] = (
                    title.get("value", "") if isinstance(title, dict) else ""
                )
    if not rows:
        raise ValueError("Missing print object inventory")
    digest = hashlib.sha256()
    with (case.PRINT / "claims/concordance.jsonl").open("rb") as stream:
        for line in stream:
            digest.update(line)
            claim = json.loads(line)
            if claim["predicate"] != "samePublicationAs":
                continue
            subject = claim["subject"]
            if subject not in rows:
                raise ValueError(f"Missing print object: {subject}")
            evidence = claim["evidence"]
            rows[subject].append(
                dict(
                    id=claim["id"],
                    target=claim["object"],
                    page=evidence.get("wiki_page"),
                    line=evidence.get("wiki_line", ""),
                    titleLine=evidence.get("wiki_title_line", ""),
                    fields=evidence.get("second_field", []),
                    tokens=evidence.get("second_field_values", []),
                    rule=claim["producer"].get("rule", ""),
                    status=claim["state"],
                )
            )
    return {
        "hash": digest.hexdigest(),
        "groups": [
            {
                "id": key,
                "title": titles[key],
                "targets": len({r["target"] for r in values}),
                "claims": values,
            }
            for key, values in sorted(rows.items())
        ],
    }
