"""Check the entry-212 review journal boundary with self-contained inputs."""

import json

import curation_case_212 as case
import pytest
import review_case_212 as pilot
from rdflib import URIRef

TARGET = "case:wiki-pageCount"


def test_review_preserves_base_and_only_commits_valid_current_decisions(
    tmp_path, monkeypatch
):
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"source fingerprint fixture")
    base = tmp_path / "base.jsonld"
    base.write_text(
        json.dumps(
            {
                "@graph": [
                    {"@id": "case:addendum-ii-pdf", "sha256": pilot._sha(pdf)},
                    {
                        "@id": TARGET,
                        "@type": ["rdf:Statement"],
                        "rdf:object": 248,
                        "reviewStatus": case.REVIEW_STATES["not-reviewed"],
                        "extractionMethod": case.METHODS["regex"],
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(pilot, "BASE_GRAPH", base)
    monkeypatch.setattr(pilot, "PDF", pdf)
    journal = tmp_path / "review.sqlite3"
    review = pilot.Review(journal)
    original = base.read_bytes()
    body = pilot.DecisionIn(
        base=review.digest,
        revision=0,
        target=TARGET,
        reviewer="Fixture",
        action="correct",
        value="249",
        reason="Test fixture",
    )

    def fail_validation(graph):
        raise ValueError("invalid export")

    monkeypatch.setattr(pilot, "_validate", fail_validation)
    with pytest.raises(ValueError, match="invalid export"):
        review.save(body)
    assert review.state()["revision"] == 0

    monkeypatch.setattr(pilot, "_validate", lambda graph: None)
    review.save(body)
    with pytest.raises(pilot.Conflict):
        review.save(body)
    reopened = pilot.Review(journal)
    state = reopened.save(body.model_copy(update={"revision": 1, "value": "250"}))
    nodes = {node["@id"]: node for node in state["graph"]["@graph"]}
    assert nodes[TARGET]["rdf:object"] == 250
    assert nodes[TARGET + "-original"]["rdf:object"] == 248
    assert nodes["case:review-2"]["snapshot"]["previous"] == 249
    assert base.read_bytes() == original


def _case_graph() -> dict:
    source = {"@id": "case:wiki-revision-4392"}
    statement = case._statement(
        TARGET, case.WIKI, "pageCount", 248, "schema:numberOfPages"
    )
    statement.update(
        {
            "extractionMethod": case.METHODS["regex"],
            "plan": {"@id": "case:wiki-parser"},
            "evidence": [
                case._selection("case:extent-evidence", "248p.", 0, 3, "248")
                | {"oa:hasSource": source}
            ],
        }
    )
    claims = [
        {
            "@id": f"case:claim-{tag}",
            "@type": "case:IdentityClaim",
            "proposedSubject": {"@id": f"case:print-witness-{tag}"},
            "proposedObject": {"@id": case.WIKI},
            "predicate": "samePublicationAs",
            "reviewStatus": case.REVIEW_STATES["proposed"],
            "plan": {"@id": "case:wiki-parser"},
        }
        for tag in (1, 2)
    ]
    return {
        "@context": case.CONTEXT,
        "@id": case.CASE + "dataset",
        "@graph": [
            statement,
            source | {"@type": "prov:Entity"},
            {"@id": "case:wiki-parser", "@type": "prov:Plan"},
            {"@id": case.EDITORIAL_PLAN, "@type": "prov:Plan"},
            {
                "@id": case.SZD_EDITION,
                "@type": "szd:Manifestation",
                "prov:wasDerivedFrom": {"@id": case.WIKI},
            },
            *(
                {"@id": identifier, "@type": "case:PublicationCandidate"}
                for identifier in (
                    case.WIKI,
                    "case:print-witness-1",
                    "case:print-witness-2",
                )
            ),
            *claims,
        ],
    }


def test_case_shacl_accepts_rdf_iris_and_keeps_viewer_labels_separate() -> None:
    graph = _case_graph()
    rdf = case.validate_graph(graph)
    assert (
        URIRef(case.CASE + "wiki-pageCount"),
        URIRef(case.CURATION + "extractionMethod"),
        URIRef(case.CURATION + "RegexExtraction"),
    ) in rdf
    view = pilot._viewer_state({"graph": graph})
    assert view["graph"]["@graph"][0]["status"] == "not-reviewed"
    assert "status" not in graph["@graph"][0]


@pytest.mark.parametrize(
    "field,value",
    [
        ("extractionMethod", "k:UnknownMethod"),
        ("extractionMethod", {"@value": "regex"}),
        ("reviewStatus", "k:Rejected"),
        ("reviewStatus", {"@value": "not-reviewed"}),
        ("evidence", []),
        ("plan", {"@id": "case:nonexistent-plan"}),
    ],
)
def test_case_shacl_rejects_invalid_reading(field: str, value: object) -> None:
    graph = _case_graph()
    graph["@graph"][0][field] = value
    with pytest.raises(ValueError, match="SHACL contract"):
        case.validate_graph(graph)


def test_case_shacl_rejects_edition_without_its_wiki_candidate() -> None:
    graph = _case_graph()
    graph["@graph"] = [
        node for node in graph["@graph"] if node["@id"] != case.SZD_EDITION
    ]
    with pytest.raises(ValueError, match="SHACL contract"):
        case.validate_graph(graph)


def test_case_shacl_checks_review_activity_and_original() -> None:
    graph = _case_graph()
    decision = {
        "revision": 1,
        "target": TARGET,
        "reviewer": "Fixture reviewer",
        "action": "correct",
        "status": "confirmed",
        "at": "2026-11-29T10:00:00+00:00",
        "previous": 248,
        "value": 249,
        "reason": "Test fixture",
    }
    projected = pilot._project_graph(json.dumps(graph).encode(), [decision])
    case.validate_graph(projected)
    original = next(n for n in projected["@graph"] if n["@id"] == TARGET + "-original")
    assert original["extractionMethod"] == case.METHODS["regex"]
    assert projected["@graph"][0]["extractionMethod"] == case.METHODS["editor"]
    assert projected["@graph"][0]["plan"]["@id"] == case.EDITORIAL_PLAN
    review = next(n for n in projected["@graph"] if n["@id"] == "case:review-1")
    del review["prov:wasAssociatedWith"]
    with pytest.raises(ValueError, match="SHACL contract"):
        case.validate_graph(projected)
