"""The works page must draw every publication once and keep print proposals apart."""

import json

import pytest
import rdf_explorer_works as works
from rdf_explorer_evidence import merge_inventory


def test_works_counting_contract(tmp_path):
    if not (works.case.PRINT / "claims/concordance.jsonl").is_file():
        pytest.skip("The rights-restricted print inputs are available only locally")
    raw = (works.case.ROOT / "docs/data/klawiter.json").read_bytes()
    projection = {row["sourcePageId"]: row for row in json.loads(raw)["entries"]}
    concordance = merge_inventory()
    data = works.build({}, concordance, projection, tmp_path)
    assert json.loads((tmp_path / "works.json").read_bytes()) == json.loads(
        json.dumps(data)
    )

    files = sorted((works.case.ROOT / "docs/data/publications").glob("*.json"))
    expected = {}
    for path in files:
        layer = json.loads(path.read_bytes())
        expected[int(layer["sourcePageId"])] = [p["id"] for p in layer["publications"]]
    assert {p["id"] for p in data["pages"]} == set(expected)
    drawn = [p["id"] for d in data["detail"].values() for p in d["pubs"]]
    assert len(drawn) == len(set(drawn)) == sum(map(len, expected.values()))
    for page in data["pages"]:
        assert [p["id"] for p in data["detail"][page["id"]]["pubs"]] == expected[
            page["id"]
        ]
        assert page["pubs"] == len(expected[page["id"]])
    counts = [p["pubs"] for p in data["pages"]]
    assert counts == sorted(counts, reverse=True)

    # Every proposal on a publication or a page is in the inventory, once.
    proposals = {
        (c["target"], group["id"])
        for group in concordance["groups"]
        for c in group["claims"]
    }
    for page_id, detail in data["detail"].items():
        for pub in detail["pubs"]:
            assert len(pub["print"]) == len(set(pub["print"]))
            assert all((pub["id"], key) in proposals for key in pub["print"])
        for key in detail["pagePrint"]:
            assert (f"klawiter:entry/{page_id}", key) in proposals

    amok = {p["year"]: p for p in data["detail"][3]["pubs"]}
    assert sorted(amok) == [1922, 1931, 1946, 1950, 1956]
    assert "I/A/1#1" in amok[1950]["print"] and "I/A/1#1" in amok[1956]["print"]
    shared = data["print"]["I/A/1#1"]
    assert shared["volume"] == "I" and shared["address"] == "A 1"
    assert {c["target"] for c in shared["claims"]} == {
        "klawiter:publication/3-1950-a",
        "klawiter:publication/3-1956-a",
    }
    assert all(c["status"] == "proposed" for c in shared["claims"])

    hub = next(p for p in data["pages"] if p["id"] == 54)
    assert hub["kind"] == "work-hub" and hub["last"] - hub["first"] >= 30
    assert data["detail"][54]["statements"]
