"""A page that cites a text in a volume or journal is a contribution, no book.

The rule reads the displayed text of pages without a publication layer. The
cases quote the first lines of the pages they name.
"""

import pytest
from lib.publications import cited_container, numbering_units, two_series


def _read(text: str, year: object = None) -> dict[str, str]:
    return {k: text[slice(*v)] for k, v in cited_container(text, year).items()}


def _units(text: str, year: object = None) -> list[tuple[str, str]]:
    issue = cited_container(text, year)["issue"]
    return [(unit, text[slice(*at)]) for unit, at in numbering_units(text, *issue)]


@pytest.mark.parametrize(
    ("text", "year", "found"),
    [
        pytest.param(
            '"Shikar" [Sommernovellette] in Galpa sangraha [Calcutta (Kolkata), '
            "1960-1961], Vol. 1 [1960], No. 4, pp. 54-67",
            1960,
            {"title": "Galpa sangraha", "issue": "Vol. 1", "pages": "54-67"},
            id="5390-volume",
        ),
        pytest.param(
            '"Fengbi de lieche" [Der versiegelte Zug: Lenin, 9. April 1917] in: \n\n'
            "Renlei de qunxing shanyao shi: Lishi texie [Beijing, 1986], No. 13, "
            "pp. 335-354",
            1986,
            {
                "title": "Renlei de qunxing shanyao shi: Lishi texie",
                "issue": "No. 13",
                "pages": "335-354",
            },
            id="1162-colon-in-the-volume",
        ),
        pytest.param(
            '"Die Jahrhundertausstellung Wiener Malerei in Zürich" in Neue Freie '
            "Presse [Wien], 8 July 1918, pp. (1)-3",
            1918,
            {"title": "Neue Freie Presse", "pages": "(1)-3"},
            id="2659-in-inside-the-title",
        ),
        pytest.param(
            '"Entwurf zu einem jüdischen Manifest" in "Erst wenn die Nacht fällt" '
            "[Wien, 2016], No. 6, pp. 51-59",
            2016,
            {"title": "Erst wenn die Nacht fällt", "issue": "No. 6", "pages": "51-59"},
            id="6918-volume-in-quotation-marks",
        ),
        pytest.param(
            '"Die Schrift zeigt die Hand ..." in Brief einer Unbekannten [Deutsche '
            "Dichterhandschriften, Vol. 13]. Edited by Hanns Martin Elster. "
            "Dresden: Lehmann Verlag, 1922, p. (2)",
            1922,
            {"title": "Brief einer Unbekannten", "pages": "(2)"},
            id="7367-number-of-the-series",
        ),
    ],
)
def test_the_volume_or_journal_is_read(text, year, found) -> None:
    assert _read(text, year) == found


@pytest.mark.parametrize(
    ("text", "year"),
    [
        pytest.param(
            '"Hartrott and Hitler" in Free World [New York], 4 December 1942, '
            "pp. 234-235",
            1916,
            id="7007-year-of-another-publication",
        ),
        pytest.param(
            '"Yige mosheng nüzi de laixin" [Der Brief einer Unbekannten]:\n\n'
            "See: Yige mosheng nüzi de laixin / Volume",
            None,
            id="6142-reference-only",
        ),
        pytest.param(
            "Translated by Eugen Relgis. 248p. Bucureşti: Editura Ştiinţifică, 1996",
            1996,
            id="book",
        ),
        pytest.param("", None, id="empty"),
    ],
)
def test_nothing_is_read_where_the_text_names_no_volume(text, year) -> None:
    assert _read(text, year) == {}


def test_a_number_counts_texts_in_a_volume_and_issues_of_a_journal() -> None:
    volume = '"Yongsheng" in Ciweige wenji [Xi\'an, 1998], Vol. 3, No. 11, pp. 360-391'
    assert _units(volume, 1998) == [("volume", "Vol. 3"), ("entry", "No. 11")]
    part = (
        '"Quatre ans après" in Die geistige Einheit der Welt [Rio de Janeiro, 2017], '
        "VII: Quatro anos depois, No. 4, pp. 175-176"
    )
    assert _units(part, 2017) == [("entry", "No. 4")]
    journal = '"Raʾy" in Manārāt [Baghdad], Vol. 9: No. 2477 [9 May 2012], p. 4'
    assert _units(journal, 2012) == [("issue", "Vol. 9: No. 2477")]
    # The bracket behind the number dates the issue, whatever stands before it (page 2208).
    dated = (
        '"Worte" in Blätter der Gesellschaft [1961], No. 11/12 [October 1961], p. 10'
    )
    assert _units(dated, 1961) == [("issue", "No. 11/12")]


def test_two_series_in_one_bracket_are_two() -> None:
    name = "Can Yayinlari, 1494; Yasam"
    assert [name[slice(*at)] for at in two_series(name)] == [
        "Can Yayinlari",
        "1494",
        "Yasam",
    ]
    assert two_series("Klasse! Lekture, 9 / Deutschunterricht; Schuljahre 9-10") is None
    assert two_series("Literathek; einfach klassisch") is None


@pytest.mark.parametrize(
    ("tail", "entry"),
    [
        ("Vol. 1 [1955], No. 6, pp. 437-496", "No. 6"),
        ("Vol. 4 [Tiempo y mundo] [1952], No. 61, pp. (853)-860", "No. 61"),
        ("Vol. 8: Novele, No. 6, pp. 243-298", "No. 6"),
    ],
)
def test_number_of_the_text_behind_the_title_of_its_volume(tail, entry) -> None:
    text = f'"Amok" in Obras completas [Barcelona, 1952-1978], {tail}'
    volume = tail[:6]
    assert _units(text) == [("volume", volume), ("entry", entry)]
