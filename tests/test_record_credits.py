"""Credits and series of pages without a publication layer, on their wiki text."""

import json
from pathlib import Path

import pytest
from lib.publications import record_credits, record_series

DATASET = Path(__file__).resolve().parent.parent / "docs" / "data" / "klawiter.json"


@pytest.fixture(scope="module")
def records():
    entries = json.loads(DATASET.read_text(encoding="utf-8"))["entries"]
    return {entry["sourcePageId"]: entry for entry in entries}


def _credits(record):
    text = record["fullBibliographicEntry"]
    found = record_credits(text, record.get("year"))
    assert all(text[slice(*span)] == credit["name"] for credit, span in found)
    return [(c["role"], c["creditLabel"], c["name"]) for c, _ in found]


def _series(record):
    text = record["fullBibliographicEntry"]
    found = record_series(text, record.get("year"))
    return {part: text[slice(*span)] for part, span in found.items()}


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        (2028, [("editor", "Edited by", "Hartmut Fröschle")]),
        (
            2275,
            [
                ("editor", "Edited by", "Harry Zohn"),
                ("contributor", "Foreword by", "George N. Shuster"),
            ],
        ),
        # The name ends before the container, assistants, a purpose or a volume.
        (5415, [("editor", "Edited by", "Gazmend Krasniqi")]),
        (2703, [("editor", "Edited by", "Rudolf Goldscheid")]),
        (2687, [("editor", "Edited by", "Ludwig Greve and Werner Volke")]),
        (7326, [("editor", "Edited by", "Paul Leppin and Oskar Wiener")]),
        (3979, [("editor", "Edited by", "Oskar Perles")]),
        # A foreword to the series is none to the book.
        (837, []),
        # The editors named behind the year belong to the source of the text.
        (1663, []),
        # Behind the title of the volume, one label names two roles.
        (
            3302,
            [
                (
                    "editor",
                    "Translated and edited with a foreword by",
                    "Mattia Mantovani",
                )
            ],
        ),
        (6303, []),
    ],
)
def test_credits_of_the_opening_statement(records, page, expected):
    assert _credits(records[page]) == expected


def test_label_starts_behind_a_title_that_ends_in_a_question_mark(records):
    assert _credits(records[2761])[0][1] == "Edited by"


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        (2028, {"title": "Auslandsdeutsche Literatur der Gegenwart", "volume": "15"}),
        (1828, {"title": "Biblioteka Bezsmŭrtni misli", "volume": "5"}),
        (2180, {"title": "Bonner Romanistische Arbeiten", "volume": "31"}),
        (2431, {"title": "Cadernos do cieg", "volume": "32"}),
        # The number of the subseries is no volume.
        (
            2177,
            {
                "title": "Europäische Hochschulschriften. "
                "Deutsche Sprache und Literatur, 1"
            },
        ),
        # A quotation, a reprint, a printer, a volume, a newspaper edition.
        (166, {}),
        (907, {}),
        (1980, {}),
        (3299, {}),
        (2077, {}),
        (3969, {}),
    ],
)
def test_series_behind_the_imprint(records, page, expected):
    assert _series(records[page]) == expected
