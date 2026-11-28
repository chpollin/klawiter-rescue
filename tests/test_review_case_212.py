"""Check the entry-212 review journal boundary with self-contained inputs."""

import json

import pytest
import review_case_212 as pilot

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
                        "status": "not-reviewed",
                        "producer": "regex",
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
