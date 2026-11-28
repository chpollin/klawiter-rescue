"""Check the local SZD preflight's ingest and RDF boundaries."""

import sys
from pathlib import Path

import pytest
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from szd_preflight import _ingest_ids, _rdf_ids  # noqa: E402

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
