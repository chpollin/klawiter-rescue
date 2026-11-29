"""Build the local print TEI component and preserve each JSON-LD input losslessly.

The native bibliography exposes extracted readings and their PDF anchors.
The original chunks in xenoData retain source selectors, ancillary records,
and field provenance at their original granularity.
"""

import base64
import gzip
import hashlib
import json
import re
from collections.abc import Iterable
from os.path import commonpath
from pathlib import Path
from xml.etree import ElementTree as ET

from export_tei import XML_ID, _el, _t

CHUNK_TYPE = "print-jsonld-gzip-base64"
PRINT_READING = "#print-extracted-reading"
INVALID_XML = re.compile(r"([\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff])")


def _id(kind: str, key: str) -> str:
    return f"print-{kind}-{key.encode('utf-8').hex()}"


def _header(tei: ET.Element) -> ET.Element:
    header = _el(tei, "teiHeader")
    description = _el(header, "fileDesc")
    title = _el(description, "titleStmt")
    _el(title, "title", "Klawiter print bibliography and apparatus")
    publication = _el(description, "publicationStmt")
    _el(publication, "authority", "Klawiter Rescue local research export")
    availability = _el(publication, "availability", status="restricted")
    _el(availability, "p", "Local research use. Print rights remain unresolved.")
    source = _el(description, "sourceDesc")
    _el(source, "p", "Structured JSON-LD export of the Klawiter print volumes.")
    encoding = _el(header, "encodingDesc")
    classification = _el(encoding, "classDecl")
    taxonomy = _el(classification, "taxonomy", xml_id="print-reading-status")
    category = _el(taxonomy, "category", xml_id=PRINT_READING[1:])
    _el(category, "catDesc", "Extracted reading in the input print projection.")
    return header


def _print_text(parent: ET.Element, tag: str, text: str, **attrs: str) -> None:
    # The source value and its offsets stay exact in the embedded JSON-LD.
    first, *parts = INVALID_XML.split(text)
    child = _el(parent, tag, first, **attrs)
    for character, trailing in zip(parts[::2], parts[1::2], strict=True):
        marker = _el(child, "g", f"[U+{ord(character):04X}]", type="extractedCodepoint")
        marker.tail = trailing


def _value_field(
    parent: ET.Element, source: dict, key: str, tag: str, **attrs: str
) -> None:
    field = source.get(key)
    if isinstance(field, dict) and field.get("value") not in (None, ""):
        _print_text(parent, tag, str(field["value"]), **attrs)


def _print_object(bibl: ET.Element, obj: dict) -> None:
    for key, label in [
        ("title", "title"),
        ("subtitle", "subtitle"),
        ("original_title", "original"),
    ]:
        _value_field(bibl, obj, key, "title", type=label)
    for person in obj.get("persons", []):
        credit = _el(bibl, "respStmt")
        for role in person["roles"]:
            if role.get("value"):
                _print_text(credit, "resp", str(role["value"]))
        if not len(credit):
            _el(credit, "resp", "Unspecified credit")
        _value_field(credit, person, "name", "name")
        if len(credit.findall(_t("name"))) == 0:
            bibl.remove(credit)
    for reading in obj.get("imprints", []):
        related = _el(bibl, "relatedItem", type="imprint")
        imprint = _el(related, "bibl")
        _value_field(imprint, reading, "place", "pubPlace")
        _value_field(imprint, reading, "publisher", "publisher")
        _value_field(imprint, reading, "year", "date")
        _value_field(imprint, reading, "year_end", "date", type="end")
        if not len(imprint):
            bibl.remove(related)
    language = obj.get("language") or obj.get("inherited", {}).get("language")
    if language:
        _value_field(bibl, {"language": language}, "language", "textLang")
    raw_extent = obj.get("extent", {}).get("raw")
    if isinstance(raw_extent, dict):
        _value_field(bibl, {"extent": raw_extent}, "extent", "biblScope", unit="extent")
    elif isinstance(raw_extent, str) and raw_extent:
        _print_text(bibl, "biblScope", raw_extent, unit="extent")
    for classification in obj.get("types", []):
        _value_field(
            bibl, {"class": classification}, "class", "note", type="classification"
        )


def _add_reading(
    obj: dict, source: dict, list_bibl: ET.Element, index: dict[str, str]
) -> None:
    key = obj["id"]
    if key in index:
        raise ValueError(f"Repeated print reading ID: {key}")
    selector = obj["selector"]
    start, end = selector["start"], selector["end"]
    if not 0 <= start < end <= len(source["text"]):
        raise ValueError(f"Out-of-bounds print selector: {key}")
    if (
        source["text"][start:end] != selector["exact"]
        or selector["exact"] != obj["objectText"]
    ):
        raise ValueError(f"Print selector disagrees with its source: {key}")
    kind = "object" if obj["type"] == "kp:PrintObject" else "apparatus"
    xml_id = index[key] = _id(kind, key)
    bibl = _el(
        list_bibl,
        "bibl",
        xml_id=xml_id,
        type="printObject" if kind == "object" else "apparatusItem",
        source=f"#{_id('record', source['id'])}",
        ana=PRINT_READING,
    )
    _el(bibl, "idno", key, type="printReading")
    _el(bibl, "idno", f"{start}:{end}", type="textPosition")
    if kind == "object":
        _print_object(bibl, obj)
    else:
        _value_field(bibl, obj, "term", "term")
        _el(bibl, "note", obj["kind"], type="apparatusKind")
    _print_text(bibl, "note", obj["objectText"], type="extractedPassage")


def _add_record(
    record: dict, sources: ET.Element, chunk_id: str, index: dict[str, str]
) -> None:
    key = record["id"]
    if key in index:
        raise ValueError(f"Repeated print source record ID: {key}")
    xml_id = index[key] = _id("record", key)
    bibl = _el(
        sources, "bibl", type="printRecord", xml_id=xml_id, source=f"#{chunk_id}"
    )
    _el(bibl, "idno", key, type="printRecord")
    _el(bibl, "idno", str(record["sha256"]), type="sha256")
    for field, unit in [
        ("volume", "volume"),
        ("pdfPage", "pdfPage"),
        ("pdfPageEnd", "pdfPageEnd"),
        ("line", "line"),
    ]:
        _el(bibl, "biblScope", str(record[field]), unit=unit)
    _el(bibl, "note", record["kind"], type="recordKind")


def build_print_component(paths: Iterable[Path]) -> tuple[ET.Element, dict]:
    """Return the print TEI and the local index of sources, readings, and chunks."""
    chunks = sorted(Path(path).resolve() for path in paths)
    if not chunks or len(chunks) != len(set(chunks)):
        raise ValueError("Print TEI needs a nonempty set of distinct JSON-LD chunks")
    base = Path(commonpath([path.parent for path in chunks]))
    tei = ET.Element(_t("TEI"), {XML_ID: "klawiter-print"})
    header = _header(tei)
    body = _el(_el(tei, "text"), "body")
    lists = {
        "printRecords": ET.Element(_t("listBibl")),
        "printObjects": ET.Element(_t("listBibl")),
        "printApparatus": ET.Element(_t("listBibl")),
    }
    sources, objects, apparatus = lists.values()
    summary = {"object_ids": {}, "apparatus_ids": {}, "record_ids": {}, "chunks": []}
    record_payloads = {}
    for path in chunks:
        label = path.relative_to(base).as_posix()
        raw = path.read_bytes()
        graph = json.loads(raw)["@graph"]
        chunk_id = _id("chunk", label)
        _el(
            header,
            "xenoData",
            base64.b64encode(gzip.compress(raw, compresslevel=6, mtime=0)).decode(
                "ascii"
            ),
            xml_id=chunk_id,
            type=CHUNK_TYPE,
            n=label,
        )
        summary["chunks"].append(
            {
                "path": label,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "nodes": len(graph),
            }
        )
        records = {}
        for record in graph:
            if "kp:Record" in record["type"]:
                key = record["id"]
                payload = hashlib.sha256(
                    json.dumps(record, sort_keys=True, ensure_ascii=False).encode(
                        "utf-8"
                    )
                ).digest()
                if key in record_payloads:
                    if record_payloads[key] != payload:
                        raise ValueError(f"Conflicting print source record: {key}")
                else:
                    record_payloads[key] = payload
                    _add_record(record, sources, chunk_id, summary["record_ids"])
                records[record["id"]] = record
        for obj in graph:
            match obj["type"]:
                case "kp:PrintObject":
                    listing, index = objects, summary["object_ids"]
                case "kp:ApparatusItem":
                    listing, index = apparatus, summary["apparatus_ids"]
                case _:
                    continue
            if obj["entry"] not in records:
                raise ValueError(f"Missing print source for {obj['id']} in {label}")
            _add_reading(obj, records[obj["entry"]], listing, index)
    # Bound list length for the repeated-choice content model of TEI P5.
    for kind, listing in lists.items():
        if not len(listing):
            continue
        section = _el(body, "div", type=kind)
        for offset in range(0, len(listing), 256):
            batch = _el(section, "listBibl", type=kind)
            batch.extend(listing[offset : offset + 256])
    if not len(body):
        raise ValueError("No structured print records or readings found in the chunks")
    return tei, summary
