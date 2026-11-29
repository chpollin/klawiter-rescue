"""The explorer must count distinct pages and resolve the actual pilot evidence."""

import hashlib

import pytest
import rdf_explorer as explorer


def test_local_explorer_snapshot():
    if not (explorer.case.PRINT / "claims/concordance.jsonl").is_file():
        pytest.skip("The rights-restricted print inputs are available only locally")
    model, inventory, turtle = explorer.snapshot_data()
    assert hashlib.sha256(turtle).hexdigest() == model["caseHash"]
    pages = [p for p in model["pages"] if p["kind"] == "edition-page"]
    assert len(pages) == len({p["iri"] for p in pages})
    assert 0 < sum("Übersetzer" in p["values"] for p in pages) < len(pages)
    page = next(p for p in pages if p["id"] == 529)
    assert page["values"]["Übersetzer"]
    assert model["aliases"]["wiki"][page["iri"]] in {
        w["iri"] for w in model["witnesses"]
    }
    assert len(model["witnesses"]) == 2
    for witness in model["witnesses"]:
        assert witness["passage"] in witness["text"]
        assert "Uno Liivaku" in witness["passage"]
    assert model["status"] == "proposed"

    flat_credit = page["profiles"]["Übersetzer"]
    assert flat_credit["labels"] == ["Uno Liivaku"]
    assert flat_credit["method"] == "regex" and flat_credit["source"] == "passage"
    publisher = page["profiles"]["Verlag"]
    assert publisher["method"] == "llm" and publisher["source"] == "passage"
    assert page["profiles"]["Sprache"]["source"] == "category-markup"
    indexed_pairs = [
        (int(page_id), index)
        for page_id, indices in model["printGroupsByPage"].items()
        for index in indices
    ]
    expected_pairs = {
        (claim["page"], index)
        for index, group in enumerate(inventory["groups"])
        for claim in group["claims"]
    }
    assert sorted(indexed_pairs) == sorted(expected_pairs)
    assert model["printGroupsByPage"][529]
    groups = {r["id"]: r for r in inventory["groups"]}
    assert groups["A2/F/p369l28#1"]["targets"] == 1
    amok = groups["I/A/1#1"]
    assert amok["targets"] == len({c["target"] for c in amok["claims"]})
    assert amok["targets"] > 1 and all(c["line"] for c in amok["claims"])
    assert any(r["targets"] == 0 for r in groups.values())

    overview = explorer.overview_data(model, inventory)
    assert sum(overview["printCounts"].values()) == len(groups)
    assert sum(row["total"] for row in overview["scopes"]["all"].values()) == len(
        model["pages"]
    )
    for scope, multiple in (("one", False), ("many", True)):
        target_ids = {
            claim["page"]
            for row in groups.values()
            if row["targets"] and (row["targets"] > 1) == multiple
            for claim in row["claims"]
        }
        assert sum(row["total"] for row in overview["scopes"][scope].values()) == sum(
            p["id"] in target_ids for p in model["pages"]
        )
    for scope in overview["scopes"].values():
        for section in scope.values():
            assert sum(section["combinations"].values()) == section["total"]
            for index, field in enumerate(overview["fields"]):
                measured = sum(
                    pages
                    for mask, pages in section["combinations"].items()
                    if mask & (1 << index)
                )
                assert measured == sum(
                    sum(evidence.values())
                    for evidence in section["fields"].get(field, {}).values()
                )
    for kind, section in overview["scopes"]["all"].items():
        none, one, many, both = section["printReach"]
        assert none + one + many + both == section["total"]
        assert one + both == overview["scopes"]["one"].get(kind, {}).get("total", 0)
        assert many + both == overview["scopes"]["many"].get(kind, {}).get("total", 0)
    publisher_breakdown = overview["scopes"]["all"]["edition-page"]["fields"]["Verlag"]
    assert sum(sum(counts.values()) for counts in publisher_breakdown.values()) == sum(
        "Verlag" in p["values"] for p in pages
    )
