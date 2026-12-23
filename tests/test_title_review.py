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


def test_audit_separates_title_and_extent(ns0_by_id):
    from publication_audit import assess

    page = 4058
    record = ns0_by_id[page]
    pub = export_tei.load_layer(page)[0]
    issues = {f["issue"]: f for f in assess(record, pub)}
    assert issues["missing-title"]["field"] == "title"
    assert "multiple-extents" not in issues
    assert "extent" not in pub
    # Replay the former erroneous scope, with the volume count on the set.
    wrong = dict(pub, extent={"raw": "202/(2)p.", "numbered": 202, "unnumbered": 2})
    extent = next(f for f in assess(record, wrong) if f["issue"] == "multiple-extents")
    item = review_item(record, wrong, "SZDKLA.4058.1", {}, extent)
    assert item["field"] == "extent"
    assert not item["suggestion"]
    assert "Der Amokläufer. Erzählungen. 202/(2)p." in item["passage"]


def test_repeated_label_is_not_an_edit(ns0_by_id):
    pub = export_tei.load_layer(10)[0]
    proposals = json.loads(SUGGESTIONS.read_text(encoding="utf-8"))
    item = review_item(ns0_by_id[10], pub, "SZDKLA.10.1", proposals)
    assert item["passage"].count("Kassette IV") == 2
    assert item["note"] and item["agentReview"] and not item["suggestion"]
