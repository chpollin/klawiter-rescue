"""Check that the local handoff cannot silently accept stale or unscoped answers."""

import csv
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import blind_identity_handoff as handoff
import blind_wiki_search
import pytest
from blind_identity_handoff import FORM, validate_answers, write_handoff

CASE = "A2-03"
OTHER_CASE = "I-02"
PUBLICATION = "klawiter:publication/1206-1954-a"
PAGE = "klawiter:entry/1206"
QUOTE = "[1954]: Xinwenyi Chubanshe, Shanghai"


@pytest.fixture
def packet() -> dict:
    wiki = {
        PUBLICATION: {"publication_slice": {"start": 1}, "verified_quotes": [QUOTE]},
        PAGE: {"publication_slice": None, "verified_quotes": [QUOTE]},
    }
    return {
        "run_id": "pinned",
        "tasks": [{"case": CASE, "wiki": wiki}, {"case": OTHER_CASE, "wiki": {}}],
    }


def _answer(**choices: str) -> dict[str, str]:
    row = dict.fromkeys(FORM, "")
    row.update(run_id="pinned", case=CASE)
    row.update(choices)
    return row


def test_blank_form_is_non_decisional_and_never_overwrites_edits(
    tmp_path: Path, packet: dict
) -> None:
    assert write_handoff(tmp_path, packet, None) == 0
    form = tmp_path / "handoff" / "responses.csv"
    validated = form.with_name("validated-responses.json")
    assert not validated.exists()
    with form.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert validate_answers(packet, rows) == []

    rows[0] = _answer(
        outcome="same",
        wiki_target=PUBLICATION,
        reviewer="test-fixture",
        reason="Fixture accepts the scoped edition.",
    )
    with form.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FORM)
        writer.writeheader()
        writer.writerows(rows)
    version = form.read_bytes()
    assert write_handoff(tmp_path, packet, None) == 0
    assert form.read_bytes() == version
    assert write_handoff(tmp_path, packet, form) == 1
    assert json.loads(validated.read_text(encoding="utf-8")) == {
        "run_id": "pinned",
        "response_sha256": hashlib.sha256(version).hexdigest(),
        "state": "validated_handoff",
        "responses": [rows[0]],
    }


@pytest.mark.parametrize(
    ("rows", "error"),
    [
        ([_answer(run_id="stale")], "stale response run ID"),
        ([_answer(), _answer()], "Unknown or duplicate response case"),
        ([_answer(case="A2-30")], "Unknown or duplicate response case"),
    ],
)
def test_response_sheet_rejects_stale_duplicate_or_unknown_case(
    packet: dict, rows: list[dict], error: str
) -> None:
    with pytest.raises(ValueError, match=error):
        validate_answers(packet, rows)


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"outcome": "part"}, "direction is required"),
        ({"direction": "contains"}, "direction is required"),
        ({"wiki_target": PAGE}, "copy a verified quote"),
        ({"wiki_target": PAGE, "edition_quote": "[1954]:"}, "copy a verified quote"),
        ({"wiki_target": "klawiter:entry/0"}, "choose a Wiki target"),
        ({"wiki_target": "klawiter:entry/9223372036854775808"}, "choose a Wiki target"),
        (
            {"wiki_target": "klawiter:publication/1206-1977-a"},
            "submit an unlisted page",
        ),
        ({"outcome": "unresolved"}, "stay unlinked"),
        ({"reason": ""}, "reviewer and reason"),
    ],
)
def test_response_requires_evidence_scope_and_direction(
    packet: dict, changes: dict[str, str], error: str
) -> None:
    defaults = {
        "outcome": "same",
        "wiki_target": PUBLICATION,
        "reviewer": "test-fixture",
        "reason": "Fixture decision.",
    }
    with pytest.raises(ValueError, match=error):
        validate_answers(packet, [_answer(**(defaults | changes))])


def test_page_requires_explicit_edition_quote_and_part_direction(packet: dict) -> None:
    response = _answer(
        outcome="part",
        wiki_target=PAGE,
        direction="containedIn",
        edition_quote=QUOTE,
        reviewer="test-fixture",
        reason="Fixture decision.",
    )
    assert validate_answers(packet, [response]) == [response]


DISCOVERED_QUOTE = "1954 Xinwenyi Chubanshe Shanghai Ba'erzhake zhuan Balzac"


@pytest.fixture
def pinned_wiki(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, packet: dict) -> dict:
    source = tmp_path / "restored-wiki.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("page_id", "page_title", "content"))
        writer.writerow(
            (
                1206,
                "Ba'erzhake zhuan",
                "[1954]: Xinwenyi Chubanshe, Shanghai\n\nBa'erzhake zhuan [Balzac].",
            )
        )
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    index = tmp_path / "restored-wiki.sqlite3"
    monkeypatch.setattr(blind_wiki_search, "SOURCE", source)
    blind_wiki_search._index(index, digest)
    monkeypatch.setattr(handoff, "INDEX", index)
    monkeypatch.setattr(handoff, "SOURCE", source)
    return dict(packet, wiki_source_sha256=digest)


def _discovered(**changes: str) -> dict[str, str]:
    return _answer(
        **(
            {
                "case": OTHER_CASE,
                "outcome": "same",
                "wiki_target": PAGE,
                "edition_quote": DISCOVERED_QUOTE,
                "reviewer": "test-fixture",
                "reason": "Exercise the unlisted page path.",
            }
            | changes
        )
    )


def test_discovered_page_retains_pinned_evidence_in_validated_handoff(
    tmp_path: Path, pinned_wiki: dict
) -> None:
    response = _discovered()
    form = tmp_path / "test-response.csv"
    with form.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FORM)
        writer.writeheader()
        writer.writerow(response)
    assert write_handoff(tmp_path, pinned_wiki, form) == 1
    output = tmp_path / "handoff" / "validated-responses.json"
    stored = json.loads(output.read_text(encoding="utf-8"))
    with closing(sqlite3.connect(handoff.INDEX)) as db:
        text = db.execute("select text from wiki where rowid = 1206").fetchone()[0]
    assert stored["responses"] == [
        dict(
            response,
            discovered_wiki_evidence={
                "page": 1206,
                "title": "Ba'erzhake zhuan",
                "page_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "verified_quotes": [DISCOVERED_QUOTE],
                "publication_slice": None,
                "wiki_source_sha256": pinned_wiki["wiki_source_sha256"],
            },
        )
    ]


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"wiki_target": "klawiter:entry/999999"}, "Missing Wiki source page"),
        ({"edition_quote": ""}, "edition quote of at least 8 words"),
        (
            {"edition_quote": "1954 Xinwenyi Chubanshe Shanghai"},
            "edition quote of at least 8 words",
        ),
        (
            {
                "edition_quote": "1900 Xinwenyi Chubanshe Shanghai Ba'erzhake zhuan Balzac"
            },
            "edition quote not found",
        ),
    ],
)
def test_discovered_page_requires_a_scoped_located_quote(
    pinned_wiki: dict, changes: dict[str, str], error: str
) -> None:
    with pytest.raises(ValueError, match=error):
        validate_answers(pinned_wiki, [_discovered(**changes)])


def test_discovered_page_requires_the_frozen_wiki_source(pinned_wiki: dict) -> None:
    handoff.SOURCE.write_text("stale", encoding="utf-8")
    with pytest.raises(ValueError, match="Wiki source has changed"):
        validate_answers(pinned_wiki, [_discovered()])
