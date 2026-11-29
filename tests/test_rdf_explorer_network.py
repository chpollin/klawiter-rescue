"""The proposal network must partition print objects, targets and components."""

import json

import pytest
import rdf_explorer as explorer
import rdf_explorer_network as network


def test_network_partitions_every_unit(tmp_path):
    if not (explorer.case.PRINT / "claims/concordance.jsonl").is_file():
        pytest.skip("The rights-restricted print inputs are available only locally")
    model, concordance, _ = explorer.snapshot_data()
    network.build(model, concordance, {}, tmp_path)
    data = json.loads((tmp_path / "network.json").read_bytes())

    proposed = {g["id"] for g in concordance["groups"] if g["claims"]}
    targets = {c["target"] for g in concordance["groups"] for c in g["claims"]}
    assert data["inventory"] == len(concordance["groups"])
    assert set(data["print"]["id"]) == proposed
    assert set(data["targets"]["iri"]) == targets

    # Each node stands in exactly one component.
    seen_print = [i for c in data["components"] for i in c["print"]]
    seen_targets = [i for c in data["components"] for i in c["targets"]]
    assert sorted(seen_print) == list(range(len(proposed)))
    assert sorted(seen_targets) == list(range(len(targets)))

    # The classes partition each unit, and the units are never added together.
    totals = dict(
        components=len(data["components"]),
        print=len(proposed),
        targets=len(targets),
    )
    for unit, by_state in data["counts"].items():
        assert sum(sum(row.values()) for row in by_state.values()) == totals[unit]
    for component in data["components"]:
        n_print, n_targets = len(component["print"]), len(component["targets"])
        assert component["shape"] == network._shape(n_print, n_targets)
        if component["state"] in ("publication", "page"):
            assert n_targets == 1
        if component["state"] != "pages":
            assert component["competing"] == (component["state"] == "competing")

    # Every proposal pair is an edge inside one component.
    component_of = {
        i: index for index, c in enumerate(data["components"]) for i in c["print"]
    }
    target_component = {
        i: index for index, c in enumerate(data["components"]) for i in c["targets"]
    }
    pairs = {(g["id"], c["target"]) for g in concordance["groups"] for c in g["claims"]}
    assert len(data["edges"]) == len(pairs)
    for p, t, evidence in data["edges"]:
        assert component_of[p] == target_component[t]
        assert evidence

    # The primary page of a print object is one of its target pages and the page
    # with most print objects of its component among them, so the parts of a
    # component by primary page add up to its print objects.
    pages_of = {}
    for p, t, _ in data["edges"]:
        pages_of.setdefault(p, set()).add(data["targets"]["page"][t])
    for component in data["components"]:
        size = {}
        for p in component["print"]:
            for page in pages_of[p]:
                size[page] = size.get(page, 0) + 1
        for p in component["print"]:
            primary = data["print"]["page"][p]
            assert primary in pages_of[p]
            assert size[primary] == max(size[page] for page in pages_of[p])
    assert len(data["print"]["page"]) == len(proposed)

    # Amok: one print object proposed for two of the five publications of page 3.
    amok_print = data["print"]["id"].index("I/A/1#1")
    amok = data["components"][component_of[amok_print]]
    iris = {data["targets"]["iri"][i] for i in amok["targets"]}
    assert {
        "klawiter:publication/3-1950-a",
        "klawiter:publication/3-1956-a",
    } <= iris
    assert amok["state"] == "competing" and amok["competing"]
    assert amok["pages"] == [3]
    assert len(data["pages"]["3"]["publications"]) == 5
