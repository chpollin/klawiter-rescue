"""Build the Wiki-only three-page SZD trial from one checked selection.

The tracked registry provides identities independently of publication order.
The local TEI feeds the standards graph and SZD's search transform. The
saved selection is the replay input for both graphs (knowledge/tei-profile.md).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
from pathlib import Path
from tempfile import mkdtemp

import export_tei
from acceptance import SZD_SPLIT, XML_ID, T, _profile, _tei_all, check_export
from curation_case_212 import selected_wiki_record, validate_graph
from lxml import etree
from pyshacl import validate
from rdflib import DCTERMS, RDF, Graph, Namespace, URIRef
from szd_preflight import (
    DEFAULT_WWW,
    PID,
    RDF_ABOUT,
    _check_szd,
    _digest,
    _git,
    _ingest_ids,
    _rdf_ids,
)

PAGES = (212, 54, 5746)
ROOT = export_tei.ROOT
REGISTER = ROOT / "data/provenance/szd-pilot-edition-ids.json"
SEARCH_SHAPES = ROOT / "data/schema/szd-pilot-shapes.ttl"
STANDARD_SHAPES = ROOT / "data/schema/szd-pilot-standard-shapes.ttl"
DEFAULT_OUT = ROOT / "data/cache/szd-pilot"
SZDO_TERMS = Namespace("https://gams.uni-graz.at/o:szd.ontology#")
SZDO = f"{{{SZDO_TERMS}}}"
EDITION_IRI = f"https://gams.uni-graz.at/{PID}#"
LRM_MANIFESTATION = URIRef("http://iflastandards.info/ns/lrm/lrmer/E4")
DC = f"{{{DCTERMS}}}"
SCHEMA = Namespace("https://schema.org/")
TRANSLATOR_REF = re.compile(
    r"https://gams\.uni-graz\.at/o:szd\.personen#SZDPER\.[1-9]\d*"
)
XSD_YEAR = "http://www.w3.org/2001/XMLSchema#gYear"
RDF_RESOURCE = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource"
CREDIT_ROLES = {"translator", "editor", "illustrator"}
LANGUAGE_BASE = "http://id.loc.gov/vocabulary/iso639-2/"
RDF_DATATYPE = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}datatype"


def _json(path: Path) -> dict:
    return json.loads(path.read_bytes())


def _write_json(path: Path, data: dict) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def _registered_ids(
    records: list[dict], layers: dict, registry: dict
) -> dict[str, str]:
    keys = []
    for rec in records:
        pubs = layers[str(rec["sourcePageId"])]
        keys.extend([pub["id"] for pub in pubs] or [rec["@id"]])
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate Wiki publication key")
    if keys_set := set(keys) ^ registry.keys():
        raise ValueError(
            f"Edition register differs from Wiki selection: {sorted(keys_set)}"
        )
    ids = list(registry.values())
    if any(
        not isinstance(value, str)
        or not re.fullmatch(r"SZDKLA\.[1-9]\d*\.[1-9]\d*", value)
        for value in ids
    ):
        raise ValueError("Invalid SZD edition identifier in register")
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate SZD edition identifier in register")
    return registry


def select(review_file: Path | None = None) -> dict:
    """Capture the selected public-source values with their exact inputs."""
    wiki_raw = export_tei.DATASET.read_bytes()
    data = json.loads(wiki_raw)
    by_page = {row["sourcePageId"]: row for row in export_tei.exported_pages(data)}
    records = [by_page[page] for page in PAGES]
    layers = {}
    fingerprints = {"wikiProjection": _digest(wiki_raw), "publicationLayers": {}}
    for page in PAGES:
        source = export_tei.PUBLICATIONS / f"{page}.json"
        if source.is_file():
            raw = source.read_bytes()
            layer = json.loads(raw)
            if layer["sourcePageId"] != page:
                raise ValueError(
                    f"Publication layer belongs to another Wiki page: {page}"
                )
            layers[str(page)] = layer["publications"]
            fingerprints["publicationLayers"][str(page)] = _digest(raw)
        else:
            layers[str(page)] = []
    registry_raw = REGISTER.read_bytes()
    fingerprints["editionRegister"] = _digest(registry_raw)
    registry = json.loads(registry_raw)
    ids = _registered_ids(records, layers, registry["editionIds"])
    if review_file is not None:
        from review_case_212 import Review

        if not review_file.is_file():
            raise ValueError("The selected review journal does not exist")
        graph = Review(review_file, read_only=True).state()["graph"]
        validate_graph(graph)
        nodes = {node["@id"]: node for node in graph["@graph"]}
        if nodes["case:wiki-projection"]["sha256"] != fingerprints["wikiProjection"]:
            raise ValueError(
                "Entry 212 was reviewed against a different Wiki projection"
            )
        wiki = selected_wiki_record(nodes)
        if wiki["fullBibliographicEntry"] != records[0]["fullBibliographicEntry"]:
            raise ValueError("Entry 212 was reviewed against a different source text")
        records[0] = records[0] | wiki
    authority = registry["translatorAuthority"]
    record = records[0]
    if (
        record["@id"] != authority["record"]
        or record["revisionDates"]["lastRevisionId"] != authority["wikiRevision"]
        or record.get("translator") != authority["literal"]
        or authority["decision"] != "confirmed-by-operator"
        or layers["212"]
        or not TRANSLATOR_REF.fullmatch(authority["ref"])
    ):
        raise ValueError(
            "Translator authority no longer matches the selected Wiki credit"
        )
    records[0] = record | {"translatorRef": authority["ref"]}
    return {
        "stage": "local-staging-candidate",
        "inputs": fingerprints,
        "editionIds": ids,
        "translatorAuthority": authority,
        "records": records,
        "publicationLayers": layers,
        "metadata": data["_meta"],
    }


def _selected_tei(selection: dict) -> tuple[bytes, etree._Element]:
    records = selection["records"]
    layers = selection["publicationLayers"]
    ids = _registered_ids(records, layers, selection["editionIds"])
    meta = selection["metadata"]

    def load_layer(page: int) -> list[dict]:
        return layers[str(page)]

    tree = export_tei.render_records(records, meta, {}, load_layer, edition_ids=ids)
    raw = export_tei.serialize(tree)
    checks = check_export(
        raw,
        {row["sourcePageId"]: row for row in records},
        profile=_profile(),
        tei_all=_tei_all(),
        meta=meta,
        publication_layer=load_layer,
        edition_ids=ids,
    )
    if failures := [
        check["id"] for check in checks.checks if check["status"] != "pass"
    ]:
        raise ValueError(f"TEI selection checks failed: {', '.join(failures)}")
    if checks.doc is None or _ingest_ids(checks.doc) != set(ids.values()):
        raise ValueError("TEI inventory differs from the edition register")
    return raw, checks.doc


def _space(value: str) -> str:
    return re.sub(r"[ \t\n\r]+", " ", value).strip(" ")


def _texts(nodes: list[etree._Element]) -> list[str]:
    return sorted(_space("".join(node.itertext())) for node in nodes)


def _tei_titles(monogr: etree._Element) -> list[str]:
    return [title for title in _texts(monogr.findall(f"{T}title")) if title]


def _tei_years(monogr: etree._Element) -> list[str]:
    return sorted(
        _space(date.get("when"))
        for date in monogr.findall(f"{T}imprint/{T}date[@when]")
    )


def _language_codes(path: Path) -> dict[str, str]:
    primary = {}
    secondary = {}
    # The GAMS language fixture uses numeric xml:id values; only its codes matter.
    parser = etree.XMLParser(collect_ids=False, no_network=True)
    for entry in etree.parse(str(path), parser).iter("{*}entry"):
        iso2 = entry.find("{*}code[@type='ISO639-2']")
        if iso2 is None:
            continue
        code = _space(iso2.text or "")
        secondary.setdefault(code, code)
        for iso1 in entry.iterfind("{*}code[@type='ISO639-1']"):
            primary.setdefault(_space(iso1.text or ""), code)
    return secondary | primary


def _verify_fields(doc: etree._Element, rdf: Path, languages: Path) -> None:
    """Compare precisely the fields implemented by SZD's Klawiter transform."""
    output = etree.parse(str(rdf), parser=etree.XMLParser(no_network=True))
    manifestations = {
        item.get(RDF_ABOUT).rsplit("#", 1)[1]: item
        for item in output.iter(f"{SZDO}Manifestation")
    }
    codes = _language_codes(languages)
    for bibl in doc.iterfind(f"{T}text/{T}body/{T}listBibl/{T}biblStruct"):
        ident = bibl.get(XML_ID)
        monogr = bibl.find(f"{T}monogr")
        target = manifestations[ident]
        fields = {
            "title": _tei_titles(monogr),
            "dateOfPublication": _tei_years(monogr),
            "pubPlace": _texts(monogr.findall(f"{T}imprint/{T}pubPlace")),
            "publisher": _texts(monogr.findall(f"{T}imprint/{T}publisher")),
        }
        credits = {role: [] for role in sorted(CREDIT_ROLES | {"partyInvolved"})}
        for name in monogr.iterfind(f"{T}respStmt/*"):
            if name.tag not in {f"{T}orgName", f"{T}persName"}:
                continue
            role = name.get("role")
            credits[role if role in CREDIT_ROLES else "partyInvolved"].append(name)
        for role, names in credits.items():
            fields[f"{role}/{SZDO}name"] = _texts(names)
        for field, expected in fields.items():
            actual = target.findall(f"{SZDO}{field}")
            if _texts(actual) != expected:
                raise ValueError(f"TEI and SZD RDF differ: {ident} / {field}")
        expected_languages = []
        for lang in monogr.iterfind(f"{T}textLang"):
            code = codes.get(_space(lang.get("mainLang", "")))
            expected_languages.append(
                ("iri", LANGUAGE_BASE + code)
                if code
                else ("literal", _texts([lang])[0])
            )
        actual_languages = [
            ("iri", lang.get(RDF_RESOURCE))
            if lang.get(RDF_RESOURCE)
            else ("literal", _texts([lang])[0])
            for lang in target.iterfind(f"{SZDO}language")
        ]
        if sorted(expected_languages) != sorted(actual_languages):
            raise ValueError(f"TEI and SZD RDF differ: {ident} / language")
        if any(
            date.get(RDF_DATATYPE) != XSD_YEAR
            for date in target.findall(f"{SZDO}dateOfPublication")
        ):
            raise ValueError(
                f"SZD RDF publication year lacks a gYear datatype: {ident}"
            )


def _write_standard_rdf(doc: etree._Element, path: Path) -> None:
    """Write the standards description from the selected TEI."""
    rdf = f"{{{RDF}}}"
    xml = etree.Element(
        f"{rdf}RDF",
        nsmap={"rdf": str(RDF), "dcterms": str(DCTERMS), "schema": str(SCHEMA)},
    )
    for bibl in doc.iterfind(f"{T}text/{T}body/{T}listBibl/{T}biblStruct"):
        entry = etree.SubElement(
            xml, f"{rdf}Description", {RDF_ABOUT: EDITION_IRI + bibl.get(XML_ID)}
        )
        etree.SubElement(entry, f"{rdf}type", {RDF_RESOURCE: str(LRM_MANIFESTATION)})
        monogr = bibl.find(f"{T}monogr")
        for title in _tei_titles(monogr):
            etree.SubElement(entry, f"{DC}title").text = title
        for year in _tei_years(monogr):
            etree.SubElement(entry, f"{DC}issued", {RDF_DATATYPE: XSD_YEAR}).text = year
        for name in monogr.iterfind(
            f"{T}respStmt/{T}persName[@role='translator'][@ref]"
        ):
            ref = name.get("ref")
            if not name.get("source", "").startswith(
                "#"
            ) or not TRANSLATOR_REF.fullmatch(ref):
                raise ValueError(f"Unbound translator authority on {bibl.get(XML_ID)}")
            etree.SubElement(entry, f"{{{SCHEMA}}}translator", {RDF_RESOURCE: ref})
    path.write_bytes(
        etree.tostring(xml, encoding="UTF-8", xml_declaration=True, pretty_print=True)
    )


def _validate_rdf(graph: Graph, shapes: Path) -> None:
    conforms, _, report = validate(
        graph, shacl_graph=Graph().parse(shapes, format="turtle")
    )
    if not conforms:
        raise ValueError(f"RDF violates {shapes.name}:\n{report}")


def _verify_rdf_pair(standard: Graph, search: Graph) -> None:
    editions = set(standard.subjects(RDF.type, LRM_MANIFESTATION))
    if set(standard.subjects()) != editions:
        raise ValueError(
            "Standard RDF contains a subject outside the edition inventory"
        )
    if editions != set(search.subjects(RDF.type, SZDO_TERMS.Manifestation)):
        raise ValueError("Standard and search RDF identify different editions")
    for edition in sorted(editions):
        for general, legacy in (
            (DCTERMS.title, SZDO_TERMS.title),
            (DCTERMS.issued, SZDO_TERMS.dateOfPublication),
        ):
            if set(standard.objects(edition, general)) != set(
                search.objects(edition, legacy)
            ):
                raise ValueError(
                    f"Standard and search RDF differ: {edition} / {general}"
                )


def prepare(out: Path, szd: Path, www: Path, review_file: Path | None = None) -> Path:
    for root in (szd, www):
        if _git(root, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError(f"Uncommitted tracked SZD input: {root}")
    revisions = {root: _git(root, "rev-parse", "HEAD") for root in (szd, www)}
    out.mkdir(parents=True, exist_ok=True)
    run = Path(mkdtemp(prefix="szd-pilot-", dir=out))
    selection_file = run / "selection.json"
    _write_json(selection_file, select(review_file))
    selection = _json(selection_file)
    raw, doc = _selected_tei(selection)
    checker = _check_szd(szd, raw, include_person_index=True)
    tei = run / "SZDKLA.xml"
    tei.write_bytes(raw)
    build = run / "rdf"
    env = os.environ | {
        "SZD_WWW": str(www),
        "SZD_DATA_ROOT": str(szd),
        "SZD_RDF_BUILD_DIR": str(build),
    }
    subprocess.run(
        ["node", "local-test-build/build-rdf.mjs", "--label", "pilot", str(tei)],
        cwd=szd,
        env=env,
        check=True,
    )
    search_rdf = build / "pilot" / "SZDKLA.rdf.xml"
    if _rdf_ids(search_rdf, probe_credit=True) != set(selection["editionIds"].values()):
        raise ValueError("SZD RDF inventory differs from the edition register")
    _verify_fields(
        doc, search_rdf, szd / "local-test-build/fixtures/context-szd.LANGUAGES.xml"
    )
    rdf = run / "SZDKLA.rdf.xml"
    _write_standard_rdf(doc, rdf)
    standard_graph = Graph().parse(rdf, format="xml")
    search_graph = Graph().parse(search_rdf, format="xml")
    _validate_rdf(standard_graph, STANDARD_SHAPES)
    _validate_rdf(search_graph, SEARCH_SHAPES)
    _verify_rdf_pair(standard_graph, search_graph)
    for root, revision in revisions.items():
        if _git(root, "rev-parse", "HEAD") != revision or _git(
            root, "status", "--porcelain", "--untracked-files=no"
        ):
            raise ValueError(f"SZD checkout changed during the run: {root}")
    report_file = run / "report.json"
    _write_json(
        report_file,
        {
            "stage": selection["stage"],
            "pages": PAGES,
            "publications": len(selection["editionIds"]),
            "selectionSha256": _digest(selection_file.read_bytes()),
            "teiSha256": _digest(tei.read_bytes()),
            "rdfFile": rdf.name,
            "rdfSha256": _digest(rdf.read_bytes()),
            "searchRdfFile": search_rdf.relative_to(run).as_posix(),
            "searchRdfSha256": _digest(search_rdf.read_bytes()),
            "shacl": {"standard": "conforms", "search": "conforms"},
            "rdfParity": ["editionIds", "title", "publicationYear"],
            "agreedFields": [
                "title",
                "dateOfPublication",
                "pubPlace",
                "publisher",
                "credits",
                "language",
            ],
            "szdDataCommit": revisions[szd],
            "szdPresentationCommit": revisions[www],
            "szdCheck": checker,
        },
    )
    return report_file


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--szd", type=Path, default=SZD_SPLIT)
    parser.add_argument("--www", type=Path, default=DEFAULT_WWW)
    parser.add_argument(
        "--review212", type=Path, help="Existing local entry-212 review journal"
    )
    args = parser.parse_args()
    try:
        result = prepare(
            args.out.resolve(), args.szd.resolve(), args.www.resolve(), args.review212
        )
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"FEHLER {exc}\n")
    print(f"OK {result}")


if __name__ == "__main__":
    main()
