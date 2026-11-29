"""Build the local RDF pilot from the existing exports, without touching SZD ingest.

Run with uv run --locked python pipeline/curation_case_529.py. The draft
identifiers and the local publication boundary are defined in knowledge/data.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from tempfile import mkdtemp

from lxml import etree
from pyshacl import validate
from rdflib import (
    DCTERMS,
    PROV,
    RDF,
    SKOS,
    XSD,
    BNode,
    Graph,
    Literal,
    Namespace,
    URIRef,
)
from rdflib.compare import isomorphic

ROOT = Path(__file__).resolve().parents[1]
PRINT = ROOT / "data/print/derived"
OUT = PRINT / "curation/entry-529"
SHAPES = ROOT / "data/schema/curation-529-shapes.ttl"
DATA = Namespace("https://chpollin.github.io/klawiter-rescue/id/")
CUR = Namespace("https://example.invalid/klawiter-curation#")
KP = Namespace("https://chpollin.github.io/klawiter-rescue/vocab/print/")
LRM = Namespace("http://iflastandards.info/ns/lrm/lrmer/")
OA = Namespace("http://www.w3.org/ns/oa#")
SCHEMA = Namespace("https://schema.org/")
LEGACY = Namespace("https://chpollin.github.io/klawiter-rescue/vocab/")
TEI = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
PAGE = 529
CLAIM = "claim:dab1f43981ee0dba"
PRINT_ID = "A2/F/p369l28#1"
RULE = "p07.title-year-field"
WORK = URIRef("https://gams.uni-graz.at/o:szd.werkindex#SZDWRK.2")
WIKI_LINE = re.compile(
    r"\[(?P<original>[^]]+)\]\. Translated by (?P<translator>.+?)\. "
    r"(?P<extent>\S+)\s+\((?P<place>[^)]+)\): (?P<publisher>.+?), (?P<year>\d{4})"
)
FIELDS = {
    "extent": DCTERMS.extent,
    "place": SCHEMA.location,
    "publisher": SCHEMA.publisher,
    "translator": SCHEMA.translator,
}


def _json(path: Path) -> dict:
    return json.loads(path.read_bytes())


def _xml_node(path: Path, identifier: str) -> etree._Element:
    for _, node in etree.iterparse(
        str(path), events=("end",), no_network=True, resolve_entities=False
    ):
        if node.get(XML_ID) == identifier:
            return node
    raise ValueError(f"{path.name} lacks source anchor {identifier}")


def _text(node: etree._Element | None) -> str:
    return "".join(node.itertext()).strip() if node is not None else ""


def _wiki() -> tuple[dict, dict, str]:
    record = _json(ROOT / f"data/output/entries/{PAGE}.jsonld")
    bibl = _xml_node(ROOT / "data/output/tei/klawiter-all.xml", f"src-wiki-{PAGE}")
    quote = bibl.find(f"{TEI}quote")
    credit_anchor = f"src-wiki-{PAGE}-s1"
    revision = bibl.findtext(f"{TEI}idno[@type='revision']")
    passage = WIKI_LINE.fullmatch(_text(quote))
    source_revision = record["revisionDates"]["lastRevisionId"]
    if passage is None or revision != str(source_revision):
        raise ValueError(
            "Wiki source changed. Rebuild and check the page 529 TEI export"
        )
    fields = passage.groupdict()
    fields["title"] = _text(bibl.find(f"{TEI}title"))
    quote_credit = quote.find(f"{TEI}seg[@{XML_ID}='{credit_anchor}']")
    categories = [
        _text(segment)
        for segment in bibl.findall(f"{TEI}note[@type='categories']/{TEI}seg")
    ]
    if (
        categories != record["categories"]
        or fields["title"] != record["name"]["@value"]
        or fields["translator"] != _text(quote_credit)
        or fields["translator"] != record["translator"]["name"]
        or fields["publisher"] != record["publisher"]["name"]
        or fields["year"] != record["datePublished"]
        or record["sourcePageId"] != PAGE
    ):
        raise ValueError("Wiki source and page 529 JSON-LD disagree")
    work = _xml_node(
        ROOT / "data/provenance/szd-work-index.xml", WORK.rsplit("#", 1)[1]
    )
    if fields["original"] != work.findtext(f"{TEI}title"):
        raise ValueError("Wiki original title does not match the selected SZD work")
    return record, fields, credit_anchor


def _selection(value: dict, text: str, source: str) -> tuple[int, int]:
    anchor = value["selector"]
    start, end = anchor["start"], anchor["end"]
    if value["source"] != source or not 0 <= start < end <= len(text):
        raise ValueError(f"Invalid print anchor for {value['field']}")
    if text[start:end] != anchor["exact"]:
        raise ValueError(f"Print wording changed for {value['field']}")
    return start, end


def _print() -> tuple[dict, dict, dict, dict, tuple[int, int], str]:
    dataset = _json(PRINT / "jsonld/A2/F-3.jsonld")
    nodes = {item["id"]: item for item in dataset["@graph"]}
    obj = nodes[PRINT_ID]
    record = nodes[obj["entry"]]
    text = record["text"]
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != record["sha256"]:
        raise ValueError("Print record text differs from its recorded checksum")
    locator = record["id"]
    (imprint,) = obj["imprints"]
    (person,) = obj["persons"]
    (role,) = person["roles"]
    values = {
        "title": obj["title"],
        "original": obj["original_title"],
        "year": imprint["year"],
        "place": imprint["place"],
        "publisher": imprint["publisher"],
        "extent": obj["extent"]["raw"],
        "translator": person["name"],
    }
    for value in values.values():
        _selection(value, text, locator)
    start, _ = _selection(role, text, locator)
    _, end = _selection(person["name"], text, locator)
    if role["value"] != "translator" or start >= end:
        raise ValueError("Print translation credit changed")
    obj_selector = obj["selector"]
    if text[obj_selector["start"] : obj_selector["end"]] != obj["objectText"]:
        raise ValueError("Print object selector does not resolve in its source record")
    suffix = re.search(r"(\[[^]]+\])\.\s*$", obj["objectText"])
    if suffix is None:
        raise ValueError("The unresolved terminal print notation is missing")
    inherited = obj["inherited"]["language"]
    heading = nodes[inherited["source"]]
    _selection(inherited, heading["text"], heading["id"])
    if inherited["value"] != "Estonian":
        raise ValueError(
            "The print language heading no longer supports the selected case"
        )
    return (
        record,
        heading,
        obj,
        {key: value["value"] for key, value in values.items()},
        (start, end),
        suffix[1],
    )


def _claim(record: dict, wiki: dict, print_fields: dict) -> dict:
    with (PRINT / "claims/concordance.jsonl").open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if CLAIM in line]
    matches = [row for row in rows if row["id"] == CLAIM]
    if len(matches) != 1:
        raise ValueError("Expected one selected proposal in the p07 concordance")
    (claim,) = matches
    evidence = claim["evidence"]
    tokens = {
        str(wiki["extent"]).split("/", 1)[0],
        wiki["place"].casefold(),
        wiki["publisher"].casefold(),
        wiki["translator"].split()[-1].casefold(),
    }
    wiki_line = WIKI_LINE.fullmatch(evidence["wiki_line"].strip())
    if (
        claim["subject"] != PRINT_ID
        or claim["object"] != f"klawiter:entry/{PAGE}"
        or claim["predicate"] != "samePublicationAs"
        or claim["producer"]["rule"] != RULE
        or claim["state"] != "proposed"
        or evidence["wiki_page"] != PAGE
        or wiki_line is None
        or wiki_line.groupdict() != {key: wiki[key] for key in WIKI_LINE.groupindex}
        or evidence["print"] != {"record": record["id"], "sha256": record["sha256"]}
        or set(evidence["second_field"]) != FIELDS.keys()
        or set(evidence["second_field_values"]) != tokens
        or any(str(print_fields[key]) != wiki[key] for key in wiki)
    ):
        raise ValueError("The concordance and source evidence for 529 no longer agree")
    return claim


def _credits(
    graph: Graph,
    expression: URIRef,
    publisher: URIRef | BNode,
    translator: URIRef | BNode,
    fields: dict,
) -> None:
    for item, item_type, name in (
        (publisher, SCHEMA.Organization, fields["publisher"]),
        (translator, SCHEMA.Person, fields["translator"]),
    ):
        graph.add((item, RDF.type, item_type))
        graph.add((item, SCHEMA.name, Literal(name)))
    graph.add((expression, SCHEMA.translator, translator))


def _statement(
    graph: Graph,
    subject: URIRef,
    predicate: URIRef,
    value: URIRef | BNode | Literal,
    source: URIRef | BNode,
) -> None:
    node = BNode()
    graph.add((node, RDF.subject, subject))
    graph.add((node, RDF.predicate, predicate))
    graph.add((node, RDF.object, value))
    graph.add((node, DCTERMS.source, source))


def _description(
    graph: Graph,
    witness: URIRef,
    edition: URIRef,
    expression: URIRef,
    publisher: URIRef | BNode,
    translator: URIRef | BNode,
    fields: dict,
) -> None:
    event = BNode()
    lang = "et"
    for triple in (
        (witness, RDF.type, DCTERMS.BibliographicResource),
        (witness, SCHEMA.about, edition),
        (edition, RDF.type, LRM.E4),
        (edition, DCTERMS.title, Literal(fields["title"], lang=lang)),
        (edition, DCTERMS.issued, Literal(fields["year"], datatype=XSD.gYear)),
        (edition, DCTERMS.extent, Literal(fields["extent"])),
        (edition, SCHEMA.publisher, publisher),
        (edition, SCHEMA.publication, event),
        (event, RDF.type, SCHEMA.PublicationEvent),
        (event, SCHEMA.location, Literal(fields["place"])),
        (expression, RDF.type, LRM.E3),
        (expression, RDF.type, SCHEMA.CreativeWork),
        (expression, SCHEMA.inLanguage, Literal(lang)),
        (expression, LRM.R2i, WORK),
        (expression, LRM.R3, edition),
    ):
        graph.add(triple)
    _credits(graph, expression, publisher, translator, fields)


def _wiki_provenance(graph: Graph, record: dict, anchor: str) -> BNode:
    revision = record["revisionDates"]
    revision_iri = DATA[f"wiki-revision-{revision['lastRevisionId']}"]
    scheme = DATA["wiki-categories"]
    (label,) = record["categories"]
    if label != "Fiction / Volumes (Estonian)":
        raise ValueError("The selected MediaWiki category for 529 changed")
    category = DATA["wiki-category-fiction-volumes-estonian"]
    credit = BNode()
    for triple in (
        (DATA["wiki-529"], DCTERMS.hasVersion, revision_iri),
        (revision_iri, RDF.type, PROV.Entity),
        (
            revision_iri,
            PROV.generatedAtTime,
            Literal(revision["lastRevisionTimestamp"], datatype=XSD.dateTime),
        ),
        (DATA["wiki-529"], SCHEMA.keywords, category),
        (scheme, RDF.type, SKOS.ConceptScheme),
        (category, RDF.type, SKOS.Concept),
        (category, RDF.type, SCHEMA.DefinedTerm),
        (category, SKOS.prefLabel, Literal(label, lang="en")),
        (category, SKOS.inScheme, scheme),
        (credit, DCTERMS.isPartOf, revision_iri),
        (credit, DCTERMS.identifier, Literal(f"klawiter-all.xml#{anchor}")),
    ):
        graph.add(triple)
    return credit


def _print_provenance(
    graph: Graph,
    witness: URIRef,
    record: dict,
    heading: dict,
    bounds: tuple[int, int],
    notation: str,
) -> tuple[BNode, URIRef]:
    record_iri = DATA["print-record-A2-F-p369l28"]
    heading_iri = DATA["print-heading-A2-F-p369l20"]
    for iri, source in ((record_iri, record), (heading_iri, heading)):
        for triple in (
            (iri, DCTERMS.identifier, Literal(source["id"])),
            (iri, KP.volume, Literal(source["volume"])),
            (iri, KP.pdfPage, Literal(source["pdfPage"])),
            (iri, KP.line, Literal(source["line"])),
        ):
            graph.add(triple)
    credit, selector = BNode(), BNode()
    for triple in (
        (witness, DCTERMS.identifier, Literal(PRINT_ID)),
        (witness, DCTERMS.isPartOf, record_iri),
        (witness, DCTERMS.description, Literal(notation)),
        (record_iri, KP.part, Literal(record["part"])),
        (record_iri, KP.sha256, Literal(record["sha256"])),
        (heading_iri, RDF.value, Literal(heading["text"])),
        (credit, RDF.type, OA.SpecificResource),
        (credit, OA.hasSource, record_iri),
        (credit, OA.hasSelector, selector),
        (selector, RDF.type, OA.TextPositionSelector),
        (selector, OA.start, Literal(bounds[0])),
        (selector, OA.end, Literal(bounds[1])),
    ):
        graph.add(triple)
    return credit, heading_iri


def _proposal(
    graph: Graph,
    claim: dict,
    wiki_witness: URIRef,
    print_witness: URIRef,
    wiki_edition: URIRef,
    print_edition: URIRef,
) -> URIRef:
    proposal = DATA[f"proposal-{claim['id'].split(':', 1)[1]}"]
    activity, association = BNode(), BNode()
    software = DATA["software-p07-concordance"]
    plan = DATA[f"rule-{RULE}"]
    for triple in (
        (proposal, RDF.type, PROV.Entity),
        (proposal, RDF.subject, print_edition),
        (proposal, RDF.predicate, CUR.samePublicationAs),
        (proposal, RDF.object, wiki_edition),
        (proposal, CUR.reviewStatus, Literal(claim["state"])),
        (proposal, PROV.wasDerivedFrom, wiki_witness),
        (proposal, PROV.wasDerivedFrom, print_witness),
        (proposal, PROV.wasGeneratedBy, activity),
        (activity, RDF.type, PROV.Activity),
        (activity, PROV.qualifiedAssociation, association),
        (association, RDF.type, PROV.Association),
        (association, PROV.agent, software),
        (association, PROV.hadPlan, plan),
        (software, RDF.type, PROV.SoftwareAgent),
        (
            software,
            DCTERMS.identifier,
            Literal("pipeline/print_volumes/p07_concordance.py"),
        ),
        (plan, RDF.type, PROV.Plan),
        (plan, DCTERMS.identifier, Literal(claim["producer"]["rule"])),
    ):
        graph.add(triple)
    for field in (
        DCTERMS.title,
        DCTERMS.issued,
        *(FIELDS[key] for key in claim["evidence"]["second_field"]),
    ):
        graph.add((proposal, CUR.matchedField, field))
    return proposal


def build_graph() -> tuple[Graph, dict]:
    """Read the actual exports and project the selected witnesses after source checks."""
    wiki_record, wiki_fields, anchor = _wiki()
    print_record, heading, print_object, print_fields, bounds, notation = _print()
    claim = _claim(print_record, wiki_fields, print_fields)
    graph = Graph()
    for prefix, namespace in (
        ("klawiter", DATA),
        ("cur", CUR),
        ("kp", KP),
        ("lrm", LRM),
        ("schema", SCHEMA),
        ("oa", OA),
    ):
        graph.bind(prefix, namespace)
    wiki_witness, print_witness = DATA["wiki-529"], DATA["print-A2-F-p369l28-1"]
    wiki_edition, print_edition = (
        DATA["edition-wiki-529"],
        DATA["edition-print-A2-F-p369l28-1"],
    )
    wiki_expression, print_expression = (
        DATA["expression-wiki-529"],
        DATA["expression-print-A2-F-p369l28-1"],
    )
    wiki_translator = URIRef(
        wiki_record["translator"]["@id"].replace("klawiter:", str(LEGACY), 1)
    )
    wiki_publisher = URIRef(
        wiki_record["publisher"]["@id"].replace("klawiter:", str(LEGACY), 1)
    )
    print_translator = BNode()
    _description(
        graph,
        wiki_witness,
        wiki_edition,
        wiki_expression,
        wiki_publisher,
        wiki_translator,
        wiki_fields,
    )
    _description(
        graph,
        print_witness,
        print_edition,
        print_expression,
        BNode(),
        print_translator,
        print_fields,
    )
    graph.add((WORK, DCTERMS.title, Literal(wiki_fields["original"], lang="de")))
    wiki_credit = _wiki_provenance(graph, wiki_record, anchor)
    print_credit, heading_iri = _print_provenance(
        graph, print_witness, print_record, heading, bounds, notation
    )
    _statement(graph, wiki_expression, SCHEMA.translator, wiki_translator, wiki_credit)
    _statement(
        graph, print_expression, SCHEMA.translator, print_translator, print_credit
    )
    _statement(graph, print_expression, SCHEMA.inLanguage, Literal("et"), heading_iri)
    proposal = _proposal(
        graph, claim, wiki_witness, print_witness, wiki_edition, print_edition
    )
    aliases = {
        "wiki": {
            wiki_record["@id"].replace("klawiter:", str(LEGACY), 1): str(wiki_witness)
        },
        "print": {
            "https://chpollin.github.io/klawiter-rescue/print/"
            + print_object["id"]: str(print_witness)
        },
        "proposals": {claim["id"]: str(proposal)},
    }
    return graph, aliases


def validate_graph(graph: Graph) -> None:
    conforms, _, report = validate(graph, shacl_graph=SHAPES.as_posix(), advanced=True)
    if not conforms:
        raise ValueError(f"RDF violates the local curation profile:\n{report}")


def build() -> Path:
    """Write only under the ignored print tree, after both serializations are checked."""
    graph, aliases = build_graph()
    validate_graph(graph)
    encodings = {"witnesses.ttl": "turtle", "witnesses.jsonld": "json-ld"}
    serializations = {}
    for filename, format_ in encodings.items():
        encoded = graph.serialize(format=format_)
        if not isomorphic(graph, Graph().parse(data=encoded, format=format_)):
            raise ValueError(f"RDF round trip changed the graph in {filename}")
        serializations[filename] = encoded
    OUT.mkdir(parents=True, exist_ok=True)
    run = Path(mkdtemp(prefix="run-", dir=OUT))
    for filename, encoded in serializations.items():
        (run / filename).write_text(encoded, encoding="utf-8", newline="\n")
    (run / "iri-migration.json").write_text(
        json.dumps(aliases, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return run


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.parse_args()
    try:
        result = build()
    except (KeyError, OSError, ValueError, etree.LxmlError) as exc:
        parser.exit(1, f"FEHLER Build the Wiki and local print exports first. {exc}\n")
    print(f"OK source evidence, SHACL and RDF round trips: {result}")


if __name__ == "__main__":
    main()
