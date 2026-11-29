"""Build and verify the local, source-bound JSON-LD and TEI case for entry 212.

The input snapshots are the existing wiki and print projections. This trial
runs no extractor or model and records no human decisions.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

from export_tei import (
    ROOT,
    _el,
    _indent,
    _load_claims,
    _t,
    load_dataset,
    render_records,
    serialize,
)
from lxml import etree
from pyshacl import validate
from rdflib import Dataset, Graph, URIRef

PAGE = 212
PRINT = ROOT / "data/print/derived"
OUT = PRINT / "curation/entry-212"
PDF = ROOT / "data/print/III Addendum II.pdf"
CASE = "urn:klawiter:curation:entry-212:"
SZD_EDITION = "https://gams.uni-graz.at/o:szd.klawiter#SZDKLA.212.1"
EDITORIAL_PLAN = "case:editorial-review-plan"
CURATION = "https://chpollin.github.io/klawiter-rescue/vocab/curation.ttl#"
SHAPES = ROOT / "data/schema/curation-212-shapes.ttl"
METHODS = {
    "regex": "k:RegexExtraction",
    "rule": "k:RuleExtraction",
    "llm": "k:LLMEnrichment",
    "inherited": "k:InheritedFromSourceContext",
    "editor": "k:EditorialCorrection",
}
REVIEW_STATES = {
    "not-reviewed": "k:NotReviewed",
    "proposed": "k:Proposed",
    "confirmed": "k:Confirmed",
    "contested": "k:Contested",
    "rejected": "k:Rejected",
}
METHOD_CODES = {iri: code for code, iri in METHODS.items()}
REVIEW_CODES = {iri: code for code, iri in REVIEW_STATES.items()}
PRINT_IRI = "https://chpollin.github.io/klawiter-rescue/print/"
WIKI = "klawiter:entry/212"
CHUNKS = {"A2/C/p147l36#1": "C-1.jsonld", "A2/G/p564l2#1": "G-2.jsonld"}
TERMS = {
    "title": "schema:name",
    "year": "schema:datePublished",
    "publisher": "schema:publisher",
    "location": "schema:locationCreated",
    "translator": "schema:translator",
    "language": "schema:inLanguage",
    "languageCode": "schema:inLanguage",
    "pageCount": "schema:numberOfPages",
}
PRINT_FIELDS = {
    "title": "schema:name",
    "imprints[0].year": "schema:datePublished",
    "imprints[0].place": "schema:locationCreated",
    "imprints[0].publisher": "schema:publisher",
    "persons[0].name": "schema:translator",
    "inherited.language": "schema:inLanguage",
    "extent.parts[0].text": "schema:numberOfPages",
}
WIKI_SOURCE = (
    "sourcePageId",
    "sourceTextId",
    "sourceBlobId",
    "revisionDates",
    "categories",
    "printAddressCitations",
    "wikiPageKind",
)
CONTEXT = {
    "@vocab": CASE,
    "case": {"@id": CASE, "@prefix": True},
    "klawiter": "https://chpollin.github.io/klawiter-rescue/vocab/",
    "schema": "https://schema.org/",
    "szd": "https://gams.uni-graz.at/o:szd.ontology#",
    "prov": "http://www.w3.org/ns/prov#",
    "oa": "http://www.w3.org/ns/oa#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "k": {"@id": CURATION, "@prefix": True},
    "extractionMethod": {"@id": "k:extractionMethod", "@type": "@id"},
    "reviewStatus": {"@id": "k:reviewStatus", "@type": "@id"},
    "snapshot": {"@type": "@json"},
}


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _ref(identifier: str) -> dict:
    return {"@id": identifier}


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _text_sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _artifact(identifier: str, path: Path, digest: str | None = None) -> dict:
    sha = _sha(path)
    if digest is not None and sha != digest:
        raise ValueError(f"source fingerprint mismatch: {path.name}")
    return {
        "@id": identifier,
        "@type": "prov:Entity",
        "path": path.relative_to(ROOT).as_posix(),
        "sha256": sha,
    }


def _selection(identifier: str, text: str, start: int, end: int, exact: str) -> dict:
    if not 0 <= start < end <= len(text) or text[start:end] != exact:
        raise ValueError(f"invalid text selector for {identifier}: {start}, {end}")
    return _ref(identifier) | {
        "@type": "oa:SpecificResource",
        "oa:hasSelector": {
            "@id": identifier + "-selector",
            "@type": "oa:TextPositionSelector",
            "oa:start": start,
            "oa:end": end,
            "oa:exact": exact,
        },
    }


def _statement(
    identifier: str, subject: str, field: str, value: str | int, predicate: str
) -> dict:
    return {
        "@id": identifier,
        "@type": ["rdf:Statement", "prov:Entity"],
        "rdf:subject": _ref(subject),
        "rdf:predicate": _ref(predicate),
        "rdf:object": value,
        "field": field,
        "reviewStatus": REVIEW_STATES["not-reviewed"],
    }


def _wiki() -> tuple[list[dict], dict]:
    data = load_dataset()
    (rec,) = [entry for entry in data["entries"] if entry["sourcePageId"] == PAGE]
    meta = data["_meta"]
    dump = meta["sourceDump"]
    blob = dump["textFiles"][str(rec["sourceBlobId"])]
    body = rec["fullBibliographicEntry"]
    source = "case:wiki-revision-4392"
    if rec["revisionDates"]["lastRevisionId"] != 4392:
        raise ValueError("entry 212 changed revision")
    wiki_json = ROOT / "docs/data/klawiter.json"
    nodes = [
        _artifact("case:sql-dump", ROOT / dump["file"], dump["sha256"]),
        _artifact("case:text-blob", ROOT / blob["file"], blob["sha256"]),
        _artifact("case:wiki-projection", wiki_json),
        {
            "@id": "case:wiki-parser",
            "@type": "prov:Plan",
            "stages": [
                "01_extract",
                "02_fix_encoding",
                "03_parse_entries",
                "05_to_jsonld",
            ],
        },
        {
            "@id": "case:wiki-enrichment",
            "@type": "prov:Plan",
            "stages": ["03b_llm_enrich", "03c_normalize", "inject_provenance"],
            "snapshot": meta["llmEnrichment"],
        },
        {
            "@id": "case:wiki-review-agent",
            "@type": "prov:SoftwareAgent",
            "name": rec["review"]["reviewed_by"],
        },
        {
            "@id": "case:wiki-place-review",
            "@type": "prov:Activity",
            "prov:wasAssociatedWith": _ref("case:wiki-review-agent"),
            "prov:used": _ref("case:wiki-location"),
            "reviewStatus": REVIEW_STATES[rec["review"]["status"]],
            "snapshot": rec["review"],
        },
        {
            "@id": source,
            "@type": "prov:Entity",
            "text": body,
            "sha256": _text_sha(body),
            "prov:wasDerivedFrom": [_ref("case:sql-dump"), _ref("case:text-blob")],
            "snapshot": {key: rec[key] for key in WIKI_SOURCE}
            | {"citationEvidence": rec["fieldEvidence"]["printAddressCitations"]},
        },
        {
            "@id": WIKI,
            "@type": "case:PublicationCandidate",
            "prov:wasDerivedFrom": _ref(source),
        },
    ]
    for field, predicate in TERMS.items():
        item = _statement(f"case:wiki-{field}", WIKI, field, rec[field], predicate)
        producer = rec["_provenance"][field]
        item["extractionMethod"] = METHODS[producer]
        item["plan"] = _ref(
            "case:wiki-enrichment" if producer == "llm" else "case:wiki-parser"
        )
        item["reviewStatus"] = REVIEW_STATES[
            rec["review"]["fieldStates"].get(field, "not-reviewed")
        ]
        evidence = rec["fieldEvidence"][field]
        item["prov:wasDerivedFrom"] = [_ref(source), _ref("case:wiki-projection")]
        leads = []
        for index, ev in enumerate(evidence):
            if "textStart" in ev:
                start, end = ev["textStart"], ev["textEnd"]
                lead = _selection(
                    f"case:wiki-{field}-span-{index}", body, start, end, ev["value"]
                )
            else:
                lead = {
                    "@type": "oa:SpecificResource",
                    "sourcePart": ev["gap"],
                    "snapshot": ev,
                }
            leads.append(lead | {"oa:hasSource": _ref(source)})
        item["evidence"] = leads
        if field in rec["review"]["scope"]:
            item["review"] = _ref("case:wiki-place-review")
        nodes.append(item)
    return nodes, {
        key: meta[key]
        for key in ("sourceDump", "llmEnrichment", "version")
        if key in meta
    }


def _values(node: dict | list | str | int | None) -> Iterator[dict]:
    if isinstance(node, dict):
        if "kp:Value" in node.get("type", ()):
            yield node
        else:
            for child in node.values():
                yield from _values(child)
    elif isinstance(node, list):
        for child in node:
            yield from _values(child)


def _print(identity: str, chunk: str, tag: int, claim: dict) -> list[dict]:
    path = PRINT / "jsonld/A2" / chunk
    data = _json(path)
    native = {node["id"]: node for node in data["@graph"] if "id" in node}
    obj = native[identity]
    values = list(_values(obj))
    hashes = {value["source"]: native[value["source"]] for value in values}
    record = native[obj["entry"]]
    if claim["state"] != "proposed" or claim["evidence"]["print"] != {
        "record": record["id"],
        "sha256": record["sha256"],
    }:
        raise ValueError(f"stale, missing, or non-proposed print claim for {identity}")
    for entry in hashes.values():
        if _text_sha(entry["text"]) != entry["sha256"]:
            raise ValueError(f"print record fingerprint mismatch: {entry['id']}")
    subject = PRINT_IRI + identity
    artifact = f"case:print-chunk-{tag}"
    nodes = [
        _artifact(artifact, path),
        {
            "@id": f"case:print-witness-{tag}",
            "@type": "case:PublicationCandidate",
            "describedObject": _ref(subject),
            "prov:wasDerivedFrom": _ref(artifact),
        },
    ]
    wanted = {identity, "file/A2", obj["entry"], *hashes}
    for value in values:
        field, selector = value["field"], value["selector"]
        record_id = value["source"]
        source = PRINT_IRI + record_id
        passage = _selection(
            f"case:print-{tag}-passage-{len(nodes)}",
            native[record_id]["text"],
            selector["start"],
            selector["end"],
            selector["exact"],
        )
        wanted.add(value["rule"])
        if value.get("review"):
            raise ValueError(f"unexpected review in pilot input: {identity} {field}")
        predicate = PRINT_FIELDS.get(field)
        if predicate is None:
            continue
        normalized = (
            int(value["value"]) if field == "extent.parts[0].text" else value["value"]
        )
        item = _statement(
            f"case:print-{tag}-{len(nodes)}",
            f"case:print-witness-{tag}",
            field,
            normalized,
            predicate,
        )
        item.update(
            {
                "extractionMethod": METHODS[value["producer"]],
                "plan": _ref(PRINT_IRI + value["rule"]),
                "evidence": passage | {"oa:hasSource": _ref(source)},
                "prov:wasDerivedFrom": [_ref(source), _ref(artifact)],
                "pipeline": _ref("case:print-pipeline"),
            }
        )
        nodes.append(item)
    nodes.append(
        {
            "@context": data["@context"],
            "@id": CASE + f"print-native-{tag}",
            "@graph": [native[key] for key in sorted(wanted)],
        }
    )
    nodes.append(
        {
            "@id": f"case:claim-{tag}",
            "@type": "case:IdentityClaim",
            "proposedSubject": _ref(f"case:print-witness-{tag}"),
            "proposedObject": _ref(WIKI),
            "predicate": "samePublicationAs",
            "claimId": claim["id"],
            "reviewStatus": REVIEW_STATES[claim["state"]],
            "plan": _ref("case:concordance-plan"),
            "snapshot": claim,
        }
    )
    return nodes


def build_graph() -> dict:
    """Join the three source-bound candidates while preserving competing claims."""
    nodes, tei_meta = _wiki()
    nodes.extend(
        [
            {
                "@id": SZD_EDITION,
                "@type": "szd:Manifestation",
                "prov:wasDerivedFrom": _ref(WIKI),
            },
            {
                "@id": EDITORIAL_PLAN,
                "@type": "prov:Plan",
                "stages": ["select evidence", "record decision", "validate exports"],
            },
        ]
    )
    gate_file = PRINT / "gate/p14_gate.json"
    gate = _json(gate_file)
    if not gate["ok"]:
        raise ValueError("print gate did not pass")
    nodes += [
        _artifact(
            "case:addendum-ii-pdf", PDF, gate["checks"]["inputs"]["pdf_sha256"]["A2"]
        ),
        _artifact("case:print-gate-report", gate_file),
        {
            "@id": "case:print-verification",
            "@type": "prov:Activity",
            "prov:used": _ref("case:addendum-ii-pdf"),
            "prov:generated": _ref("case:print-gate-report"),
            "checks": {
                "@value": {key: result["ok"] for key, result in gate["checks"].items()},
                "@type": "@json",
            },
            "status": "passed",
        },
        {
            "@id": PRINT_IRI + "file/A2",
            "prov:alternateOf": _ref("case:addendum-ii-pdf"),
            "sha256": gate["checks"]["inputs"]["pdf_sha256"]["A2"],
        },
        _artifact("case:concordance", PRINT / "claims/concordance.jsonl"),
        {
            "@id": "case:print-pipeline",
            "@type": "prov:Plan",
            "stages": ["p01_extract", "p03_records", "p06_claims", "p12_jsonld"],
            "codeSha256": gate["inputs"]["code"]["sha256"],
            "prov:wasDerivedFrom": _ref("case:print-gate-report"),
        },
        {
            "@id": "case:concordance-plan",
            "@type": "prov:Plan",
            "rule": "p07.title-year-field",
            "prov:wasDerivedFrom": _ref("case:concordance"),
        },
    ]
    proposals = _load_claims({PAGE}).get(PAGE, [])
    claims = {claim["subject"]: claim for claim in proposals}
    if len(proposals) != len(CHUNKS) or claims.keys() != CHUNKS.keys():
        raise ValueError("the set of proposed print counterparts changed")
    for tag, (identity, chunk) in enumerate(CHUNKS.items(), 1):
        nodes.extend(_print(identity, chunk, tag, claims[identity]))
    nodes.append(_artifact("case:comparison-code", Path(__file__).resolve()))
    inputs = {
        node["@id"]: node["sha256"]
        for node in nodes
        if "path" in node and "sha256" in node
    }
    run = "case:assembly-" + _text_sha(json.dumps(inputs, sort_keys=True))[:16]
    nodes.extend(
        [
            {
                "@id": run,
                "@type": "prov:Activity",
                "prov:used": [_ref(key) for key in sorted(inputs)],
                "checks": [
                    "source fingerprints",
                    "exact source selectors",
                    "claim scope",
                ],
                "status": "passed",
            },
            {
                "@id": "case:dataset",
                "@type": "prov:Entity",
                "prov:wasGeneratedBy": _ref(run),
                "snapshot": tei_meta,
            },
        ]
    )
    return {"@context": CONTEXT, "@id": CASE + "dataset", "@graph": nodes}


def selected_wiki_record(nodes: dict[str, dict]) -> dict:
    """Read only Wiki statements for a Wiki-based release candidate."""
    source = nodes["case:wiki-revision-4392"]
    if source["sha256"] != _text_sha(source["text"]):
        raise ValueError("wiki text fingerprint mismatch in saved graph")
    rec = source["snapshot"] | {"@id": WIKI, "fullBibliographicEntry": source["text"]}
    rec["_provenance"] = {}
    rec["fieldEvidence"] = {"printAddressCitations": rec.pop("citationEvidence")}
    rec["review"] = {"fieldStates": {}}
    for field in TERMS:
        value = nodes[f"case:wiki-{field}"]
        rec[field] = value["rdf:object"]
        producer = METHOD_CODES[value["extractionMethod"]]
        rec["_provenance"][field] = producer
        evidence = []
        for resource in value["evidence"]:
            if resource["oa:hasSource"]["@id"] != source["@id"]:
                raise ValueError(f"unexpected source for wiki field {field}")
            if "oa:hasSelector" in resource:
                selection = resource["oa:hasSelector"]
                start, end, exact = (
                    selection["oa:start"],
                    selection["oa:end"],
                    selection["oa:exact"],
                )
                _selection(resource["@id"], source["text"], start, end, exact)
                if str(rec[field]) != exact and producer != "editor":
                    raise ValueError(f"wiki value and source disagree for {field}")
                evidence.append({"textStart": start, "textEnd": end, "value": exact})
            else:
                evidence.append(resource["snapshot"])
        rec["fieldEvidence"][field] = evidence
        rec["review"]["fieldStates"][field] = REVIEW_CODES[value["reviewStatus"]]
    return rec


def project_tei(graph: dict) -> bytes:
    """Project the saved graph through the existing SZD TEI profile."""
    nodes = {node["@id"]: node for node in graph["@graph"]}
    rec = selected_wiki_record(nodes)
    claims = []
    for tag in (1, 2):
        claim = nodes[f"case:claim-{tag}"]
        subject = nodes[claim["proposedSubject"]["@id"]]["describedObject"]["@id"]
        if claim["proposedObject"]["@id"] != WIKI:
            raise ValueError("unexpected target of a print identity claim")
        state = REVIEW_CODES[claim["reviewStatus"]]
        if state == "not-reviewed":
            raise ValueError("unexpected status of a print identity claim")
        native = {n["id"]: n for n in nodes[CASE + f"print-native-{tag}"]["@graph"]}
        record = native[native[subject.removeprefix(PRINT_IRI)]["entry"]]
        if _text_sha(record["text"]) != record["sha256"]:
            raise ValueError(f"print record fingerprint mismatch: {record['id']}")
        claims.append(
            {
                "id": claim["claimId"],
                "state": state,
                "reviewed": "editorialReview" in claim,
                "subject": subject,
                "evidence": {
                    "print": {"record": record["id"], "sha256": record["sha256"]}
                },
            }
        )
    decisions = [
        node
        for node in graph["@graph"]
        if "case:ReviewDecision" in node.get("@type", ())
    ]
    metadata = nodes["case:dataset"]["snapshot"] | {"reviewedCase": bool(decisions)}
    doc = render_records([rec], metadata, {PAGE: claims}, lambda _: [])
    edition_ids = [
        element.get("{http://www.w3.org/XML/1998/namespace}id")
        for element in doc.iter(_t("biblStruct"))
    ]
    if edition_ids != [SZD_EDITION.split("#", 1)[1]]:
        raise ValueError("TEI edition identifier differs from the SZD RDF identifier")
    if decisions:
        header = doc.find(_t("teiHeader"))
        revision = _el(header, "revisionDesc")
        for decision in reversed(decisions):
            change = decision["snapshot"]
            before, after = change["previous"], change["value"]
            message = f"{change['reviewer']}: {change['action']} ({before} → {after})."
            if change["reason"]:
                message += " " + change["reason"]
            _el(
                revision,
                "change",
                message,
                when=change["at"],
                n=change["target"],
                xml_id="review-" + str(change["revision"]),
            )
        _indent(doc)
    return serialize(doc)


def validate_graph(graph: dict) -> Dataset:
    """Check the case contract over the assembled dataset, including named evidence."""
    rdf = Dataset(default_union=True)
    rdf.parse(data=json.dumps(graph), format="json-ld")
    shapes = Graph().parse(SHAPES, format="turtle")
    union = Graph()
    for triple in rdf.triples((None, None, None)):
        union.add(triple)
    conforms, _, report = validate(union, shacl_graph=shapes)
    if not conforms:
        raise ValueError(f"Entry 212 violates its SHACL contract:\n{report}")
    return rdf


def _verify(rdf: Dataset, tei: bytes) -> None:
    for identifier in CHUNKS:
        if (URIRef(PRINT_IRI + identifier), None, None) not in rdf:
            raise ValueError(f"RDF parse lost print object {identifier}")
    query = """
        PREFIX schema: <https://schema.org/>
        PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
        SELECT ?subject ?value WHERE {
            ?statement a rdf:Statement ;
                rdf:subject ?subject ;
                rdf:predicate schema:numberOfPages ;
                rdf:object ?value .
        }
    """
    extent = list(rdf.query(query))
    if len({str(row.subject) for row in extent}) != 3 or any(
        row.value.toPython() != 248 for row in extent
    ):
        raise ValueError("RDF lost one of the three source-bound extents")
    tree = etree.fromstring(tei)
    for schema in (
        ROOT / "docs/schema/klawiter-tei.rng",
        ROOT / "data/cache/tei_all-4.12.0.rng",
    ):
        etree.RelaxNG(etree.parse(str(schema))).assertValid(tree)
    ns = {"t": "http://www.tei-c.org/ns/1.0"}
    if tree.xpath("//t:measure[@unit='page']/@quantity", namespaces=ns) != ["248"]:
        raise ValueError("TEI lost the wiki extent")
    if tree.xpath("//t:relation[@name='samePublicationAs']/@ana", namespaces=ns) != [
        "#proposed",
        "#proposed",
    ]:
        raise ValueError("TEI lost the proposed print relations")
    if len(tree.xpath("//t:bibl[@type='printEntry']", namespaces=ns)) != len(CHUNKS):
        raise ValueError("TEI lost a print source")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    temp = OUT / "entry-212.tmp.jsonld"
    graph = OUT / "entry-212.jsonld"
    data = build_graph()
    rdf = validate_graph(data)
    tei = project_tei(data)
    _verify(rdf, tei)
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    xml = OUT / "entry-212.xml"
    xml_temp = xml.with_suffix(".tmp")
    xml_temp.write_bytes(tei)
    temp.replace(graph)
    xml_temp.replace(xml)
    print(f"OK JSON-LD and validated TEI: {OUT}")


if __name__ == "__main__":
    main()
