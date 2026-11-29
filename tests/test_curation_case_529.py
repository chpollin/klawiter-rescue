"""Exercise the source-bound local graph on both actual witness exports."""

import curation_case_529 as pilot
import pytest
from rdflib import DCTERMS, PROV, RDF, SKOS, Graph, Literal
from rdflib.compare import isomorphic


def test_529_witnesses_and_proposal() -> None:
    if not (pilot.PRINT / "jsonld/A2/F-3.jsonld").is_file():
        pytest.skip("The rights-restricted print export is local")
    graph, aliases = pilot.build_graph()
    pilot.validate_graph(graph)
    proposal = pilot.DATA["proposal-dab1f43981ee0dba"]
    print_witness = pilot.DATA["print-A2-F-p369l28-1"]
    wiki_witness = pilot.DATA["wiki-529"]
    print_edition = graph.value(print_witness, pilot.SCHEMA.about)
    wiki_edition = graph.value(wiki_witness, pilot.SCHEMA.about)
    assert set(graph.objects(proposal, PROV.wasDerivedFrom)) == {
        wiki_witness,
        print_witness,
    }
    assert graph.value(proposal, RDF.subject) == print_edition
    assert graph.value(proposal, RDF.object) == wiki_edition
    assert set(graph.objects(proposal, pilot.CUR.matchedField)) == {
        DCTERMS.title,
        DCTERMS.issued,
        DCTERMS.extent,
        pilot.SCHEMA.location,
        pilot.SCHEMA.publisher,
        pilot.SCHEMA.translator,
    }
    assert (wiki_witness, DCTERMS.identifier, Literal("529")) not in graph
    category = graph.value(wiki_witness, pilot.SCHEMA.keywords)
    assert (
        category,
        SKOS.prefLabel,
        Literal("Fiction / Volumes (Estonian)", lang="en"),
    ) in graph
    assert graph.value(print_witness, DCTERMS.description) == Literal(
        pilot._print()[-1]
    )
    assert aliases["proposals"]["claim:dab1f43981ee0dba"] == str(proposal)
    for syntax in ("turtle", "json-ld"):
        assert isomorphic(
            graph, Graph().parse(data=graph.serialize(format=syntax), format=syntax)
        )

    graph.add((print_edition, pilot.CUR.samePublicationAs, wiki_edition))
    with pytest.raises(ValueError, match="open proposal cannot assert the relation"):
        pilot.validate_graph(graph)
