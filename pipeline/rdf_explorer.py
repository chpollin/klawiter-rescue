"""Serve the local RDF explorer. Run with uv run python pipeline/rdf_explorer.py."""

import argparse
import functools
import hashlib
import importlib
import importlib.util
import json
import shutil
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import mkdtemp

import curation_case_529 as case
from rdf_explorer_cells import build_cells
from rdf_explorer_comparison import comparison_data
from rdf_explorer_evidence import field_profiles, merge_inventory
from rdflib import DCTERMS, PROV, RDF, Graph

PAGE_MODULES = ("rdf_explorer_network", "rdf_explorer_fields", "rdf_explorer_works")
FIELDS = {
    "Jahr": case.SCHEMA.datePublished,
    "Sprache": case.SCHEMA.inLanguage,
    "Verlag": case.SCHEMA.publisher,
    "Übersetzer": case.SCHEMA.translator,
    "Ort": case.SCHEMA.locationCreated,
    "Seitenzahl": case.SCHEMA.numberOfPages,
}


def evidence(graph):
    witnesses = []
    xml = case.ROOT / "data/output/tei/klawiter-all.xml"
    for witness in sorted(graph.subjects(RDF.type, DCTERMS.BibliographicResource)):
        edition = graph.value(witness, case.SCHEMA.about, any=False)
        expression = graph.value(None, case.LRM.R3, edition, any=False)
        person = graph.value(expression, case.SCHEMA.translator, any=False)
        statement = next(
            s
            for s in graph.subjects(RDF.subject, expression)
            if (s, RDF.predicate, case.SCHEMA.translator) in graph
            and (s, RDF.object, person) in graph
        )
        source = graph.value(statement, DCTERMS.source, any=False)
        selector = graph.value(source, case.OA.hasSelector)
        if selector:
            record = graph.value(source, case.OA.hasSource)
            record_id = str(graph.value(record, DCTERMS.identifier))
            text = case._print()[0]["text"]
            start = int(graph.value(selector, case.OA.start))
            end = int(graph.value(selector, case.OA.end))
            label = (
                f"Addendum II, PDF-Seite {graph.value(record, case.KP.pdfPage)}, "
                f"ab Zeile {graph.value(record, case.KP.line)} / {record_id} / Zeichen {start}–{end} (Ende exklusiv)"
            )
            ref = str(record)
            passage = text[start:end]
        else:
            anchor = str(graph.value(source, DCTERMS.identifier))
            segment = case._xml_node(xml, anchor.split("#")[1])
            passage = "".join(segment.itertext()).strip()
            text = "".join(segment.getparent().itertext()).strip()
            label = f"Wiki / {anchor} / {graph.value(source, DCTERMS.isPartOf)}"
            ref = anchor

        def triple(s, p, o):
            return " ".join(t.n3(graph.namespace_manager) for t in (s, p, o)) + " ."

        triples = [
            triple(witness, case.SCHEMA.about, edition),
            triple(expression, case.LRM.R3, edition),
            triple(expression, case.SCHEMA.translator, person),
            triple(person, case.SCHEMA.name, graph.value(person, case.SCHEMA.name)),
            triple(statement, RDF.subject, expression),
            triple(statement, RDF.predicate, case.SCHEMA.translator),
            triple(statement, RDF.object, person),
            triple(statement, DCTERMS.source, source),
        ]
        assert passage and passage in text
        witnesses.append(
            dict(
                label=label,
                iri=str(witness),
                subject=str(expression),
                ref=ref,
                passage=passage,
                text=text,
                triples="\n".join(triples),
            )
        )
    return witnesses


def snapshot_data(projection_raw: bytes | None = None):
    path = case.ROOT / "data/output/klawiter.jsonld"
    raw = path.read_bytes()
    flat = Graph().parse(data=raw, format="json-ld", publicID=path.as_uri())
    if projection_raw is None:
        projection_raw = (case.ROOT / "docs/data/klawiter.json").read_bytes()
    projection = {
        row["sourcePageId"]: row for row in json.loads(projection_raw)["entries"]
    }
    pages = []
    for page, kind in flat.subject_objects(case.LEGACY.wikiPageKind):
        number = int(flat.value(page, case.LEGACY.sourcePageId, any=False))
        values = {}
        for label, prop in FIELDS.items():
            terms = sorted(flat.objects(page, prop))
            if terms:
                values[label] = [t.n3() for t in terms]
        pages.append(
            dict(
                id=number,
                iri=str(page),
                title=str(flat.value(page, case.SCHEMA.name) or page),
                kind=str(kind),
                values=values,
                profiles=field_profiles(page, flat, projection.get(number, {}), FIELDS),
            )
        )
    pages.sort(key=lambda p: p["id"])
    assert len({p["id"] for p in pages}) == len(pages)
    graph, aliases = case.build_graph()
    case.validate_graph(graph)
    witnesses = evidence(graph)
    proposal = next(graph.subjects(case.CUR.reviewStatus, None))
    rule = next(graph.objects(None, PROV.hadPlan))
    print_record, _, _, print_fields, _, _ = case._print()
    claim = case._claim(print_record, case._wiki()[1], print_fields)
    namespace = str(case.LEGACY)
    concordance = merge_inventory()
    print_groups_by_page = {}
    for index, group in enumerate(concordance["groups"]):
        for page_id in {claim["page"] for claim in group["claims"]}:
            print_groups_by_page.setdefault(page_id, []).append(index)
    model = dict(
        pages=pages,
        printGroupsByPage=print_groups_by_page,
        editionCounts=json.loads(
            (case.ROOT / "data/output/editions/manifest.json").read_bytes()
        )["counts"],
        projectionHash=hashlib.sha256(projection_raw).hexdigest(),
        fields={k: str(v) for k, v in FIELDS.items()},
        flatHash=hashlib.sha256(raw).hexdigest(),
        kindProperty=namespace + "wikiPageKind",
        aliases=aliases,
        witnesses=witnesses,
        proposal=str(proposal),
        comparedTokens=claim["evidence"]["second_field_values"],
        status=str(graph.value(proposal, case.CUR.reviewStatus)),
        predicate=str(graph.value(proposal, RDF.predicate)),
        rule=str(graph.value(rule, DCTERMS.identifier)),
        matched=sorted(str(v) for v in graph.objects(proposal, case.CUR.matchedField)),
    )
    turtle = graph.serialize(format="turtle", encoding="utf-8")
    model["caseHash"] = hashlib.sha256(turtle).hexdigest()
    return model, concordance, turtle


def overview_data(model, concordance):
    """Aggregate distinct Wiki pages and print objects in their own units."""
    categories = ("zero", "one", "many")
    counts = dict.fromkeys(categories, 0)
    targets = {key: set() for key in categories}
    for group in concordance["groups"]:
        key = categories[min(group["targets"], 2)]
        counts[key] += 1
        if key != "zero":
            targets[key].update(claim["page"] for claim in group["claims"])
    scopes = {}
    for key in ("all", "one", "many"):
        sections = {}
        for page in model["pages"]:
            if key != "all" and page["id"] not in targets[key]:
                continue
            section = sections.setdefault(
                page["kind"], {"total": 0, "fields": {}, "combinations": {}}
            )
            section["total"] += 1
            if key == "all":
                reach = (page["id"] in targets["one"]) + 2 * (
                    page["id"] in targets["many"]
                )
                coverage = section.setdefault("printReach", [0, 0, 0, 0])
                coverage[reach] += 1
            mask = sum(
                1 << index
                for index, field in enumerate(model["fields"])
                if field in page["values"]
            )
            combinations = section["combinations"]
            combinations[mask] = combinations.get(mask, 0) + 1
            for field in page["values"]:
                values = section["fields"].setdefault(field, {})
                profile = page["profiles"][field]
                methods = values.setdefault(profile["method"], {})
                source = profile["source"]
                methods[source] = methods.get(source, 0) + 1
        scopes[key] = sections
    return {
        "fields": list(model["fields"]),
        "printCounts": counts,
        "scopes": scopes,
    }


def build():
    projection_raw = (case.ROOT / "docs/data/klawiter.json").read_bytes()
    model, concordance, turtle = snapshot_data(projection_raw)
    comparison = comparison_data(projection_raw, case.PRINT)
    parent = case.PRINT / "rdf-explorer"
    parent.mkdir(exist_ok=True)
    output = Path(mkdtemp(prefix="run-", dir=parent))
    for asset in Path(__file__).with_name("rdf_explorer_ui").iterdir():
        if asset.is_file():
            shutil.copyfile(asset, output / asset.name)
    (output / "concordance.json").write_text(
        json.dumps(concordance, ensure_ascii=False), encoding="utf8"
    )
    (output / "overview.json").write_text(
        json.dumps(overview_data(model, concordance), ensure_ascii=False),
        encoding="utf8",
    )
    (output / "comparison.json").write_text(
        json.dumps(comparison, ensure_ascii=False), encoding="utf8"
    )
    projection = {
        row["sourcePageId"]: row for row in json.loads(projection_raw)["entries"]
    }
    build_cells(model, concordance, projection, output)
    # Each further page owns one module with a build function of this signature.
    for name in PAGE_MODULES:
        if importlib.util.find_spec(name):
            importlib.import_module(name).build(model, concordance, projection, output)
    (output / "case-529.ttl").write_bytes(turtle)
    (output / "explorer.json").write_text(
        json.dumps(model, ensure_ascii=False), encoding="utf8"
    )
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8774)
    args = parser.parse_args()
    folder = build()
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(folder))
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"http://127.0.0.1:{args.port}/  {folder}", flush=True)
        server.serve_forever()
