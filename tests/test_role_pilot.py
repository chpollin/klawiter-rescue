"""Exercise the role projection and its source constraints with the Wiki data."""

from pathlib import Path

import pytest
import role_pilot as pilot
from lxml import etree
from rdflib import DCTERMS, Graph, URIRef


def test_role_pilot_projects_pinned_tei_and_rejects_wrong_scope(tmp_path: Path) -> None:
    run = pilot.build(tmp_path)
    replay = pilot.build(tmp_path)
    for name in ("roles.xml", "roles.ttl"):
        assert (run / name).read_bytes() == (replay / name).read_bytes()
    graph = Graph().parse(run / "roles.ttl", format="turtle")
    base = (run / "roles.xml").as_uri()
    doc = etree.parse(run / "roles.xml")
    xml_ids = {
        node.get(pilot.XML_ID): node for node in doc.iter() if node.get(pilot.XML_ID)
    }
    assignments = list(graph.subject_objects(pilot.BF.contribution))
    assert len(assignments) == 17
    for target, credit in assignments:
        statement = xml_ids[credit.split("#")[1]]
        assert statement.getparent().get(pilot.XML_ID) == target.split("#")[1]
        source = graph.value(credit, DCTERMS.source)
        assert source == URIRef(base + statement.get("source"))
        assert xml_ids[source.split("#")[1]].text
    first_cover = URIRef(f"{base}#credit-edition-11-1910-cov-weiss")
    revised_cover = URIRef(f"{base}#credit-edition-11-1913-cov-weiss")
    assert graph.value(first_cover, pilot.BF.agent) == graph.value(
        revised_cover, pilot.BF.agent
    )
    assert graph.value(first_cover, DCTERMS.source) != graph.value(
        revised_cover, DCTERMS.source
    )
    production = URIRef(f"{base}#production-2035")
    adaptation = URIRef(f"{base}#text-2035")
    director = URIRef(f"{base}#credit-production-2035-sgd-wieler")
    graph.remove((production, pilot.BF.contribution, director))
    graph.add((adaptation, pilot.BF.contribution, director))
    with pytest.raises(ValueError, match="RDF violates"):
        pilot._validate_rdf(graph, pilot.SHAPES)


def test_changed_credit_passage_fails_the_wiki_anchor() -> None:
    selection = pilot._json(pilot.SELECTION)
    rows = {
        row["sourcePageId"]: row
        for row in pilot._json(pilot.DATASET)["entries"]
        if str(row["sourcePageId"]) in selection["revisions"]
    }
    rows[11]["fullBibliographicEntry"] = rows[11]["fullBibliographicEntry"].replace(
        "Cover design by E. R. Weiß.", "Cover design by A. B. Weiß.", 1
    )
    with pytest.raises(ValueError, match="Wiki anchor for edition-11-1910/cov"):
        pilot._render_tei(selection, rows, pilot._json(pilot.REGISTER))
