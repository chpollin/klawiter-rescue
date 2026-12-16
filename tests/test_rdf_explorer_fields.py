"""The field route must give every page and field exactly one path that reconciles with the overview."""

import json
from collections import Counter

import pytest
import rdf_explorer as explorer
import rdf_explorer_fields as fields


def test_field_route_partitions_pairs_and_matches_overview(tmp_path):
    if not (explorer.case.PRINT / "claims/concordance.jsonl").is_file():
        pytest.skip("The rights-restricted print inputs are available only locally")
    raw = (explorer.case.ROOT / "docs/data/klawiter.json").read_bytes()
    model, concordance, _ = explorer.snapshot_data(raw)
    projection = {row["sourcePageId"]: row for row in json.loads(raw)["entries"]}
    data = fields.build(model, concordance, projection, tmp_path)

    assert json.loads((tmp_path / "fields.json").read_bytes()) == data
    for name in fields.VENDOR:
        assert (tmp_path / "vendor" / name).is_file()

    pages = model["pages"]
    stages = data["stages"]
    names = ("origin", "evidence", "review", "tei")
    assert len(data["pages"]["id"]) == len(set(data["pages"]["id"])) == len(pages)
    paths = Counter()
    observed = Counter()
    for field in data["fields"]:
        codes = data["codes"][field]
        assert len(codes) == len(pages)
        for index, code in enumerate(codes):
            digits = fields.decode(code)
            path = tuple(stages[n][d] for n, d in zip(names, digits, strict=True))
            paths[path] += 1
            origin, evidence = path[:2]
            kind = data["kinds"][data["pages"]["kind"][index]]
            if origin in ("rule-gap", "missing"):
                assert evidence == "no-value" and path[3] != "different"
            else:
                assert evidence != "no-value" and path[3] != "added"
                observed[kind, field, origin, evidence] += 1
    # Every pair stands in exactly one path, so the paths add up to pages times fields.
    assert sum(paths.values()) == len(pages) * len(data["fields"])

    # A pair with a value is exactly a page the overview counts for that field,
    # by the same method and kind of evidence.
    overview = explorer.overview_data(model, concordance)
    expected = Counter()
    for kind, section in overview["scopes"]["all"].items():
        for field, methods in section["fields"].items():
            for method, sources in methods.items():
                origin = method if method in ("regex", "llm") else "other"
                for source, n in sources.items():
                    expected[kind, field, origin, source] += n
    assert observed == expected

    # The gap kinds come from the projection's provenance.
    rule_gaps = sum(
        projection[p["id"]].get("_provenance", {}).get(key) == "rule-gap"
        for p in pages
        for field, key in fields.FIELD_KEYS.items()
        if field not in p["values"]
    )
    assert rule_gaps == sum(n for path, n in paths.items() if path[0] == "rule-gap")

    # An LLM value the TEI carries keeps its producer there (resp #app-llm);
    # an equal value a publication of the layer gives by rule is not one.
    for field, indices in data["teiLlm"].items():
        for index in indices:
            origin, _, _, tei = fields.decode(data["codes"][field][index])
            assert (stages["origin"][origin], stages["tei"][tei]) == ("llm", "same")
    ids = data["pages"]["id"]
    assert ids.index(175) in data["teiLlm"]["Verlag"]
    # Page 208 is a layer page; its flat translator now comes from the first
    # publication by rule (wiki.md Finding 4), matching the TEI rule value.
    translator = fields.decode(data["codes"]["Übersetzer"][ids.index(208)])
    assert (stages["origin"][translator[0]], stages["tei"][translator[3]]) == (
        "regex",
        "same",
    )
    assert ids.index(208) not in data["teiLlm"]["Übersetzer"]

    # Pages whose TEI publication comes from the flat record were compared.
    assert data["checks"]["teiCompared"] > 0
    position = data["pages"]["id"].index(529)
    publisher = fields.decode(data["codes"]["Verlag"][position])
    assert (stages["origin"][publisher[0]], stages["evidence"][publisher[1]]) == (
        "llm",
        "passage",
    )
