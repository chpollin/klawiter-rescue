"""The town in the bracket behind a volume, and the volume behind a text.

The cases quote the first lines of the pages they name.
"""

import pytest
from export_tei import names_volume
from lib.citations import ISSUE_RE, PAGES_RE, bracket_town
from lib.publications import (
    _credits,
    build_page_publications,
    cited_container,
    numbering_units,
    stated_date,
)

PLACES = {
    "Wien",
    "Berlin",
    "London",
    "Bonn",
    "Haifa",
    "Baghdad",
    "Zürich",
    "Laaber",
    "Frankfurt am Main",
    "Stuttgart",
}


@pytest.mark.parametrize(
    ("behind", "town"),
    [
        (" [Dunkirk, N. Y.], 3 March 2013", "Dunkirk, N. Y."),
        (" [Österreichisches Kulturforum, Berlin], No. 18", "Berlin"),
        (" [Wien, Internationale Richard Strauss-Gesellschaft], No. 22", "Wien"),
        (" [Springer Verlag, Heidelberg], 8 June 2011", "Heidelberg"),
        (" [Berlin: Walter de Gruyter GmbH], Vol. LX [2016]", "Berlin"),
        (" [Zürich. 1965-1972], Vol. 1, No. 4", "Zürich"),
        (" [Wien/Graz/Klagenfurt, 2013], No. 18", "Wien/Graz/Klagenfurt"),
        (" [The Reach], [Baghdad], No. 2866", "Baghdad"),
        (" [London, 2011, No. 5, pp. 231-236", "London"),
        (" [Eberswalde], 2:2 [February 1901]", "Eberswalde"),
        (", Vol. 1 [Zürich, 1965], No. 3", "Zürich"),
    ],
)
def test_the_town_is_read_beside_a_body_a_region_or_a_date(behind, town) -> None:
    span = bracket_town(behind, 0, PLACES)
    assert span and behind[slice(*span)] == town


@pytest.mark.parametrize(
    "behind",
    [
        " [Jakarta?], 22 June 2017",
        " [s.l.], 6 June 2014",
        " [Université de Rouen], 17:34 [June 1992]",
        " [My Bookshelf: For the Pleasure of Reading], 17 March 2015",
        " [June July 1995], No. 14",
        " [2013, Éditions Flammarion], No. 1",
        " [Baghdad / Parramatta, NSW, Australia], No. 2",
    ],
)
def test_a_gloss_a_body_or_a_doubt_is_no_town(behind) -> None:
    assert bracket_town(behind, 0, PLACES) is None


def test_letters_and_lists_in_page_numbers() -> None:
    pages = [
        PAGES_RE.search(text)["pages"]
        for text in (", pp. A15-A20", ", p. BR12", ", pp. 21, 23, 26-28", ", pp. 5-9")
    ]
    assert pages == ["A15-A20", "BR12", "21, 23, 26-28", "5-9"]
    assert PAGES_RE.search(", pp. 12-14, 2012")["pages"] == "12-14"
    assert ISSUE_RE.search(" Nr. 157 [23 October 1935]")["issue"] == "Nr. 157"


def _one(text: str, category: str) -> dict:
    page = build_page_publications(
        page_id=1,
        text=text,
        page_title="A page",
        categories=[category],
        attested_places=PLACES,
    )
    (publication,) = page["publications"]
    return publication


def test_a_text_under_a_header_names_the_volume_it_stands_in() -> None:
    publication = _one(
        "'''[1975]: Büchergilde Gutenberg, Frankfurt am Main'''\n\n"
        '\\"Marie Antoinette\\" in [[Maria Stuart * Marie Antoinette. Zwei Romane]], '
        "No. 2, pp. (341)-762\n",
        "Fiction (German)",
    )
    assert publication["container"] == {
        "title": "Maria Stuart * Marie Antoinette. Zwei Romane",
        "issue": "No. 2",
        "pages": "(341)-762",
    }


def test_a_book_whose_extent_follows_its_name_stays_a_book() -> None:
    publication = _one(
        "'''[1969]: Deutscher Bücherbund, Stuttgart'''\n\n"
        '\\"Drei Dichter ihres Lebens\\" in Baumeister der Welt. 593/(1)p.\n',
        "Fiction (German)",
    )
    assert "container" not in publication


def test_the_author_before_the_volume_is_not_its_title() -> None:
    publication = _one(
        "'''[1979]: Saur Verlag, Berlin'''\n\n"
        '\\"Madkhal\\" in Maher, Mustafa [Māhir] and Wolfgang Ule. '
        "Dirāsāt, No. 2, pp. 19-31\n",
        "Fiction (German)",
    )
    assert "container" not in publication


def test_volume_and_number_of_a_text_need_no_year_beside_them() -> None:
    text = '"Amerigo" in Izbrannye proizvedeniia, Vol. 2, No. 7, pp. 507-(564)'
    start = text.index("Vol.")
    units = numbering_units(text, start, text.index(", pp."))
    assert [(unit, text[slice(*at)]) for unit, at in units] == [
        ("volume", "Vol. 2"),
        ("entry", "No. 7"),
    ]


@pytest.mark.parametrize(
    ("at", "role", "pages", "volume"),
    [
        (60, "translator", 90, True),
        (120, "translator", 90, False),
        (10, "editor", 90, False),
        (60, "translator", None, False),
        (60, "editor", None, True),
    ],
)
def test_a_person_between_volume_and_pages_is_the_volumes(
    at, role, pages, volume
) -> None:
    spans = {"title": [{"textStart": 30, "textEnd": 50}]}
    spans["pages"] = [{"textStart": pages, "textEnd": pages + 5}] if pages else []
    credit = {"role": role, "name": "A"}
    assert names_volume(credit, [{"textStart": at}], spans.__getitem__) is volume


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # 1706, 3816, 2428: a bare number, a Roman volume, a reference in the bracket.
        (" [Zagreb], 46 [1994], pp. (217)-218", "46"),
        (" [Amsterdam], Vol. IV [June 2015], pp. (1)-29", "Vol. IV"),
        (" [Wien, 2012 / No. 7 above], No. 10, pp. 132-144", "No. 10"),
    ],
)
def test_number_behind_a_journal_or_volume(text: str, expected: str) -> None:
    assert ISSUE_RE.search(text)["issue"] == expected
    assert ISSUE_RE.search(text, 0, text.index(", pp."))["issue"] == expected


def test_number_of_a_journal_behind_its_editor() -> None:  # 1706
    text = (
        "[Aufruf fűr die ősterreichischen Juden] in Treči program Hrvatskog radija "
        "[Zagreb. Edited by Stjepan Čuič], 46 [1994], p. (219)"
    )
    found = cited_container(text, 1994)
    assert text[slice(*found["issue"])] == "46"


def test_collaborators_are_no_editors() -> None:  # 2050
    text = (
        "Edited by Kurt Fassmann with the collaboration of Max Bill, Walter Jens "
        "and Eugen Kogon. 12 vols."
    )
    roles = [(credit["role"], credit["name"]) for credit in _credits(text)]
    assert roles[:2] == [("editor", "Kurt Fassmann"), ("contributor", "Max Bill")]
    assert [role for role, _ in roles].count("contributor") == 3


def test_a_doubtful_span_of_years_stays_whole() -> None:  # 5466
    text = "Noveli / Ukrainian [Kiïv 1920-1929?], No. 2"
    at = text.index("1920")
    (start, end), year = stated_date(text, at, at + 4)
    assert (text[start:end], year) == ("1920-1929?", "1920")
