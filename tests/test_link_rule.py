"""The rule that confirms Wikidata links, on the frozen evidence and on known cases.

The known cases are links the reviews of 2026-09-23 rejected or left open. A rule
that confirmed one of them would confirm what is known to be wrong.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import link_rule
import pytest

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "data" / "reconciliation" / "location-agent-review-2026-09-23.json"


@pytest.fixture(scope="module")
def evidence() -> dict:
    return json.loads(link_rule.EVIDENCE.read_text(encoding="utf-8"))


def test_the_decisions_follow_from_the_frozen_evidence(evidence) -> None:
    stored = json.loads(link_rule.DECISIONS.read_text(encoding="utf-8"))
    assert stored["decisions"] == link_rule.decide(evidence)


def test_no_link_a_review_rejected_or_left_open_is_confirmed(evidence) -> None:
    confirmed = {
        (d["value"], d["qid"])
        for d in link_rule.decide(evidence)
        if d["element"] == "pubPlace" and d["decision"] == "confirmed-by-rule"
    }
    reviews = json.loads(REVIEW.read_text(encoding="utf-8"))["reviews"].values()
    rejected = {(r["subject"], r["rejectedQid"]) for r in reviews if r["rejectedQid"]}
    still_open = {r["subject"] for r in reviews if r["finalAction"] != "confirm"}
    corrected = {r["subject"] for r in reviews if r["finalAction"] == "correct"}
    assert len(rejected) >= 5
    assert not confirmed & rejected
    assert not {value for value, _ in confirmed} & (still_open - corrected)


def test_a_link_moved_to_a_namesake_is_not_confirmed(evidence) -> None:
    """Every confirmed place is linked to each of its namesakes in turn."""
    confirmed = [
        d
        for d in link_rule.decide(evidence)
        if d["element"] == "pubPlace" and d["decision"] == "confirmed-by-rule"
    ]
    moved = copy.deepcopy(evidence)
    uses = {(u["element"], u["value"], u["qid"]): u for u in evidence["uses"]}
    moved["uses"] = [
        {**uses["pubPlace", d["value"], d["qid"]], "qid": other}
        for d in confirmed
        for other in evidence["namesakes"].get(f"pubPlace|{d['value']}", [])
        if other != d["qid"]
        and other not in evidence["items"][d["qid"]]["withinIds"]
        and d["qid"] not in evidence["items"][other]["withinIds"]
    ]
    assert len(moved["uses"]) > 100
    wrong = [d for d in link_rule.decide(moved) if d["decision"] == "confirmed-by-rule"]
    assert wrong == []


@pytest.mark.parametrize(
    ("spelling", "label"),
    [("Athēna", "Αθήνα"), ("Moskva", "Москва"), ("Thessalonikē", "Θεσσαλονίκη")],
)
def test_a_romanised_spelling_equals_the_label_in_its_own_script(
    spelling: str, label: str
) -> None:
    assert link_rule.fold(spelling) == link_rule.fold(label)
