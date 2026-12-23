"""Exercise Wiki section boundaries shared by Gate 1 and the publication layer."""

import json

from lib.publications import build_page_publications, load_attested_places


def test_extent_and_host_stay_with_their_publication(classified_rows):
    places = load_attested_places()
    publications = {}
    for row in classified_rows:
        if row["page_id"] not in {"23", "28", "2791", "3353", "4058", "914"}:
            continue
        layer = build_page_publications(
            int(row["page_id"]),
            row["raw_content"],
            row["page_title"],
            json.loads(row["categories"]),
            places,
            row["clean_content"],
        )
        for pub in layer["publications"]:
            publications[pub["id"].split("/")[-1]] = pub

    for key, field in (
        ("23-1936-a", "container"),
        ("28-1983-b", "container"),
        ("4058-1981-a", "extent"),
    ):
        pub = publications[key]
        for values in (pub, pub["provenance"], pub["valueSpans"]):
            assert field not in values
    assert publications["28-1983-b"]["extent"]["raw"] == "395/(2)p."
    # A list directly below the imprint can describe the publication itself.
    assert publications["2791-2001-a"]["extent"]["raw"] == "545p."
    # The excerpt's source has 63 pages, the parent has seven unnumbered pages.
    parent = publications["3353-1946-a"]
    assert parent["extent"] == {"raw": "(7)p.", "unnumbered": 7}
    assert parent["valueSpans"]["extent"][0]["value"] == "(7)p."
    assert publications["914-1962-a"]["container"]["title"] == "Marie Stuart"
