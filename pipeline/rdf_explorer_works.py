"""Build the publication-history data for the works page of the local explorer.

Script-pipeline regime: rdf_explorer.build calls build() with the explorer model,
the concordance inventory, the frontend projection and the snapshot folder, and
this module writes works.json into that folder.

The unit is the Wiki page with its publication layer (docs/data/publications).
The edition graph's work is one work per source page of the Gate 1 corpus and
so adds no identity beyond the page, and a work hub links its editions only
through prose, so neither is a more reliable unit. A work hub additionally
carries translation statements, which are drawn as a separate unit and never
added to the publications.

Print objects enter only through their proposed samePublicationAs claims. A
claim targets either one publication or the whole page (klawiter:entry/N);
the second kind is kept apart, because it names no publication.
"""

import json
from collections import defaultdict
from pathlib import Path

import curation_case_529 as case

VOLUMES = ("I", "A1", "A2")
PUBLICATION = "klawiter:publication/"
ENTRY = "klawiter:entry/"


def _layers(root: Path) -> dict[int, list[dict]]:
    """Publication layer per page id, only pages that carry one."""
    layers = {}
    for path in sorted((root / "docs/data/publications").glob("*.json")):
        data = json.loads(path.read_bytes())
        layers[int(data["sourcePageId"])] = data["publications"]
    return layers


def _print_objects(folder: Path) -> dict[str, dict]:
    """Volume, address, first imprint year, type and title per print object."""
    objects = {}
    for volume in VOLUMES:
        with (folder / f"records/entries-{volume}.jsonl").open(
            encoding="utf8"
        ) as stream:
            for line in stream:
                for obj in json.loads(line).get("objects", []):
                    imprint = (obj.get("imprints") or [{}])[0]
                    year = imprint.get("year", {}).get("value")
                    objects[obj["id"]] = dict(
                        volume=volume,
                        address=obj.get("address", ""),
                        year=year if isinstance(year, int) else None,
                        type=((obj.get("types") or [{}])[0]).get("value", ""),
                        title=obj.get("title", {}).get("value", ""),
                    )
    return objects


def _publication(pub: dict, printed: list[str]) -> dict:
    extent = pub.get("extent")
    return dict(
        id=pub["id"],
        year=pub.get("year") if isinstance(pub.get("year"), int) else None,
        title=pub.get("title", ""),
        lang=pub.get("languageCode") or pub.get("language") or None,
        language=pub.get("language", ""),
        publisher=pub.get("publisher", ""),
        places=pub.get("places", []),
        edition=pub.get("editionStatement", ""),
        extent=extent.get("raw", "") if isinstance(extent, dict) else "",
        status=pub.get("reviewStatus", ""),
        print=printed,
    )


def _statement(item: dict) -> dict:
    year = item.get("year")
    return dict(
        year=year if isinstance(year, int) else None,
        yearRaw=item.get("yearRaw", ""),
        lang=item.get("languageCode") or item.get("language") or None,
        language=item.get("language", ""),
        title=item.get("container", "") or item.get("title", ""),
        place=item.get("place", ""),
        translator=item.get("translator", ""),
        publisher=item.get("publisher", ""),
    )


def works_data(
    concordance: dict, projection: dict, layers: dict, objects: dict
) -> dict:
    """Assemble the index, the per-page detail and the referenced print objects."""
    by_publication = defaultdict(list)
    by_page = defaultdict(list)
    for group in concordance["groups"]:
        for claim in group["claims"]:
            target = claim["target"]
            if target.startswith(PUBLICATION):
                if group["id"] not in by_publication[target]:
                    by_publication[target].append(group["id"])
            elif target.startswith(ENTRY):
                page = int(target.removeprefix(ENTRY))
                if group["id"] not in by_page[page]:
                    by_page[page].append(group["id"])

    known = {pub["id"] for pubs in layers.values() for pub in pubs}
    unresolved = sorted(set(by_publication) - known)
    if unresolved:
        raise ValueError(f"Proposals target unknown publications: {unresolved[:5]}")

    pages, detail, used = [], {}, set()
    for page_id, layer in layers.items():
        row = projection[page_id]
        pubs = [_publication(pub, by_publication.get(pub["id"], [])) for pub in layer]
        statements = [_statement(s) for s in row.get("translationStatements") or []]
        page_print = by_page.get(page_id, [])
        for pub in pubs:
            used.update(pub["print"])
        used.update(page_print)
        years = [p["year"] for p in pubs if p["year"] is not None]
        pages.append(
            dict(
                id=page_id,
                title=row.get("title", ""),
                kind=row.get("wikiPageKind") or "undetermined",
                pubs=len(pubs),
                langs=len({p["lang"] for p in pubs if p["lang"]}),
                first=min(years, default=None),
                last=max(years, default=None),
                statements=len(statements),
            )
        )
        detail[page_id] = dict(pubs=pubs, statements=statements, pagePrint=page_print)

    pages.sort(key=lambda p: (-p["pubs"], p["id"]))
    claims = {group["id"]: group for group in concordance["groups"]}
    printed = {}
    for key in sorted(used):
        group = claims[key]
        printed[key] = dict(
            objects.get(key, {}),
            targets=group["targets"],
            claims=[
                dict(
                    target=c["target"],
                    page=c["page"],
                    rule=c["rule"],
                    fields=c["fields"],
                    status=c["status"],
                )
                for c in group["claims"]
            ],
        )
    return dict(
        range=[
            min(p["first"] for p in pages if p["first"] is not None),
            max(p["last"] for p in pages if p["last"] is not None),
        ],
        pages=pages,
        detail=detail,
        print=printed,
    )


def check_counts(data: dict, layers: dict) -> None:
    """Every publication stands once, in the page that documents it."""
    ids = [pub["id"] for page in data["detail"].values() for pub in page["pubs"]]
    if len(ids) != len(set(ids)):
        raise ValueError("A publication appears on more than one page")
    if len(ids) != sum(len(layer) for layer in layers.values()):
        raise ValueError("Publication total differs from the publication files")
    for page in data["pages"]:
        if page["pubs"] != len(data["detail"][page["id"]]["pubs"]):
            raise ValueError(f"Index and detail disagree on page {page['id']}")


def build(model: dict, concordance: dict, projection: dict, output: Path) -> dict:
    """Write works.json into the snapshot folder and return the data for checks."""
    del model  # the explorer passes it to every page module; this page reads the layer
    layers = _layers(case.ROOT)
    data = works_data(concordance, projection, layers, _print_objects(case.PRINT))
    check_counts(data, layers)
    (output / "works.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    return data
