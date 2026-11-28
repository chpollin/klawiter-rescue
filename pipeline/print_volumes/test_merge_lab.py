"""Check identity replay, blocked groups and preservation of members."""

import pytest
from merge_lab import IDENTITY, preview


def _claim(key: str, left: str, right: str, predicate: str = IDENTITY) -> dict:
    return {"id": key, "subject": left, "object": right, "predicate": predicate}


def test_withdrawal_replays_group_without_changing_sources() -> None:
    wiki = "klawiter:entry/212"
    a = "A2/C/p147l36#1"
    b = "A2/G/p564l2#1"
    claims = [_claim("a", a, wiki), _claim("b", b, wiki)]
    records = {
        a: {"extent": 248, "place": "Bucureºti", "subtitle": "Studii"},
        b: {"extent": 248},
        wiki: {"extent": 248, "place": "Bucureşti"},
    }
    before = preview(claims, [], set(), records)
    after = preview(claims, claims[1:], set(), records)
    assert before["groups"][0]["members"] == [a, b, wiki]
    fields = before["groups"][0]["fields"]
    assert fields["extent"]["status"] == "agreement"
    assert fields["place"]["status"] == "conflict"
    assert fields["subtitle"]["status"] == "single_source_proposal"
    assert after["groups"][0]["members"] == [a, wiki]
    assert after["excluded"] == ["b"]
    assert records[b]["extent"] == 248


def test_competing_wiki_editions_block_the_entire_component() -> None:
    print_object = "I/A/1#1"
    first = "klawiter:publication/3-1950-a"
    second = "klawiter:publication/3-1956-a"
    claims = [_claim("a", print_object, first), _claim("b", print_object, second)]
    records = {first: {"year": 1950}, second: {"year": 1956}}
    output = preview(claims, [], set(), records)
    assert not output["groups"]
    assert output["blocked"][0]["reasons"] == [
        "different_read_years",
        "multiple_wiki_targets",
    ]
    assert output == preview(list(reversed(claims)), [], set(), records)


def test_part_relation_cannot_create_a_group_and_blocks_competing_identity() -> None:
    pair = ("I/D/19#7", "klawiter:publication/2326-1931-a")
    part = _claim("part", *pair, "containedIn")
    with pytest.raises(ValueError, match="edition identity"):
        preview([part], [], {pair}, {})
    result = preview([_claim("a", *pair)], [], {pair}, {})
    assert not result["groups"]
    assert result["blocked"][0]["reasons"] == ["part_whole_proposal"]


def test_exclusion_blocks_an_indirect_identity_path() -> None:
    p, q = "print-1", "print-2"
    a, b = "klawiter:entry/1", "klawiter:entry/2"
    claims = [_claim("pa", p, a), _claim("qa", q, a), _claim("qb", q, b)]
    result = preview(claims, [_claim("pb", p, b)], set(), {})
    assert not result["groups"]
    assert "excluded_identity_reachable" in result["blocked"][0]["reasons"]


def test_wiki_page_fallback_requires_a_scoped_publication() -> None:
    claim = _claim("page", "I/A/11#1", "klawiter:entry/249")
    result = preview([claim], [], set(), {})
    assert not result["groups"]
    assert result["blocked"][0]["reasons"] == ["wiki_publication_scope_unresolved"]
