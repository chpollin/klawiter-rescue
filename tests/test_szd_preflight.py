"""Check the local SZD preflight's ingest and RDF boundaries."""

import sys
from pathlib import Path

import pytest
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from szd_preflight import _ingest_ids, _rdf_ids, check_search_rdf  # noqa: E402

TEI = """<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc>
<publicationStmt><idno type="PID">o:szd.klawiter</idno>{extra}</publicationStmt>
</fileDesc></teiHeader><text><body><listBibl>
<biblStruct xml:id="SZDKLA.212.1"/></listBibl></body></text>{tail}</TEI>"""


def test_only_one_ingest_pid() -> None:
    doc = etree.fromstring(TEI.format(extra="", tail=""))
    assert _ingest_ids(doc) == {"SZDKLA.212.1"}
    duplicate = TEI.format(extra='<idno type="PID">o:szd.klawiter</idno>', tail="")
    with pytest.raises(ValueError, match="Expected one"):
        _ingest_ids(etree.fromstring(duplicate))


def test_ingest_refuses_print_witnesses() -> None:
    raw = TEI.format(extra="", tail='<standOff><bibl type="printEntry"/></standOff>')
    with pytest.raises(ValueError, match="print witnesses"):
        _ingest_ids(etree.fromstring(raw))


def test_rdf_manifestations_must_resolve_to_klawiter_ids(tmp_path: Path) -> None:
    path = tmp_path / "SZDKLA.rdf.xml"
    raw = (
        '<RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<Manifestation rdf:about="https://gams.uni-graz.at/{pid}#SZDKLA.212.1"/>'
        "</RDF>"
    )
    path.write_text(raw.format(pid="o:szd.klawiter"), encoding="utf-8")
    assert _rdf_ids(path) == {"SZDKLA.212.1"}
    path.write_text(raw.format(pid="o:szd.werke"), encoding="utf-8")
    with pytest.raises(ValueError, match="Klawiter IDs"):
        _rdf_ids(path)


SEARCH = """<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
xmlns:szd="https://gams.uni-graz.at/o:szd.ontology#"
xmlns:gams="https://gams.uni-graz.at/o:gams-ontology#">
<szd:Manifestation rdf:about="https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.10.1">
<gams:textualContent>Frankfurt am Main S. Fischer Verlag 1984</gams:textualContent>
<gams:isMemberOfCollection rdf:resource="https://gams.uni-graz.at/o:szd.klawiter"/>
</szd:Manifestation></rdf:RDF>"""


def test_search_reports_untitled_publication(tmp_path: Path) -> None:
    path = tmp_path / "search.rdf"
    path.write_text(SEARCH, encoding="utf-8")
    report = check_search_rdf(path, {"SZDKLA.10.1"})
    assert report["withoutTitle"] == ["SZDKLA.10.1"]
    assert report["manifestations"] == 1


def test_stale_index_with_correct_ids_and_valid_shape(tmp_path: Path) -> None:
    key = "SZDKLA.4376.1"
    title = "Schack, Amok och andra noveller"
    doc = etree.fromstring(
        TEI.format(extra="", tail="").replace(
            '<biblStruct xml:id="SZDKLA.212.1"/>',
            f'<biblStruct xml:id="{key}"><monogr><title>{title}</title></monogr></biblStruct>',
        )
    )
    path = tmp_path / "readback.rdf"
    raw = SEARCH.replace("SZDKLA.10.1", key).replace(
        "Frankfurt am Main S. Fischer Verlag 1984", "Stockholm 1943"
    )
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError, match="title differs on SZDKLA.4376.1"):
        check_search_rdf(path, {key}, tei=doc)
    path.write_text(
        raw.replace(
            "</szd:Manifestation>",
            f"<szd:title>{title}</szd:title></szd:Manifestation>",
        ),
        encoding="utf-8",
    )
    assert check_search_rdf(path, {key}, tei=doc)["withoutTitle"] == []


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">No data source define!</rdf:RDF>',
            "no Klawiter manifestations",
        ),
        (SEARCH.replace("10.1", "3.1"), "inventory differs"),
        (SEARCH.replace("textualContent", "other"), "Missing search text"),
        (SEARCH.replace("isMemberOfCollection", "other"), "Missing collection"),
        (
            SEARCH.replace("szd.ontology#", "szd.klawiter#"),
            "no Klawiter manifestations",
        ),
        (
            SEARCH.replace("</szd:Manifestation>", "<szd:title/></szd:Manifestation>"),
            "MinLengthConstraintComponent",
        ),
        (
            SEARCH.replace(
                "</szd:Manifestation>",
                '<szd:translator rdf:parseType="Resource"><szd:name>Eugen Relgis'
                "</szd:name></szd:translator></szd:Manifestation>",
            ),
            "OrConstraintComponent",
        ),
        (
            SEARCH.replace(
                "</szd:Manifestation>",
                '<rdf:type rdf:resource="http://iflastandards.info/ns/lrm/lrmer/E4"/>'
                "</szd:Manifestation>",
            ),
            "NotConstraintComponent",
        ),
    ],
)
def test_search_rejects_bad_readback(tmp_path: Path, raw: str, reason: str) -> None:
    path = tmp_path / "search.rdf"
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError, match=reason):
        check_search_rdf(path, {"SZDKLA.10.1"})


def test_readback_accepts_equivalent_rdf_xml(tmp_path: Path) -> None:
    path = tmp_path / "readback.rdf"
    raw = SEARCH.replace("szd:Manifestation", "rdf:Description").replace(
        "<gams:textualContent>",
        '<rdf:type rdf:resource="https://gams.uni-graz.at/o:szd.ontology#Manifestation"/><gams:textualContent>',
    )
    path.write_text(raw, encoding="utf-8")
    assert check_search_rdf(path, {"SZDKLA.10.1"})["manifestations"] == 1


def test_readback_requires_literal_text(tmp_path: Path) -> None:
    path = tmp_path / "readback.rdf"
    raw = SEARCH.replace(
        ">Frankfurt am Main S. Fischer Verlag 1984</gams:textualContent>",
        ' rdf:resource="https://gams.uni-graz.at/o:szd.klawiter"/>',
    )
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError, match="Missing search text"):
        check_search_rdf(path, {"SZDKLA.10.1"})


def test_readback_preserves_organizational_translator(tmp_path: Path) -> None:
    path = tmp_path / "readback.rdf"
    path.write_text(SEARCH.replace("10.1", "5746.1"), encoding="utf-8")
    with pytest.raises(ValueError, match="organizational translator"):
        check_search_rdf(path, {"SZDKLA.5746.1"})
