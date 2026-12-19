"""Offline script pipeline for AI readings of two Wiki entries.

Run python pipeline/ai_correction_pilot.py --out PATH.xml with the pinned
P5 schema in data/cache. Following knowledge/tei-profile.md, build the
delivery projection first. Add stand-off proposals to a local copy only.
The proposal file is frozen agent output. No review decision is inferred.
"""

import argparse
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import acceptance
import export_tei
from export_tei import XML_ID, _application, _el, _indent, _t, serialize
from lxml import etree

HERE = Path(__file__).parent
INPUT = HERE / "data/ai-correction-pilot.json"
SCHEMA = HERE / "schema/ai-correction-notes.rng"
APP = "app-ai-review"
ACTIONS = {"title": "selectHeading", "publisher": "emend", "extent": "remove"}
PAGES = (2521, 4058)


def _proposal(index: dict[str, ET.Element], notes: ET.Element, row: dict) -> None:
    page, field = row["page"], row["field"]
    target = f"SZDKLA.{page}.1"
    wiki = f"src-wiki-{page}"
    revision = index[wiki].findtext(f"{_t('idno')}[@type='revision']")
    passage = index[wiki + "-text"]
    evidence = row["evidence"]
    if revision != row["revision"] or "".join(passage.itertext()).count(evidence) != 1:
        raise ValueError(f"{target}: stale or ambiguous evidence for {field}")

    publication = index[target]
    source = "#" + wiki + "-title"
    if field == "title":
        if publication.find(".//" + _t("title")).text:
            raise ValueError(f"{target}: title gap already filled")
        if not index[source[1:]].text.endswith(row["candidate"]):
            raise ValueError(f"{target}: title differs from Wiki heading")
    else:
        element = publication.find(
            ".//" + _t("measure" if field == "extent" else field)
        )
        if element is None or not element.text or element.text not in evidence:
            raise ValueError(f"{target}: {field} no longer matches evidence")
        source = element.get("source")
        if (
            index[source[1:]] not in passage.iter()
            or index[source[1:]].text != element.text
        ):
            raise ValueError(f"{target}: invalid source for {field}")

    note = _el(
        notes,
        "note",
        xml_id=f"proposal-{page}-{field}",
        type=field,
        subtype=ACTIONS[field],
        target="#" + target,
        source=source,
        resp="#" + APP,
        ana="#proposed",
        change="#record-proposals",
    )
    _el(note, "seg", evidence, type="evidence", source="#" + wiki + "-text")
    if "candidate" in row:
        _el(note, "seg", row["candidate"], type="candidate")
    _el(note, "seg", row["reason"], type="reason")


def build() -> bytes:
    if not acceptance.TEI_ALL.is_file():
        raise FileNotFoundError(
            f"Cache TEI P5 4.12.0 at {acceptance.TEI_ALL} before running offline"
        )
    raw = project()
    acceptance._tei_all().assertValid(etree.fromstring(raw))
    return raw


def project() -> bytes:
    doc = export_tei.build(list(PAGES))
    etree.RelaxNG(file=str(acceptance.PROFILE)).assertValid(
        etree.fromstring(serialize(doc))
    )
    index = {el.get(XML_ID): el for el in doc.iter() if XML_ID in el.attrib}
    header = doc.find(_t("teiHeader"))
    encoding = header.find(_t("encodingDesc"))
    _application(
        encoding.find(_t("appInfo")),
        "klawiter-ai-review",
        "1",
        APP,
        "LLM agent, no person. Offline replay of ai-correction-pilot.json. Version identifies the pilot workflow.",
    )
    policy = _el(_el(encoding, "editorialDecl"), "correction", method="markup")
    _el(
        policy,
        "p",
        "Wiki wording and exported fields remain unchanged. Stand-off notes propose a heading reading, a conjectural spelling or removal of a misassigned extent. Adoption requires a separate decision.",
    )
    _el(
        _el(header, "revisionDesc"),
        "change",
        "Recorded AI proposals for review. No bibliographic values were changed.",
        xml_id="record-proposals",
        when="2026-12-19",
        who="#" + APP,
        type="proposal",
    )
    notes = _el(doc.find(_t("standOff")), "listAnnotation", type="correctionProposals")
    for row in json.loads(INPUT.read_text(encoding="utf-8")):
        _proposal(index, notes, row)
    _indent(doc)
    raw = serialize(doc)
    parsed = etree.fromstring(raw)
    etree.RelaxNG(file=str(SCHEMA)).assertValid(
        parsed.find(".//" + _t("listAnnotation"))
    )

    return raw


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    out = parser.parse_args().out
    raw = build()
    if out.exists() and out.read_bytes() == raw:
        print(f"SKIP {out}")
        return
    with out.open("xb") as stream:
        stream.write(raw)
    print(f"OK {out}")


if __name__ == "__main__":
    main()
