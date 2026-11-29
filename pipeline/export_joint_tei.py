"""Build and verify the private Klawiter Wiki–print TEI corpus."""

import base64
import gzip
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import export_tei as wiki
from local_print_tei import CHUNK_TYPE, build_print_component
from lxml import etree

ROOT = wiki.ROOT
PRINT = ROOT / "data" / "print" / "derived"
OUTPUT = PRINT / "tei" / "joint"
SCHEMA = ROOT / "data" / "cache" / "tei_all-4.12.0.rng"
ARCHIVE_NS = "urn:klawiter:local-corpus:source"


def header(root, title):
    """Describe the local corpus or its concordance component."""
    result = wiki._el(root, "teiHeader")
    files = wiki._el(result, "fileDesc")
    wiki._el(wiki._el(files, "titleStmt"), "title", title)
    statement = wiki._el(files, "publicationStmt")
    wiki._el(statement, "authority", "Klawiter Rescue")
    wiki._el(
        wiki._el(statement, "availability", status="restricted"),
        "p",
        "Local research copy. Print source rights are unresolved.",
    )
    wiki._el(wiki._el(files, "sourceDesc"), "p", "Klawiter Rescue pipeline snapshots.")
    return result


def archive(owner, path):
    """Preserve an exact structured input in a TEI header together with its fingerprint."""
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    name = path.relative_to(ROOT).as_posix()
    container = wiki._el(owner, "xenoData", type="source-snapshot")
    ET.SubElement(
        container,
        f"{{{ARCHIVE_NS}}}snapshot",
        path=name,
        sha256=digest,
        encoding="gzip+base64",
    ).text = base64.b64encode(gzip.compress(raw, compresslevel=6, mtime=0)).decode(
        "ascii"
    )
    return {"path": name, "bytes": len(raw), "sha256": digest}


def add_concordance(component, path, wiki_doc, print_ids):
    sources = {
        "klawiter:entry/" + b.get(wiki.XML_ID).removeprefix("src-wiki-"): b.get(
            wiki.XML_ID
        )
        for b in wiki_doc.iter(wiki._t("bibl"))
        if b.get("type") == "wikiPage"
    }
    publications = {
        b.get("corresp"): b.get(wiki.XML_ID)
        for b in wiki_doc.iter(wiki._t("biblStruct"))
    }
    counts = Counter()
    statuses = Counter()
    scopes = Counter()
    seen = set()
    relations = wiki._el(wiki._el(component, "standOff"), "listRelation")
    wiki._el(relations, "head", "Proposed publication identities")
    batch = None
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            claim = json.loads(line)
            ident = claim["id"]
            if ident in seen:
                raise ValueError(f"Duplicate concordance identifier: {ident}")
            seen.add(ident)
            counts[claim["predicate"]] += 1
            if claim["predicate"] != "samePublicationAs":
                continue
            statuses[claim["state"]] += 1
            if claim["state"] != "proposed":
                raise ValueError(f"Unrecognised concordance state for {ident}")
            target = claim["object"]
            page = target.startswith("klawiter:entry/")
            target_id = (sources if page else publications).get(target)
            if not target_id:
                raise ValueError(f"Unresolved Wiki endpoint for {ident}: {target}")
            scope = "wikiPage" if page else "wikiPublication"
            scopes[scope] += 1
            # Bounded lists avoid large ambiguous RNG repetitions.
            if batch is None or len(batch) == 256:
                batch = wiki._el(relations, "listRelation")
            wiki._el(
                batch,
                "relation",
                name="samePublicationAs",
                active="#" + print_ids[claim["subject"]],
                passive="#" + target_id,
                resp="#local-concordance",
                ana="#local-proposed",
                type=scope,
                subtype=claim["producer"]["rule"],
                n=ident,
                xml_id="match-" + ident.encode("utf-8").hex(),
            )
    if not statuses:
        raise ValueError("The local concordance contains no identity proposals")
    return sources, publications, dict(counts), dict(statuses), dict(scopes)


def validate(content, chunks):
    parser = etree.XMLParser(huge_tree=True, no_network=True, resolve_entities=False)
    doc = etree.fromstring(content, parser)
    schema = etree.RelaxNG(etree.parse(str(SCHEMA)))
    schema.assertValid(doc)
    ids = set()
    for element in doc.iter():
        ident = element.get(wiki.XML_ID)
        if ident:
            if ident in ids:
                raise ValueError(f"Duplicate XML identifier: {ident}")
            ids.add(ident)
    for relation in doc.iter(wiki._t("relation")):
        if relation.get("resp") != "#local-concordance":
            continue
        for key in ("active", "passive", "resp", "ana"):
            value = relation.get(key)
            if not value or not value.startswith("#") or value[1:] not in ids:
                raise ValueError(f"Unresolved local pointer: {relation.get('n')} {key}")
    print_archives = {
        node.get("n"): node
        for node in doc.iter(wiki._t("xenoData"))
        if node.get("type") == CHUNK_TYPE
    }
    if set(print_archives) != {chunk["path"] for chunk in chunks}:
        raise ValueError("Incomplete print archive")
    for chunk in chunks:
        raw = gzip.decompress(
            base64.b64decode(print_archives[chunk["path"]].text, validate=True)
        )
        if hashlib.sha256(raw).hexdigest() != chunk["sha256"]:
            raise ValueError(f"Print archive checksum differs: {chunk['path']}")
    for snapshot in doc.iter(f"{{{ARCHIVE_NS}}}snapshot"):
        raw = gzip.decompress(base64.b64decode(snapshot.text, validate=True))
        if hashlib.sha256(raw).hexdigest() != snapshot.get("sha256"):
            raise ValueError(f"Archived input checksum differs: {snapshot.get('path')}")


def build():
    """Collect the two source projections and preserve their unapproved proposals."""
    root = ET.Element(wiki._t("teiCorpus"), {wiki.XML_ID: "klawiter-local-corpus"})
    root_header = header(root, "Klawiter local Wiki and print corpus")
    archived = [archive(root_header, wiki.DATASET)]
    wiki_doc = wiki.build()
    wiki_doc.set(wiki.XML_ID, "klawiter-wiki")
    root.append(wiki_doc)

    print_paths = sorted((PRINT / "jsonld").rglob("*.jsonld"))
    if not print_paths:
        raise FileNotFoundError(
            "No structured print chunks under data/print/derived/jsonld"
        )
    print_doc, inventory = build_print_component(print_paths)
    root.append(print_doc)

    component = wiki._el(root, "TEI", xml_id="klawiter-concordance")
    claim_header = header(component, "Klawiter concordance and editorial status")
    for path in sorted((PRINT / "claims").glob("*.jsonl")):
        archived.append(archive(claim_header, path))
    encoding = wiki._el(claim_header, "encodingDesc")
    info = wiki._el(encoding, "appInfo")
    wiki._application(
        info,
        "klawiter-concordance",
        "1",
        "local-concordance",
        "Existing concordance rules",
    )
    taxonomy = wiki._el(wiki._el(encoding, "classDecl"), "taxonomy")
    category = wiki._el(taxonomy, "category", xml_id="local-proposed")
    wiki._el(
        category,
        "catDesc",
        "Machine-generated proposal. Editorial decision outstanding.",
    )
    sources, publications, predicates, statuses, scopes = add_concordance(
        component,
        PRINT / "claims" / "concordance.jsonl",
        wiki_doc,
        inventory["object_ids"],
    )
    wiki._el(
        wiki._el(wiki._el(component, "text"), "body"),
        "p",
        "See the stand-off proposals.",
    )

    payload = wiki.serialize(root)
    summary = {
        "scope": "private-research-corpus",
        "validation": "TEI P5 4.12.0 and local pointer checks",
        "wikiSourcePages": len(sources),
        "wikiProjectionRecords": len(wiki.load_dataset()["entries"]),
        "wikiPublications": len(publications),
        "printSourceRecords": len(inventory["record_ids"]),
        "printObjects": len(inventory["object_ids"]),
        "printApparatusItems": len(inventory["apparatus_ids"]),
        "printChunks": inventory["chunks"],
        "concordancePredicates": predicates,
        "identityProposalStates": statuses,
        "identityTargetScopes": scopes,
        "archivedInputs": archived,
        "xmlSha256": hashlib.sha256(payload).hexdigest(),
    }
    validate(payload, inventory["chunks"])
    return payload, summary


def main():
    payload, report = build()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as staging:
        xml = OUTPUT / "klawiter-wiki-print.xml"
        manifest = OUTPUT / "manifest.json"
        temp_xml = Path(staging) / xml.name
        temp_manifest = Path(staging) / manifest.name
        temp_xml.write_bytes(payload)
        temp_manifest.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        os.replace(temp_xml, xml)
        os.replace(temp_manifest, manifest)
    print(f"OK {xml.relative_to(ROOT)}")
    print(
        json.dumps(
            {
                key: value
                for key, value in report.items()
                if key not in {"archivedInputs", "printChunks"}
            }
        )
    )


if __name__ == "__main__":
    main()
