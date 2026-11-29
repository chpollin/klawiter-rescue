"""Build the local role pilot from pinned Wiki excerpts through TEI to RDF.

See knowledge/tei-profile.md for the source, authority and review boundaries.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import mkdtemp
from urllib.parse import urljoin

from acceptance import XML_ID, T, _tei_all
from export_tei import DATASET
from lxml import etree
from rdflib import DCTERMS, PROV, RDF, RDFS, XSD, Graph, Literal, Namespace, URIRef
from szd_pilot import (
    EDITION_IRI,
    LRM_MANIFESTATION,
    REGISTER,
    ROOT,
    _json,
    _validate_rdf,
)

SELECTION = ROOT / "data/provenance/role-pilot-selection.json"
SHAPES = ROOT / "data/schema/role-pilot-shapes.ttl"
DEFAULT_OUT = ROOT / "data/cache/role-pilot"
BF = Namespace("http://id.loc.gov/ontologies/bibframe/")
MARC = Namespace("http://id.loc.gov/vocabulary/relators/")
SCHEMA = Namespace("https://schema.org/")
CURATION = Namespace("https://chpollin.github.io/klawiter-rescue/vocab/curation.ttl#")
OBJECT_TYPES = {
    "edition": LRM_MANIFESTATION,
    "stage-text": SCHEMA.CreativeWork,
    "stage-production": SCHEMA.EventSeries,
}
# A fixed test base resolves package-relative IRIs without a machine-specific path.
VALIDATION_BASE = "https://example.invalid/klawiter-role-pilot/roles.ttl"


def _element(
    parent: etree._Element, tag: str, text: str | None = None, **attrs: str
) -> etree._Element:
    if "id" in attrs:
        attrs[XML_ID] = attrs.pop("id")
    node = etree.SubElement(parent, f"{T}{tag}", attrs)
    node.text = text
    return node


def _offset(text: str, phrase: str, when: str) -> int:
    if not phrase or text.count(phrase) != 1:
        raise ValueError(f"Missing or ambiguous Wiki anchor for {when}: {phrase!r}")
    return text.index(phrase)


def _render_tei(selection: dict, rows: dict[int, dict], register: dict) -> bytes:
    root = etree.Element(f"{T}TEI", nsmap={None: T[1:-1]})
    description = _element(_element(root, "teiHeader"), "fileDesc")
    _element(_element(description, "titleStmt"), "title", "Klawiter role pilot")
    _element(_element(description, "publicationStmt"), "p", "Local model pilot")
    _element(
        _element(description, "sourceDesc"),
        "p",
        "Pinned Wiki revisions and exact selected passages in standOff.",
    )
    standoff = _element(root, "standOff")
    revisions = _element(standoff, "listBibl", type="wiki-revisions")
    people = _element(standoff, "listPerson")
    revisions_by_page = {}
    authority = register["translatorAuthority"]
    for key, name in selection["agents"].items():
        if key != "relgis":
            _element(_element(people, "person", id=f"agent-{key}"), "persName", name)
    for key, revision in selection["revisions"].items():
        page = int(key)
        row = rows[page]
        if row["revisionDates"]["lastRevisionId"] != revision:
            raise ValueError(f"Wiki revision changed for {page}")
        source = _element(revisions, "bibl", id=f"wiki-{page}")
        _element(source, "title", row["title"])
        _element(source, "idno", key, type="MediaWiki-page")
        _element(source, "idno", str(revision), type="MediaWiki-revision")
        revisions_by_page[page] = source
    body = _element(_element(root, "text"), "body")
    listing = _element(body, "listBibl", type="role-targets")
    for item in selection["objects"]:
        _render_object(
            listing,
            item,
            rows[item["page"]],
            revisions_by_page[item["page"]],
            selection["agents"],
            authority,
            register["editionIds"],
        )
    return etree.tostring(
        root, encoding="UTF-8", xml_declaration=True, pretty_print=True
    )


def _render_object(
    listing: etree._Element,
    item: dict,
    record: dict,
    revision_node: etree._Element,
    agents: dict,
    authority: dict,
    edition_ids: dict,
) -> None:
    ident = item["id"]
    text = record["fullBibliographicEntry"]
    start_marker, end_marker = item["scope"]
    start = _offset(text, start_marker, ident)
    end = start + len(start_marker)
    end += _offset(text[end:], end_marker, ident)
    scope = text[start:end]
    node = _element(listing, "bibl", id=ident, type=item["type"])
    if record["@id"] in edition_ids:
        if ident != edition_ids[record["@id"]]:
            raise ValueError(f"Registered edition mismatch for {ident}")
        node.set("sameAs", EDITION_IRI + ident)
    if performed := item.get("performed"):
        node.set("corresp", f"#{performed}")
    _element(node, "title", item["title"])
    if year := item.get("year"):
        if year not in scope:
            raise ValueError(f"Edition year not found in Wiki scope for {ident}")
        _element(node, "date", year, when=year)
    rendered = {}
    for credit in item["credits"]:
        code = credit["code"]
        evidence = credit["quote"]
        offset = _offset(scope, evidence, f"{ident}/{code}") + start
        if evidence not in rendered:
            ref = f"evidence-{ident}-{code}"
            rendered[evidence] = ref
            note = _element(revision_node, "note", type="source-excerpt")
            _element(
                note, "quote", evidence, id=ref, n=f"{offset}:{offset + len(evidence)}"
            )
        for key in credit["agents"]:
            name = agents[key]
            if name not in evidence:
                raise ValueError(
                    f"Agent {key} is outside the source passage for {ident}"
                )
            ref = f"#agent-{key}"
            if key == "relgis":
                if (
                    record["@id"] != authority["record"]
                    or record["revisionDates"]["lastRevisionId"]
                    != authority["wikiRevision"]
                    or name != authority["literal"]
                    or authority["decision"] != "confirmed-by-operator"
                    or not authority["ref"].startswith(
                        "https://gams.uni-graz.at/o:szd.personen#SZDPER."
                    )
                ):
                    raise ValueError(
                        "The Relgis authority no longer matches the Wiki credit"
                    )
                ref = authority["ref"]
            statement = _element(
                node,
                "respStmt",
                id=f"credit-{ident}-{code}-{key}",
                ana=str(CURATION.Proposed),
                source=f"#{rendered[evidence]}",
            )
            _element(
                _element(statement, "resp"),
                "ref",
                credit["label"],
                target=str(MARC[code]),
            )
            _element(statement, "persName", name, ref=ref)


def _fragment(ref: str) -> URIRef:
    return URIRef("roles.xml" + ref if ref.startswith("#") else ref)


def _rdf_from_tei(doc: etree._Element) -> Graph:
    graph = Graph()
    for prefix, namespace in (
        ("bf", BF),
        ("marc", MARC),
        ("schema", SCHEMA),
        ("k", CURATION),
        ("kla", Namespace(EDITION_IRI)),
        ("person", Namespace("https://gams.uni-graz.at/o:szd.personen#")),
        ("lrm", Namespace(str(LRM_MANIFESTATION).removesuffix("E4"))),
    ):
        graph.bind(prefix, namespace)
    for bibl in doc.iterfind(f"{T}standOff/{T}listBibl/{T}bibl"):
        revision = _fragment(f"#{bibl.get(XML_ID)}")
        fields = {n.get("type"): n.text for n in bibl.iterfind(f"{T}idno")}
        graph.add((revision, RDF.type, PROV.Entity))
        graph.add(
            (
                revision,
                DCTERMS.identifier,
                Literal(
                    f"MediaWiki page {fields['MediaWiki-page']}, revision {fields['MediaWiki-revision']}"
                ),
            )
        )
        for quote in bibl.iterfind(f"{T}note/{T}quote"):
            source = _fragment(f"#{quote.get(XML_ID)}")
            graph.add((source, RDF.type, PROV.Entity))
            graph.add((source, DCTERMS.isPartOf, revision))
    for agent in doc.iterfind(f"{T}standOff/{T}listPerson/{T}person"):
        subject = _fragment(f"#{agent.get(XML_ID)}")
        graph.add((subject, RDF.type, BF.Person))
        graph.add((subject, RDFS.label, Literal(agent.findtext(f"{T}persName"))))
    objects = doc.findall(f"{T}text/{T}body/{T}listBibl/{T}bibl")
    ids = {
        f"#{item.get(XML_ID)}": _fragment(item.get("sameAs") or f"#{item.get(XML_ID)}")
        for item in objects
    }
    for item in objects:
        subject = ids[f"#{item.get(XML_ID)}"]
        graph.add((subject, RDF.type, OBJECT_TYPES[item.get("type")]))
        graph.add((subject, DCTERMS.title, Literal(item.findtext(f"{T}title"))))
        if date := item.findtext(f"{T}date"):
            graph.add((subject, DCTERMS.issued, Literal(date, datatype=XSD.gYear)))
        if performed := item.get("corresp"):
            graph.add((subject, SCHEMA.workPerformed, ids[performed]))
        for statement in item.iterfind(f"{T}respStmt"):
            credit = _fragment(f"#{statement.get(XML_ID)}")
            graph.add((subject, BF.contribution, credit))
            graph.add((credit, RDF.type, BF.Contribution))
            graph.add(
                (credit, BF.agent, _fragment(statement.find(f"{T}persName").get("ref")))
            )
            graph.add(
                (
                    credit,
                    BF.role,
                    URIRef(statement.find(f"{T}resp/{T}ref").get("target")),
                )
            )
            graph.add((credit, DCTERMS.source, _fragment(statement.get("source"))))
            graph.add((credit, CURATION.reviewStatus, URIRef(statement.get("ana"))))
    return graph


def _validate_tei(encoded: bytes, rows: dict[int, dict]) -> etree._Element:
    doc = etree.fromstring(encoded, parser=etree.XMLParser(no_network=True))
    _tei_all().assertValid(doc)
    ids = {node.get(XML_ID): node for node in doc.iter() if node.get(XML_ID)}
    for bibl in doc.iterfind(f"{T}standOff/{T}listBibl/{T}bibl"):
        page = int(bibl.findtext(f"{T}idno[@type='MediaWiki-page']"))
        source = rows[page]["fullBibliographicEntry"]
        for quote in bibl.iterfind(f"{T}note/{T}quote"):
            start, end = map(int, quote.get("n").split(":"))
            if source[start:end] != quote.text:
                raise ValueError(f"Source selector differs from Wiki page {page}")
    for stmt in doc.iter(f"{T}respStmt"):
        quote = ids.get(stmt.get("source", "")[1:])
        name = stmt.find(f"{T}persName")
        if quote is None or quote.tag != f"{T}quote" or name.text not in quote.text:
            raise ValueError(f"Unbound role source for {stmt.get(XML_ID)}")
        ref = name.get("ref")
        if ref.startswith("#"):
            person = ids.get(ref[1:])
            if person is None or name.text != person.findtext(f"{T}persName"):
                raise ValueError(f"Unbound role agent for {stmt.get(XML_ID)}")
    return doc


def build(out: Path) -> Path:
    """Write validated TEI and its Turtle projection to a new run directory."""
    selection = _json(SELECTION)
    rows = {
        row["sourcePageId"]: row
        for row in _json(DATASET)["entries"]
        if str(row["sourcePageId"]) in selection["revisions"]
    }
    encoded = _render_tei(selection, rows, _json(REGISTER))
    graph = _rdf_from_tei(_validate_tei(encoded, rows))
    turtle = graph.serialize(format="turtle")
    exported = Graph().parse(data=turtle, format="turtle", publicID=VALIDATION_BASE)
    resolved = {
        tuple(
            URIRef(urljoin(VALIDATION_BASE, term)) if isinstance(term, URIRef) else term
            for term in triple
        )
        for triple in graph
    }
    if set(exported) != resolved:
        raise ValueError("The exported Turtle differs from the TEI projection")
    _validate_rdf(exported, SHAPES)
    out.mkdir(parents=True, exist_ok=True)
    run = Path(mkdtemp(prefix="role-pilot-", dir=out))
    (run / "roles.xml").write_bytes(encoded)
    (run / "roles.ttl").write_text(turtle, encoding="utf-8", newline="\n")
    return run


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    try:
        result = build(args.out)
    except (KeyError, OSError, ValueError, etree.LxmlError) as exc:
        parser.exit(1, f"FEHLER {exc}\n")
    print(f"OK TEI P5 and SHACL: {result}")


if __name__ == "__main__":
    main()
