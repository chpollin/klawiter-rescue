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
    nodes = doc.findall(f".//{pilot.T}body//{pilot.T}biblStruct")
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


def test_separate_graphs_pass_shacl_and_check_parity(
    tmp_path: Path,
) -> None:
    doc = etree.fromstring(
        b'<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><listBibl>'
        b'<biblStruct xml:id="SZDKLA.212.1"><monogr><title>Tolstoi, Nietzsche: Studii</title>'
        b'<imprint><date when="1996">1996</date></imprint></monogr></biblStruct>'
        b'<biblStruct xml:id="SZDKLA.54.7"><monogr><title/></monogr></biblStruct>'
        b"</listBibl></body></text></TEI>"
    )
    name = etree.SubElement(
        doc.find(f".//{pilot.T}monogr"),
        f"{pilot.T}respStmt",
    )
    etree.SubElement(
        name,
        f"{pilot.T}persName",
        role="translator",
        ref="https://gams.uni-graz.at/o:szd.personen#SZDPER.1153",
        source="#src-wiki-212-s1",
    ).text = "Eugen Relgis"
    search = tmp_path / "search.rdf.xml"
    search.write_text(
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
        'xmlns:szd="https://gams.uni-graz.at/o:szd.ontology#">'
        '<szd:Manifestation rdf:about="https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.212.1">'
        "<szd:title>Tolstoi, Nietzsche: Studii</szd:title>"
        '<szd:dateOfPublication rdf:datatype="http://www.w3.org/2001/XMLSchema#gYear">'
        "1996</szd:dateOfPublication>"
        "<szd:translator><szd:Person><szd:name>Eugen Relgis</szd:name></szd:Person></szd:translator>"
        "</szd:Manifestation>"
        '<szd:Manifestation rdf:about="https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.54.7"/>'
        "</rdf:RDF>",
        encoding="utf-8",
    )
    output = tmp_path / "standard.rdf.xml"
    pilot._write_standard_rdf(doc, output)
    standards = Graph().parse(output, format="xml")
    legacy = Graph().parse(search, format="xml")
    edition = URIRef("https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.212.1")
    untitled = URIRef("https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.54.7")
    assert set(standards.predicates()) == {
        RDF.type,
        DCTERMS.title,
        DCTERMS.issued,
        pilot.SCHEMA.translator,
    }
    assert standards.value(edition, pilot.SCHEMA.translator) == URIRef(
        "https://gams.uni-graz.at/o:szd.personen#SZDPER.1153"
    )
    assert standards.value(edition, DCTERMS.title) == Literal(
        "Tolstoi, Nietzsche: Studii"
    )
    assert standards.value(edition, DCTERMS.issued) == Literal(
        "1996", datatype=XSD.gYear
    )
    assert (untitled, RDF.type, pilot.LRM_MANIFESTATION) in standards
    assert standards.value(untitled, DCTERMS.title) is None
    pilot._validate_rdf(standards, pilot.STANDARD_SHAPES)
    pilot._validate_rdf(legacy, pilot.SEARCH_SHAPES)
    pilot._verify_rdf_pair(standards, legacy)

    wrong = URIRef("https://gams.uni-graz.at/o:szd.personen#SZDPER.1154")
    bad_authority = Graph() + standards
    bad_authority.set((edition, pilot.SCHEMA.translator, wrong))
    with pytest.raises(ValueError, match="HasValueConstraintComponent"):
        pilot._validate_rdf(bad_authority, pilot.STANDARD_SHAPES)

    unrelated = (
        URIRef("urn:klawiter:test:unregistered"),
        pilot.SZDO_TERMS.title,
        Literal("Unregistered"),
    )
    standards.add(unrelated)
    with pytest.raises(ValueError, match="outside the edition inventory"):
        pilot._verify_rdf_pair(standards, legacy)
    standards.remove(unrelated)

    standards.set((edition, DCTERMS.issued, Literal("1997", datatype=XSD.gYear)))
    pilot._validate_rdf(standards, pilot.STANDARD_SHAPES)
    with pytest.raises(
        ValueError, match="Standard and search RDF differ: .* / .*issued"
    ):
        pilot._verify_rdf_pair(standards, legacy)

    standards.add(
        (edition, pilot.SZDO_TERMS.title, Literal("Tolstoi, Nietzsche: Studii"))
    )
    with pytest.raises(ValueError, match="ClosedConstraintComponent"):
        pilot._validate_rdf(standards, pilot.STANDARD_SHAPES)
    legacy.add((edition, RDF.type, pilot.LRM_MANIFESTATION))
    with pytest.raises(ValueError, match="NotConstraintComponent"):
        pilot._validate_rdf(legacy, pilot.SEARCH_SHAPES)

    untyped = Graph().parse(
        data=(
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
            'xmlns:szd="https://gams.uni-graz.at/o:szd.ontology#">'
            '<szd:Manifestation rdf:about="https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.212.1">'
            "<szd:title>Tolstoi, Nietzsche: Studii</szd:title>"
            '<szd:translator rdf:parseType="Resource"><szd:name>Eugen Relgis</szd:name></szd:translator>'
            "</szd:Manifestation></rdf:RDF>"
        ),
        format="xml",
    )
    with pytest.raises(ValueError, match="OrConstraintComponent"):
        pilot._validate_rdf(untyped, pilot.SEARCH_SHAPES)


def test_selected_translator_keeps_the_wiki_selector() -> None:
    _, doc = pilot._selected_tei(pilot.select())
    (name,) = [
        el
        for el in doc.findall(f".//{pilot.T}respStmt/{pilot.T}persName[@ref]")
        if el.text == "Eugen Relgis"
    ]
    assert name.text == "Eugen Relgis"
    assert name.get("ref") == "https://gams.uni-graz.at/o:szd.personen#SZDPER.1153"
    assert name.get("source") == "#src-wiki-212-s1"
    (source,) = doc.findall(f".//{pilot.T}seg[@{pilot.XML_ID}='src-wiki-212-s1']")
    assert source.text == name.text
