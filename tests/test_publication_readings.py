"""Readings of real pages the gold standard of 2026-12-28 found wrong or cut."""

from __future__ import annotations

import importlib
import json
import sys
from functools import cache
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "pipeline"))

import acceptance  # noqa: E402
import export_tei  # noqa: E402
from lib.editions import _page_count  # noqa: E402
from lib.publications import (  # noqa: E402
    _container,
    build_page_publications,
    load_attested_places,
    own_imprint,
    stated_title,
)

# The source text of the pages the cases below read, as the wiki dump holds it.
PAGES = json.loads(
    (PROJECT_ROOT / "tests" / "publication_reading_pages.json").read_text(
        encoding="utf-8"
    )
)
parse = importlib.import_module("03_parse_entries")


@cache
def attested() -> set[str]:
    return load_attested_places()


def publication(page: int, identifier: str) -> dict:
    row = PAGES[str(page)]
    layer = build_page_publications(
        page_id=page,
        text=row["text"],
        page_title=row["pageTitle"],
        categories=row["categories"],
        attested_places=attested(),
    )
    return next(p for p in layer["publications"] if p["id"].endswith(f"/{identifier}"))


def names(pub: dict, role: str) -> list[str]:
    return [c["name"] for c in pub.get("credits", []) if c["role"] == role]


@pytest.mark.parametrize(
    ("page", "identifier", "role", "expected"),
    [
        # The second credit of a sentence is one of its own.
        (495, "495-1987-a", "translator", ["Eden and Cedar Paul"]),
        (495, "495-1987-a", "contributor", ["Leon Botstein"]),
        # The people of a list each get a name.
        (1665, "1665-1998-a", "editor", ["Knut Beck", "Jeffrey B. Berlin"]),
        # A long wording still names its editor.
        (2986, "2986-1946-a", "editor", ["Richard Friedenthal"]),
        # The editor of a series is none of the volume; one in a gloss is.
        (2175, "2175-1987-a", "editor", []),
        (2991, "2991-1963-a", "editor", ["E. Zaks"]),
        # The body the editors worked for is no person.
        (1435, "1435-1981-a", "editor", ["Heinz Lunzer and Gerhard Renner"]),
    ],
)
def test_people_of_a_publication(page, identifier, role, expected) -> None:
    found = names(publication(page, identifier), role)
    assert [n for n in found if n in expected] == expected
    if not expected:
        assert "Joseph Strelka" not in found


@pytest.mark.parametrize(
    ("page", "identifier", "expected"),
    [
        (33, "33-1952-a", "1st edition"),  # "lst edition" in the source
        (9, "9-1951-b", "Licensed edition"),
        (405, "405-1998-a", None),  # "2nd edition: … 1999"
        (6493, "6493-1956-a", None),  # "Revised edition: … 1965"
    ],
)
def test_edition_statement(page, identifier, expected) -> None:
    pub = publication(page, identifier)
    assert pub.get("editionStatement") == expected


def test_article_in_a_periodical_keeps_issue_and_pages() -> None:
    pub = publication(2887, "2887-1921-a")
    assert pub["container"] == {
        "title": "Das Theater der Zukunft. Vierteljahrshefte des Bühnenbundes",
        "place": "Augsburg/Stuttgart",
        "issue": "1:1/2",
        "pages": "53-54",
    }
    # "August-21 September 1913: 3 August" is a date, no issue.
    assert "issue" not in publication(2336, "2336-2016-c")["container"]


def test_imprint_of_a_header() -> None:
    pub = publication(2860, "2860-2013-a")
    assert (pub["publisher"], pub["places"]) == (
        "Tartin Editionen",
        ["Salzburg", "Paris"],
    )
    pub = publication(5308, "5308-1989-a")
    assert not pub["publisher"].endswith("1989")


def test_volume_goes_before_its_first_part() -> None:
    pub = publication(4098, "4098-1969-a")
    assert pub["title"] == "Maria Stuart * Marie Antoinette. Zwei Romane"


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        (
            3299,
            "Zwischen den Völkern. Aufzeichnungen und Dokumente aus den Jahren "
            "1914-1919",
        ),
        (2478, r"Das Genie einer Nacht, \"Die Marseillaise\", 25. April 1792"),
        (2670, "Abschied von Wien - Erwin Rieger und Paul Wertheimer"),
        # The title of the volume the article stands in is not the article's.
        (6793, None),
        # A quote that closes the title is not part of a longer one.
        (3324, None),
    ],
)
def test_stated_title(page, expected) -> None:
    row = PAGES[str(page)]
    found = stated_title(row["text"], row["pageTitle"])
    assert (found and found[0]) == expected
    if found:
        assert " ".join(row["text"][slice(*found[1])].split()) == expected


def test_headerless_page_takes_its_own_imprint_only() -> None:
    # The novel the article discusses is published by Prometeo.
    assert own_imprint(PAGES["7007"]["text"]) is None
    row = PAGES["2795"]
    parsed = parse.process_entry(
        {
            "page_id": "2795",
            "page_namespace": "0",
            "page_title": row["pageTitle"],
            "content": row["text"],
        },
        attested(),
    )
    assert (parsed["publisher"], parsed["location"], parsed["page_count"]) == (
        "P. S. King & Sons, Ltd.",
        "London",
        268,
    )


@pytest.mark.parametrize(
    ("text", "number", "expected"),
    [
        ("Zweig.  xii/268p. London", "268", "xii/268p."),
        ("1838-1921. 51/(1)p. Commemorative", "51", "51/(1)p."),
        ("Vol. I/ 12p. X", "12", "12p."),
        ("Paul. (vii)/297p. New York", "297", "(vii)/297p."),
        ("Halle, 40 pages", "40", None),
    ],
)
def test_extent_notation_in_export_and_check(text, number, expected) -> None:
    at = text.index(number)
    assert export_tei.extent_notation(text, at, at + len(number)) == expected
    rec = {
        "sourcePageId": 1,
        "wikiPageKind": "edition-page",
        "@id": "x",
        "title": "T",
        "pageCount": int(number),
        "fullBibliographicEntry": text,
        "_provenance": {"title": "regex", "pageCount": "regex"},
        "fieldEvidence": {
            "pageCount": [{"textStart": at, "textEnd": at + len(number)}]
        },
    }
    assert export_tei._page_extent(rec, rec["fieldEvidence"]["pageCount"]) == (
        expected or number
    )
    # The acceptance check reads the notation back without the exporter's rule.
    [struct] = acceptance._expected_structs(
        rec,
        lambda page: [],
        {"x": "SZDKLA.1.1"},
        {"locations": {}, "publishers": {}, "persons": {}},
    )
    assert (expected or number) in json.dumps(struct, ensure_ascii=False)


@pytest.mark.parametrize(
    "heading",
    ["Review of this volume:", "Reviews/Interview of the 2011 German version"],
)
def test_the_newspaper_of_a_review_is_no_container_of_the_book(heading) -> None:
    # Pages 3009 and 1642.
    review = (
        "Seibt, Gustav. \"Nicht ganz\" in ''Süddeutsche Zeitung'' [München], No. 222"
    )
    assert _container(review, {"München"})[0]["title"] == "Süddeutsche Zeitung"
    book = "Von Welt zu Welt. eBook Kindle Edition. 2576 KB."
    assert _container(f"{book}\n\n{heading}\n\n{review}", {"München"}) is None


def test_roman_prefatory_pages_in_brackets_belong_to_the_extent() -> None:
    # Page 3171.
    count, _, raw, _ = _page_count("Edited by Mark H. Gelber. (xii)/266p. Illustrated.")
    assert (count, raw) == (266, "(xii)/266p.")
