"""Check the two real Wiki records and a rejected editorial status."""

import json
from pathlib import Path

import ai_correction_pilot as pilot
import export_tei
import pytest
from export_tei import XML_ID, _t
from lxml import etree


def test_proposals_leave_delivery_and_evidence_unchanged() -> None:
    base = etree.fromstring(export_tei.serialize(export_tei.build(list(pilot.PAGES))))
    doc = etree.fromstring(pilot.project())
    for tag in ("text", "listBibl", "listRelation"):
        assert [etree.tostring(el, with_tail=False) for el in base.iter(_t(tag))] == [
            etree.tostring(el, with_tail=False) for el in doc.iter(_t(tag))
        ]
    ids = {e.get(XML_ID): e for e in doc.iter() if XML_ID in e.attrib}
    notes = doc.find(".//" + _t("listAnnotation"))
    assert [n.get("subtype") for n in notes] == [
        "selectHeading",
        "selectHeading",
        "emend",
        "remove",
    ]
    for note in notes:
        for attr in ("target", "source", "resp", "change"):
            assert note.get(attr)[1:] in ids
        assert note.get("ana") == "#proposed"
        assert note.get("resp") == "#app-ai-review"
        evidence = note[0]
        assert evidence.text in "".join(ids[evidence.get("source")[1:]].itertext())
    assert notes[2][0].text == "S. Ficher Verlag"
    assert notes[2][1].text == "S. Fischer Verlag"
    assert notes[3].find(f"{_t('seg')}[@type='candidate']") is None
    notes[0].set("ana", "#confirmed")
    assert not etree.RelaxNG(file=str(pilot.SCHEMA)).validate(notes)


def test_wrong_wiki_revision_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = json.loads(pilot.INPUT.read_text(encoding="utf-8"))
    rows[0]["revision"] = rows[1]["revision"]
    wrong = tmp_path / "wrong.json"
    wrong.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setattr(pilot, "INPUT", wrong)
    with pytest.raises(ValueError, match="stale"):
        pilot.project()


def test_pinned_p5_offline() -> None:
    if not pilot.acceptance.TEI_ALL.is_file():
        pytest.skip("Optional P5 cache is populated by pipeline/acceptance.py")
    assert pilot.build() == pilot.project()
