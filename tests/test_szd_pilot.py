"""Regressions for registered TEI identities and the SZD RDF projection."""

from pathlib import Path

import export_tei
import pytest
import szd_pilot as pilot
from lxml import etree
from rdflib import DCTERMS, RDF, XSD, Graph, Literal, URIRef


def test_registered_ids_follow_publication_keys_when_order_changes() -> None:
    selection = pilot.select()
    records = selection["records"]
    layers = selection["publicationLayers"]
    registry = selection["editionIds"]
    layers["54"].reverse()
    pilot._registered_ids(records, layers, registry)
    doc = export_tei.render_records(
        records,
        selection["metadata"],
        {},
        lambda page: layers[str(page)],
        edition_ids=registry,
    )
    assert len(registry) == 33
    nodes = list(doc.iter(f"{pilot.T}biblStruct"))
    assert {node.get("corresp"): node.get(pilot.XML_ID) for node in nodes} == registry
    assert nodes[1].get(pilot.XML_ID) == "SZDKLA.54.31"


def test_register_rejects_an_unregistered_key_and_duplicate_id() -> None:
    records = [{"sourcePageId": 212, "@id": "klawiter:entry/212"}]
    layers = {
        "212": [
            {"id": "klawiter:publication/212-1996-a"},
            {"id": "klawiter:publication/212-1996-b"},
        ]
    }
    with pytest.raises(ValueError, match="differs from Wiki selection"):
        pilot._registered_ids(records, layers, {"klawiter:entry/212": "SZDKLA.212.1"})
    with pytest.raises(ValueError, match="Duplicate SZD edition identifier"):
        pilot._registered_ids(
            records, layers, {pub["id"]: "SZDKLA.212.1" for pub in layers["212"]}
        )


def test_rdf_check_rejects_a_changed_publication_year(tmp_path: Path) -> None:
    doc = etree.fromstring(
        b'<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><listBibl>'
        b'<biblStruct xml:id="SZDKLA.212.1"><monogr><title>Tolstoi, Nietzsche: Studii</title>'
        b'<imprint><date when="1996">1996</date></imprint></monogr></biblStruct>'
        b"</listBibl></body></text></TEI>"
    )
    languages = tmp_path / "languages.xml"
    languages.write_text("<languages/>", encoding="utf-8")
    rdf = tmp_path / "candidate.rdf.xml"
    rdf.write_text(
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
        'xmlns:szd="https://gams.uni-graz.at/o:szd.ontology#">'
        '<szd:Manifestation rdf:about="https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.212.1">'
        "<szd:title>Tolstoi, Nietzsche: Studii</szd:title>"
        '<szd:dateOfPublication rdf:datatype="http://www.w3.org/2001/XMLSchema#gYear">'
        "1997</szd:dateOfPublication></szd:Manifestation></rdf:RDF>",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="SZDKLA.212.1 / dateOfPublication"):
        pilot._verify_fields(doc, rdf, languages)


def test_standard_projection_keeps_search_graph_and_shacl_checks_parity(
    tmp_path: Path,
) -> None:
    doc = etree.fromstring(
        b'<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><listBibl>'
        b'<biblStruct xml:id="SZDKLA.212.1"><monogr><title>Tolstoi, Nietzsche: Studii</title>'
        b'<imprint><date when="1996">1996</date></imprint></monogr></biblStruct>'
        b'<biblStruct xml:id="SZDKLA.54.1"><monogr><title/></monogr></biblStruct>'
        b"</listBibl></body></text></TEI>"
    )
    search = tmp_path / "search.rdf.xml"
    search.write_text(
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
        'xmlns:szd="https://gams.uni-graz.at/o:szd.ontology#">'
        '<szd:Manifestation rdf:about="https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.212.1">'
        "<szd:title>Tolstoi, Nietzsche: Studii</szd:title>"
        '<szd:dateOfPublication rdf:datatype="http://www.w3.org/2001/XMLSchema#gYear">'
        "1996</szd:dateOfPublication>"
        '<szd:translator rdf:parseType="Resource"><szd:name>Eugen Relgis</szd:name></szd:translator>'
        "</szd:Manifestation>"
        '<szd:Manifestation rdf:about="https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.54.1"/>'
        "</rdf:RDF>",
        encoding="utf-8",
    )
    output = tmp_path / "combined.rdf.xml"
    pilot._add_standard_terms(doc, search, output)
    graph = Graph().parse(output, format="xml")
    edition = URIRef("https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.212.1")
    untitled = URIRef("https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.54.1")
    assert graph.value(edition, DCTERMS.title) == Literal("Tolstoi, Nietzsche: Studii")
    assert graph.value(edition, DCTERMS.issued) == Literal("1996", datatype=XSD.gYear)
    assert (untitled, RDF.type, pilot.LRM_MANIFESTATION) in graph
    assert graph.value(untitled, DCTERMS.title) is None
    pilot._validate_rdf(graph)
    pilot._verify_search_rdf(graph, search)

    translator = graph.value(
        edition, URIRef("https://gams.uni-graz.at/o:szd.ontology#translator")
    )
    graph.remove((edition, None, translator))
    with pytest.raises(ValueError, match="original SZD search graph"):
        pilot._verify_search_rdf(graph, search)

    graph.set((edition, DCTERMS.issued, Literal("1997", datatype=XSD.gYear)))
    with pytest.raises(ValueError, match="EqualsConstraintComponent"):
        pilot._validate_rdf(graph)

    graph.set((edition, DCTERMS.issued, Literal("1996", datatype=XSD.gYear)))
    graph.remove((edition, RDF.type, pilot.LRM_MANIFESTATION))
    with pytest.raises(ValueError, match="ClassConstraintComponent"):
        pilot._validate_rdf(graph)
