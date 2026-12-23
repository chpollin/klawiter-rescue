"""Audit the script pipeline's registered Wiki publications without editing them.

Run python pipeline/publication_audit.py --out PATH after production. Findings
are prompts for source review, never corrections. Gate 1 validates a different
graph, so its saved results are reported separately and are not rerun here.
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

import export_tei
from lib.config import OUTPUT_EDITIONS_DIR, write_json

_HEADER = re.compile(r"\n[ \t]*\[\d{4}[^\]\n]*\][ \t]*:")
_EXTENT = re.compile(r"\b\d+(?:/\(\d+\))?\s*p\.")
_VOLUME = re.compile(r"^\s*(?:Vol\.|Band)\s+(?:\d+|[IVXLCDM]+)\b", re.I)
_QUOTED_IN = re.compile(r'["”»]\s+in\s+\S', re.I)
_PAGE_NUMBER = re.compile(r"\d+")
_CONTENTS_EXTENT_MARGIN = 30
_MAX_PLAUSIBLE_CONTRIB_PAGE = 3000


def assess(record: dict, pub: dict) -> list[dict[str, str]]:
    """Inspect one layer publication or the record itself for a flat edition."""
    findings = []

    def flag(field: str, issue: str, reason: str) -> None:
        findings.append({"field": field, "issue": issue, "reason": reason})

    source = record.get("fullBibliographicEntry") or ""
    flat = pub.get("@id") is not None
    if flat:
        start, end = 0, len(source)
    else:
        cut = pub["sourceSlice"]
        start, end = cut["textStart"], cut["textEnd"]
        if not 0 <= start < end <= len(source):
            raise ValueError(f"Invalid displayed source range for {pub['id']}")
    passage = source[start:end]
    title = pub.get("title") or ""
    if not title:
        flag("title", "missing-title", "No publication title is recorded.")
        if re.match(r"\s*Volumes\s*:?\s*\n", source[end:], re.I):
            flag(
                "sourceSlice",
                "section-break",
                "The passage ends just before a Volumes heading. Check where the title belongs.",
            )
    if not pub.get("year"):
        if pub.get("yearRaw"):
            flag(
                "year",
                "nonnumeric-year",
                "The source date has no normalized year. Preserve uncertain dates.",
            )
        else:
            flag(
                "year",
                "missing-year",
                "No year is recorded. Check whether the source gives a date.",
            )
    if _HEADER.search(passage.lstrip()):
        flag(
            "sourceSlice",
            "embedded-header",
            "Another line starts with a bracketed date and colon. Check the publication boundary.",
        )

    container = (pub.get("container") or {}).get("title")
    if container and title.casefold() == container.casefold():
        flag(
            "container",
            "same-title",
            "The publication and its container have the same title. Check both readings.",
        )
    if not container and title:
        pos = passage.find(title)
        if pos >= 0 and _QUOTED_IN.match(passage, pos + len(title)):
            flag(
                "container",
                "quoted-container",
                "The quoted title is followed by “in” without a recorded container. Check the host title.",
            )

    places = (
        [pub["location"]]
        if flat and pub.get("location")
        else list(pub.get("places") or [])
    )
    if not flat and (pub.get("container") or {}).get("place"):
        places.append(pub["container"]["place"])
    publisher = pub.get("publisher") or ""
    if not places and not publisher and not pub.get("year") and not pub.get("yearRaw"):
        flag(
            "imprint",
            "empty-imprint",
            "No place, publisher or year is recorded. Check whether the source omits all three.",
        )
    if publisher and any(p.casefold() == publisher.casefold() for p in places):
        flag(
            "publisher",
            "place-equals-publisher",
            "Publisher and place have the same wording. Check the imprint split.",
        )
    translators = (
        [pub["translator"]]
        if flat and pub.get("translator")
        else [
            c["name"]
            for c in pub.get("credits") or []
            if c.get("role") == "translator" and c.get("name")
        ]
    )
    if publisher and any(
        len(tr) > 4 and tr.casefold() in publisher.casefold() for tr in translators
    ):
        flag(
            "publisher",
            "translator-in-publisher",
            "The translator name occurs inside the publisher name. Verify at the source.",
        )

    if not flat:
        spans = pub.get("valueSpans") or {}
        span_fields: dict[tuple[int, int], set[str]] = {}
        for field in (
            "title",
            "publisher",
            "editionStatement",
            "series",
            "note",
        ):
            for entry in spans.get(field) or []:
                if "textStart" in entry and "textEnd" in entry:
                    span_fields.setdefault(
                        (entry["textStart"], entry["textEnd"]), set()
                    ).add(field)
        for fields_on_span in span_fields.values():
            if len(fields_on_span) > 1:
                names = "+".join(sorted(fields_on_span))
                flag(
                    names,
                    "same-passage-fields",
                    f"One source passage feeds multiple fields ({names}). Check both rules.",
                )

    contributions = pub.get("contributions") or []
    for item in contributions:
        ps, pe = item.get("pageStart"), item.get("pageEnd")
        if ps is not None and pe is not None and ps > pe:
            flag(
                "contributions",
                "reversed-page-range",
                f"Contribution page range {item.get('pages')} has start > end. Check the source.",
            )
            break

    if pub.get("extent") or (flat and pub.get("pageCount")):
        numbered = (
            pub.get("pageCount") if flat else (pub.get("extent") or {}).get("numbered")
        )
        unnumbered = 0 if flat else ((pub.get("extent") or {}).get("unnumbered") or 0)
        if numbered is not None and contributions:
            hi = 0
            for item in contributions:
                nums = [
                    int(n)
                    for n in _PAGE_NUMBER.findall(item.get("pages") or "")
                    if int(n) < _MAX_PLAUSIBLE_CONTRIB_PAGE
                ]
                if nums:
                    hi = max(hi, max(nums))
            if hi > numbered + unnumbered + _CONTENTS_EXTENT_MARGIN:
                flag(
                    "extent",
                    "contents-beyond-extent",
                    f"Contents reach page {hi}, more than {_CONTENTS_EXTENT_MARGIN} pages beyond extent {numbered + unnumbered}.",
                )
        spans = pub.get("valueSpans") or pub.get("fieldEvidence") or {}
        evidence = spans.get("pageCount" if flat else "extent", [])
        at = next(
            (
                v["textStart"]
                for v in evidence
                if "textStart" in v and v.get("part", "raw") == "raw"
            ),
            None,
        )
        if at is not None:
            line = source[source.rfind("\n", start, at) + 1 : at]
            if _VOLUME.match(line):
                flag(
                    "extent",
                    "volume-extent",
                    "The page count follows a numbered volume on the same line. Check whether it describes only that volume.",
                )
            if any(
                v.get("part") == "title" and v.get("textStart", -1) > at
                for v in spans.get("container", [])
            ):
                flag(
                    "container",
                    "container-after-extent",
                    "The container title occurs after the page count. Check whether it belongs to a later reference or review.",
                )
        # Printing lists often repeat the extent of the main edition.
        counts = {
            m.group()
            for line in passage.splitlines()
            if not line.lstrip().startswith("*")
            for m in _EXTENT.finditer(line)
        }
        if len(counts) > 1 and not (pub.get("extent") or {}).get("volumes"):
            flag(
                "extent",
                "multiple-extents",
                "The passage gives different page counts outside the bullet list. Check which work or volume each describes.",
            )
    return findings


def audit() -> dict:
    """Match the exporter's scoped and flat branches to the frozen register."""
    ids = export_tei.load_edition_ids()
    seen = set()
    findings = []
    counts = Counter()
    for record in export_tei.exported_pages(export_tei.load_dataset()):
        page = record["sourcePageId"]
        pubs = export_tei.load_layer(page)
        if len(pubs) != record.get("publicationCount", 0):
            raise ValueError(f"Rebuild incomplete publication layer for {page}")
        if not pubs and record["wikiPageKind"] == export_tei.PUBLICATION_KIND:
            pubs = [record]
        for pub in pubs:
            flat = pub is record
            key = pub["@id" if flat else "id"]
            if key in seen or key not in ids:
                raise ValueError(f"Duplicate or unregistered publication {key}")
            seen.add(key)
            layer = "flat" if flat else "publication"
            counts[layer] += 1
            for finding in assess(record, pub):
                findings.append(
                    {
                        "pageId": page,
                        "publicationId": key,
                        "teiId": ids[key],
                        "layer": layer,
                        "sourceSha256": None if flat else pub["sourceSlice"]["sha256"],
                        **finding,
                    }
                )
    if seen != set(ids):
        raise ValueError(f"Missing registered publications: {sorted(set(ids) - seen)}")
    gate = json.loads(
        (Path(OUTPUT_EDITIONS_DIR) / "validation-report.json").read_text(
            encoding="utf-8"
        )
    )
    return {
        "summary": {
            "checked": dict(counts),
            "byIssue": dict(Counter(f["issue"] for f in findings)),
            "flaggedPublications": len({f["publicationId"] for f in findings}),
        },
        "savedGate1": {
            "generatedAt": gate["generatedAt"],
            "checks": gate["checks"],
            "scope": "SHACL checks the Work/Edition graph. The selector and rebuild checks test source alignment and reproducibility. Neither establishes the scope of a publication value in the displayed Wiki text.",
        },
        "findings": findings,
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    report = audit()
    write_json(str(args.out.resolve()), report, indent=2)
    print(json.dumps(report["summary"]))


if __name__ == "__main__":
    main()
