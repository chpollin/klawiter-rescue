"""Read the two competing Amok proposals from local sources and project them to RDF.

Run uv run --locked python -m pipeline.print_volumes.curation_amok from the root.
"""

import hashlib
import json
from pathlib import Path

from rdflib import DCTERMS, PROV, RDF, XSD, BNode, Graph, Literal

from pipeline.curation_case_529 import CUR, DATA, KP, LRM, OA, PRINT, ROOT, RULE, SCHEMA
from pipeline.curation_case_529 import _proposal as add_proposal

PAGE = 3
PRINT_ID = "I/A/1#1"
WIKI = DATA["wiki-3"]
WITNESS = DATA["print-I-A-1-1"]
EDITION = DATA["edition-print-I-A-1-1"]


def rows(path: Path):
    with path.open(encoding="utf-8") as source:
        yield from map(json.loads, source)


def build_graph() -> Graph:
    (record,) = (
        row for row in rows(PRINT / "records/entries-I.jsonl") if row["id"] == "I/A/1"
    )
    if hashlib.sha256(record["text"].encode()).hexdigest() != record["sha256"]:
        raise ValueError("Print record fingerprint mismatch")
    (obj,) = (obj for obj in record["objects"] if obj["id"] == PRINT_ID)
    (imprint,) = obj["imprints"]
    (revision,) = (
        row
        for row in rows(PRINT / "wiki/revisions.jsonl")
        if row["page"] == PAGE and row["latest"]
    )
    layer = json.loads((ROOT / "docs/data/publications/3.json").read_bytes())
    editions = {row["id"]: row for row in layer["publications"]}
    graph = Graph()
    for prefix, ns in (
        ("klawiter", DATA),
        ("cur", CUR),
        ("lrm", LRM),
        ("schema", SCHEMA),
        ("oa", OA),
    ):
        graph.bind(prefix, ns)
    rev = DATA[f"wiki-revision-{revision['rev']}"]
    for triple in (
        (WIKI, RDF.type, DCTERMS.BibliographicResource),
        (WIKI, DCTERMS.source, rev),
        (rev, RDF.type, PROV.Entity),
        (WITNESS, RDF.type, DCTERMS.BibliographicResource),
        (WITNESS, DCTERMS.identifier, Literal(PRINT_ID)),
        (WITNESS, SCHEMA.about, EDITION),
        (EDITION, RDF.type, LRM.E4),
        (EDITION, DCTERMS.title, Literal(obj["title"]["value"])),
        (
            EDITION,
            DCTERMS.issued,
            Literal(str(imprint["year"]["value"]), datatype=XSD.gYear),
        ),
        (WITNESS, DCTERMS.isPartOf, DATA["print-record-I-A-1"]),
        (DATA["print-record-I-A-1"], KP.sha256, Literal(record["sha256"])),
    ):
        graph.add(triple)
    targets = set()
    for claim in rows(PRINT / "claims/concordance.jsonl"):
        if claim["subject"] != PRINT_ID or claim["predicate"] != "samePublicationAs":
            continue
        evidence = claim["evidence"]
        if (
            claim["producer"]["rule"] != RULE
            or claim["state"] != "proposed"
            or evidence["print"] != {"record": record["id"], "sha256": record["sha256"]}
            or evidence["wiki_page"] != PAGE
            or layer["sourcePageId"] != PAGE
        ):
            raise ValueError("Unexpected Amok proposal provenance")
        publication = editions[claim["object"]]
        cut = publication["sourceSlice"]
        block = revision["text"][cut["start"] : cut["end"]]
        if hashlib.sha256(block.encode()).hexdigest() != cut["sha256"]:
            raise ValueError("Wiki edition block fingerprint mismatch")
        line = evidence["wiki_line"]
        starts = []
        offset = cut["start"]
        for raw_line in block.splitlines(keepends=True):
            if raw_line.rstrip("\r\n") == line:
                starts.append(offset)
            offset += len(raw_line)
        (start,) = starts
        end = start + len(line)
        edition = DATA[
            "edition-wiki-" + publication["id"].removeprefix("klawiter:publication/")
        ]
        targets.add(edition)
        proposal = add_proposal(graph, claim, WIKI, WITNESS, edition, EDITION)
        passage, selector = BNode(), BNode()
        for triple in (
            (WIKI, SCHEMA.about, edition),
            (edition, RDF.type, LRM.E4),
            (edition, DCTERMS.title, Literal(publication["title"])),
            (
                edition,
                DCTERMS.issued,
                Literal(str(publication["year"]), datatype=XSD.gYear),
            ),
            (proposal, DCTERMS.source, passage),
            (passage, RDF.type, OA.SpecificResource),
            (passage, OA.hasSource, rev),
            (passage, RDF.value, Literal(line)),
            (passage, OA.hasSelector, selector),
            (selector, RDF.type, OA.TextPositionSelector),
            (selector, OA.start, Literal(start)),
            (selector, OA.end, Literal(end)),
        ):
            graph.add(triple)
    if len(targets) < 2:
        raise ValueError("The Amok comparison requires competing edition targets")
    return graph


if __name__ == "__main__":
    target = PRINT / "curation/amok.ttl"
    graph = build_graph()
    target.parent.mkdir(parents=True, exist_ok=True)
    graph.serialize(target, format="turtle")
    print(target)
