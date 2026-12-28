"""The explorer must count distinct pages and resolve the actual pilot evidence."""

import hashlib
import json

import pytest
import rdf_explorer as explorer
from rdf_explorer_cells import build_cells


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
    assert publisher["method"] == "regex" and publisher["source"] == "passage"
    filled = next(p for p in pages if p["id"] == 1167)["profiles"]["Ort"]
    assert filled["method"] == "llm" and filled["source"] == "passage"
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


def test_book_comparison_reconciles_date_and_pattern_counts(frontend_data):
    records = explorer.case.PRINT / "records"
    if not (records / "entries-I.jsonl").is_file():
        pytest.skip("The rights-restricted print records are available only locally")

    data = explorer.comparison_data(
        json.dumps(frontend_data).encode("utf-8"), explorer.case.PRINT
    )

    from explore_statistics import _gap_metrics
    from p08_field_check import _entries

    wiki, *print_volumes = data["sources"]
    books = [
        row
        for row in frontend_data["entries"]
        if row.get("pageNamespace") == 0
        and row.get("wikiPageKind") == "edition-page"
        and "schema:Book" in row["@type"]
    ]
    expected = {
        (m.unit, int(m.category, 2)): m.numerator
        for m in _gap_metrics(books, _entries())
    }
    assert [source["id"] for source in print_volumes] == ["I", "A1", "A2"]
    assert len(data["periods"]) == 6
    assert data["periods"][-1] == "Unbekannt"
    assert wiki["total"] == len(books)
    assert sum(wiki["counts"][4]) == sum(
        type(row.get("year")) is int and row["year"] >= 2000 for row in books
    )
    for source in data["sources"]:
        assert len(source["counts"]) == len(data["periods"])
        assert all(len(row) == 16 for row in source["counts"])
        assert all(n >= 0 for row in source["counts"] for n in row)
        assert sum(map(sum, source["counts"])) == source["total"]

    for mask in range(16):
        assert sum(row[mask] for row in wiki["counts"]) == expected["wiki_page", mask]
        assert (
            sum(row[mask] for source in print_volumes for row in source["counts"])
            == expected["print_object", mask]
        )


def test_holdings_cells_partition_both_sources(tmp_path):
    if not (explorer.case.PRINT / "claims/concordance.jsonl").is_file():
        pytest.skip("The rights-restricted print inputs are available only locally")
    raw = (explorer.case.ROOT / "docs/data/klawiter.json").read_bytes()
    model, concordance, _ = explorer.snapshot_data(raw)
    projection = {row["sourcePageId"]: row for row in json.loads(raw)["entries"]}
    index = build_cells(model, concordance, projection, tmp_path)
    overview = explorer.overview_data(model, concordance)

    wiki, printed = index["wiki"], index["print"]
    assert len(set(wiki["id"])) == len(wiki["id"]) == len(model["pages"])
    assert len(set(printed["id"])) == len(printed["id"])
    groups = [min(n, 2) for n in printed["targets"]]
    assert [groups.count(n) for n in range(3)] == [
        overview["printCounts"][key] for key in ("zero", "one", "many")
    ]
    for number, kind in enumerate(index["kinds"]):
        reach = [
            r for r, k in zip(wiki["reach"], wiki["kind"], strict=True) if k == number
        ]
        assert [reach.count(n) for n in range(4)] == overview["scopes"]["all"][kind][
            "printReach"
        ]

    # A located value must lie inside the text the page shows beside it.
    position = wiki["id"].index(3)
    shard = json.loads(
        (tmp_path / f"detail/wiki-{position // index['shard']}.json").read_bytes()
    )
    for item in shard:
        assert all(0 <= s < e <= len(item["text"]) for s, e, _ in item["spans"])
    amok = shard[position % index["shard"]]
    assert amok["id"] == 3
    targets = {p["target"] for p in amok["proposals"] if p["print"] == "I/A/1#1"}
    assert targets == {
        "klawiter:publication/3-1950-a",
        "klawiter:publication/3-1956-a",
    }
    assert targets <= {pub["id"] for pub in amok["publications"]}
