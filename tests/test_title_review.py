"""Use the Swedish volume and Hindi section break to check suggestion scope."""

import json

import export_tei
from title_review import SUGGESTIONS, review_item


def test_suggestions_stay_within_their_source_slice(ns0_by_id):
    proposals = json.loads(SUGGESTIONS.read_text(encoding="utf-8"))
    ids = export_tei.load_edition_ids()
    for page in (4376, 760):
        pub = export_tei.load_layer(page)[0]
        record = ns0_by_id[page]
        item = review_item(record, pub, ids[pub["id"]], proposals)
        assert item["teiId"] == f"SZDKLA.{page}.1"
        if page == 4376:
            assert item["suggestion"] == "Schack, Amok och andra noveller"
            stale = {pub["id"]: dict(proposals[pub["id"]], sourceSha256="")}
            assert not review_item(record, pub, item["teiId"], stale)["suggestion"]
        else:
            assert item["note"] and not item["suggestion"]
            assert "Jindagi damv par" not in item["passage"]
