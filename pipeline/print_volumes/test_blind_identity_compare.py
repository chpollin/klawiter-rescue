"""Checks for the blinded Wiki and print comparison."""

from blind_identity_compare import _contains_quote, _queue, _summaries, classification

WIKI = {"klawiter:publication/3-1950-a": 3, "klawiter:publication/3-1956-a": 3}


def test_page_candidate_does_not_confirm_an_edition() -> None:
    answer = {
        "state": "same",
        "target": "klawiter:publication/3-1956-a",
        "wiki_page": 3,
    }
    assert (
        classification(answer, {"klawiter:entry/3"}, set(), WIKI)
        == "same_page_other_scope"
    )
    assert (
        classification(answer, {"klawiter:publication/3-1950-a"}, set(), WIKI)
        == "same_page_other_scope"
    )
    assert classification(answer, set(), set(), WIKI) == "same_target_not_proposed"
    assert (
        classification(answer, {"klawiter:publication/3-1956-a"}, set(), WIKI)
        == "same_scoped_target_proposed"
    )


def test_part_claim_direction_and_identity_are_distinct() -> None:
    target = "klawiter:publication/2326-1931-a"
    answer = {"state": "part", "target": target, "direction": "containedIn"}
    assert (
        classification(answer, {target}, {("contains", target)}, {})
        == "part_edge_not_proposed"
    )
    assert (
        classification(answer, set(), {("containedIn", target)}, {})
        == "part_edge_proposed"
    )


def test_quote_ignores_punctuation_but_cannot_join_disjoint_passages() -> None:
    text = "Tolstoi, Nietzsche: Studii. [Translated by Relgis] 248p. 1996."
    assert _contains_quote(text, "Tolstoi Nietzsche Studii")
    assert not _contains_quote(text, "Studii 1996")


def test_stratum_denominator_includes_open_cases() -> None:
    rows = [
        {"volume": "I", "stratum": "zero", "comparison": outcome}
        for outcome in ("none_found", "unresolved", "same_target_not_proposed")
    ]
    overall = [x for x in _summaries(rows) if x["volume"] == x["stratum"] == "all"]
    assert {(r["numerator"], r["denominator"]) for r in overall} == {(1, 3)}


def test_reclassification_enters_queue_as_proposal() -> None:
    row = {
        "comparison": "part_edge_not_proposed",
        "answer": {
            "case": "I-02",
            "target": "klawiter:entry/6796",
            "print_page": 429,
            "direction": "contains",
        },
        "source_object": "example",
        "candidate_ids": ["klawiter:entry/6796"],
    }
    result = _queue([row])
    assert result[0]["action"] == "review_part_whole_direction"
    assert result[0]["state"] == "proposed"
    assert result[0]["prior_identity_candidates"] == 1
