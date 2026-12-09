"""Exercise the conflict against the locally available print and Wiki exports."""

import pytest
from pyshacl import validate
from rdflib import DCTERMS, RDF, XSD, Graph, Literal
from rdflib.compare import isomorphic

from pipeline.curation_case_529 import SHAPES
from pipeline.print_volumes.curation_amok import (
    CUR,
    DATA,
    EDITION,
    PRINT,
    SCHEMA,
    WIKI,
    build_graph,
)


@pytest.mark.skipif(
    not (PRINT / "claims/concordance.jsonl").exists(),
    reason="local print export required",
)
def test_amok_keeps_competing_editions_and_the_actual_match_line() -> None:
    graph = build_graph()
    assert isomorphic(
        graph, Graph().parse(data=graph.serialize(format="turtle"), format="turtle")
    )
    conforms, _, report = validate(
        graph,
        shacl_graph=Graph().parse(SHAPES),
        use_shapes=[str(CUR.ProposalShape), str(CUR.WitnessShape)],
    )
    assert conforms, report
    assert not list(graph.triples((None, CUR.samePublicationAs, None)))
    targets = set(graph.objects(WIKI, SCHEMA.about))
    assert targets == {DATA["edition-wiki-3-1950-a"], DATA["edition-wiki-3-1956-a"]}
    proposals = set(graph.subjects(RDF.subject, EDITION))
    assert len(proposals) == 2
    for proposal in proposals:
        target = graph.value(proposal, RDF.object)
        assert target in targets
        assert graph.value(proposal, CUR.reviewStatus) == Literal("proposed")
        assert graph.value(proposal, RDF.predicate) == CUR.samePublicationAs
        passage = graph.value(proposal, DCTERMS.source)
        assert "1956" in str(graph.value(passage, RDF.value))
    assert graph.value(DATA["edition-wiki-3-1950-a"], DCTERMS.issued) == Literal(
        "1950", datatype=XSD.gYear
    )
