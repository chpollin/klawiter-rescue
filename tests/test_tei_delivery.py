"""The delivery form says what the export says, and its comparison notices damage."""

import copy
import sys
from pathlib import Path

import pytest

etree = pytest.importorskip("lxml.etree")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import export_tei  # noqa: E402
import szd_register_links  # noqa: E402
import tei_delivery as delivery  # noqa: E402

T = delivery.T
# 212 has the link of the operator, 2219 a person of the register, 2282 contributions by an author,
# 3 a volume with contents.
PAGES = [3, 212, 954, 2219, 2282]


@pytest.fixture(scope="module")
def export():
    return etree.fromstring(export_tei.serialize(export_tei.build(PAGES)))


@pytest.fixture(scope="module")
def delivered(export):
    links = delivery.load_links()
    return etree.fromstring(delivery.serialize(delivery.deliver(export, links)))


def test_nothing_of_the_export_is_missing(export, delivered):
    findings, added = delivery.differences(export, delivery.resolve(delivered))
    assert findings == []
    assert added["title"] and added["publisher"]


def test_values_name_only_what_differs_from_the_default(delivered):
    values = [el for el in delivered.iter() if el.get("source")]
    assert values
    assert not [el for el in values if el.get("resp") == "#app-rules"]
    assert not [el for el in values if el.get("ana") == "#not-reviewed"]


def test_links_of_the_operator_and_of_the_rules_stay_apart(delivered):
    states = {
        idno.text.partition("#")[2]: (idno.get("resp"), idno.get("ana"))
        for idno in delivered.iter(f"{T}idno")
        if idno.get("type") in delivery.SZD
    }
    assert ("#app-editor", "#confirmed") in states.values()
    assert states["SZDORG.25"] == ("#app-szd-register", "#proposed")


def test_works_are_linked_on_pages_of_texts_by_zweig_only(export):
    titles = set(delivery._work_titles(export))
    author_page = [
        el
        for pub in export.iter(f"{T}biblStruct")
        if (pub.get(delivery.XML_ID) or "").startswith("SZDKLA.2282.")
        for el in pub.iter(f"{T}title")
    ]
    volume = export.find(f".//{T}biblStruct/{T}monogr/{T}title")
    assert author_page and not titles & set(author_page)
    assert volume in titles


def test_a_title_with_a_namesake_in_the_register_stays_unlinked():
    register = etree.fromstring(
        '<listBibl xmlns="http://www.tei-c.org/ns/1.0">'
        '<bibl xml:id="SZDWRK.221"><title>Balzac</title></bibl>'
        '<bibl xml:id="SZDWRK.272"><title>Balzac (1908)</title></bibl>'
        '<bibl xml:id="SZDWRK.3"><title>Magellan</title></bibl></listBibl>'
    )
    assert szd_register_links.work_titles(register) == {
        "Balzac (1908)": "SZDWRK.272",
        "Magellan": "SZDWRK.3",
    }


def _drop_value(root):
    el = root.find(f".//{T}biblStruct//{T}date")
    el.getparent().remove(el)


def _change_text(root):
    root.find(f".//{T}publisher").text = "Insel"


def _change_passage(root):
    root.find(f".//{T}biblStruct//{T}title").set("source", "#src-wiki-3-s1")


def _overstate(root):
    root.find(f".//{T}biblStruct//{T}title").set("ana", "#confirmed")


def _lose_break_in_source(root):
    quote = root.find(f".//{T}quote")
    quote[0].tail = quote[0].tail.replace("\n", " ").strip()


def _wrong_target(root):
    root.find(f".//{T}placeName/../{T}idno").text = delivery.WIKIDATA + "Q1"


def _overstate_link(root):
    root.find(f".//{T}placeName[@ana='#proposed']").set("ana", "#confirmed")


def _wrong_default(root):
    for el in root.iter(f"{T}respons"):
        if el.get("ana"):
            el.set("ana", "#confirmed")


@pytest.mark.parametrize(
    "damage",
    [
        _drop_value,
        _change_text,
        _change_passage,
        _overstate,
        _lose_break_in_source,
        _wrong_target,
        _overstate_link,
        _wrong_default,
    ],
)
def test_damage_is_found(export, delivered, damage):
    broken = copy.deepcopy(delivered)
    damage(broken)
    findings, _ = delivery.differences(export, delivery.resolve(broken))
    assert findings
