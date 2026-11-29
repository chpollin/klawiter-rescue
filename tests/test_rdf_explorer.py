"""The explorer must count distinct pages and resolve the actual pilot evidence."""

import json

import pytest
import rdf_explorer as explorer


def test_local_explorer_snapshot():
    if not (explorer.case.PRINT / "claims/concordance.jsonl").is_file():
        pytest.skip("The rights-restricted print inputs are available only locally")
    folder = explorer.build()
    model = json.loads((folder / "explorer.json").read_bytes())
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
