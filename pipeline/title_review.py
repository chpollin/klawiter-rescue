"""Build the local publication title queue or check an exported decision file."""

import argparse
import json
from pathlib import Path

import export_tei
from lib.config import write_json
from lib.title_patches import validate_title_patches
from publication_audit import assess

SUGGESTIONS = Path(__file__).parent / "data/title-suggestions.json"
QUEUE = export_tei.ROOT / "docs/local/title-review.json"


def review_item(
    record: dict, pub: dict, tei_id: str, proposals: dict, finding: dict | None = None
) -> dict:
    cut = pub["sourceSlice"]
    source = record["fullBibliographicEntry"]
    start, end = cut["textStart"], cut["textEnd"]
    if not 0 <= start < end <= len(source):
        raise ValueError(f"Invalid source range for {tei_id}")
    passage = source[start:end]
    suggestion = note = ""
    finding = finding or {"field": "title", "issue": "missing-title", "reason": ""}
    proposal = proposals.get(pub["id"]) if finding["field"] == "title" else None
    review = ""
    reason = finding["reason"]
    if proposal and proposal["sourceSha256"] == cut["sha256"]:
        title = proposal["title"]
        review = proposal.get("agentReview", "")
        reason = proposal.get("reason", reason)
        if (
            title
            and passage.find(title) >= 0
            and passage.find(title) == passage.rfind(title)
        ):
            suggestion = title
        elif title:
            note = f"The proposed title “{title}” has no unique match in this passage. Check the source boundary before adding a title."
    return {
        "field": finding["field"],
        "issue": finding["issue"].replace("-", " ").capitalize(),
        "reason": reason,
        "agentReview": review,
        "context": source[max(0, start - 400) : end + 400],
        "teiLevel": "a" if pub.get("container") else "m",
        "evidence": [
            {"label": label, "value": str(value)}
            for label, value in (
                ("Title", pub.get("title")),
                ("Host", (pub.get("container") or {}).get("title")),
                ("Extent", (pub.get("extent") or {}).get("raw")),
            )
            if value
        ],
        "pageId": record["sourcePageId"],
        "publicationId": pub["id"],
        "teiId": tei_id,
        "pageTitle": record.get("title", ""),
        "year": str(pub.get("yearRaw") or pub.get("year") or ""),
        "publisher": pub.get("publisher", ""),
        "place": ", ".join(pub.get("places", [])),
        "sourceSha256": cut["sha256"],
        "passage": passage,
        "suggestion": suggestion,
        "note": note,
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--check", type=Path, help="Validate a local export without releasing it"
    )
    args = cli.parse_args()
    ids = export_tei.load_edition_ids()
    records = export_tei.exported_pages(export_tei.load_dataset())
    layers = {}
    suggestions = json.loads(SUGGESTIONS.read_text(encoding="utf-8"))
    gaps = []
    for record in records:
        page = record["sourcePageId"]
        if not record.get("publicationCount"):
            continue
        pubs = export_tei.load_layer(page)
        if len(pubs) != record["publicationCount"]:
            raise ValueError(f"Rebuild incomplete publication layer for page {page}")
        layers[page] = {"publications": pubs}
        for pub in pubs:
            if args.check:
                continue
            for finding in assess(record, pub):
                if finding["issue"] in {
                    "missing-title",
                    "volume-extent",
                    "section-break",
                    "embedded-header",
                    "same-title",
                    "container-after-extent",
                } or (finding["issue"] == "multiple-extents" and not pub.get("title")):
                    gaps.append(
                        review_item(record, pub, ids[pub["id"]], suggestions, finding)
                    )
    if args.check:
        count = validate_title_patches(args.check, records, layers, ids)
        print(f"Validated {count} title additions. No files changed.")
        return
    gaps.sort(
        key=lambda item: (
            item["field"] != "title",
            not item["suggestion"],
            item["pageId"],
        )
    )
    write_json(str(QUEUE), {"version": 1, "items": gaps})
    print(f"{len(gaps)} findings in {QUEUE}")


if __name__ == "__main__":
    main()
