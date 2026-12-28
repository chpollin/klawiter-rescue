"""Plain citations on author pages become publications of their own.

The source texts are pages of the archive outside the sealed sample and outside
the held-out pages of `snapshots/author-page-rule-2026-12-28/`.
"""

import pytest
from lib import citations
from lib.publications import build_page_publications

PLACES = {"Paris", "Würzburg", "Berlin", "Boston", "Kuwait", "Wien", "München"}
FRENCH = "Secondary Literature / Authors (French)"
GERMAN = "Secondary Literature / Authors (German)"


def _publications(text: str, title: str, category: str) -> list[dict]:
    page = build_page_publications(
        page_id=1,
        text=text,
        page_title=title,
        categories=[category],
        attested_places=PLACES,
    )
    return page["publications"] if page else []


def test_a_journal_article_gives_its_journal_issue_and_pages() -> None:
    (article,) = _publications(
        '\\"Souvenirs de Stefan Zweig sur Freud\\" in '
        "''Revue d'histoire de la médecine hébraïque'' [Paris], 13:3 "
        "[October 1960], pp. 141-148\n\n[[Category:" + FRENCH + "]]",
        "Askenasi, J.",
        FRENCH,
    )
    assert article["title"] == "Souvenirs de Stefan Zweig sur Freud"
    assert article["year"] == 1960
    assert article["places"] == ["Paris"]
    assert article["languageCode"] == "fr"
    assert article["container"] == {
        "title": "Revue d'histoire de la médecine hébraïque",
        "issue": "13:3",
        "pages": "141-148",
    }


def test_a_point_in_an_issue_number_groups_its_thousands() -> None:
    """Page 4899, and "No. 10.2" as it numbers texts, which ends at the point."""
    issue = citations.ISSUE_RE.search(", Vol. 137, No. 46.164 [28 April 2013]")
    assert issue["issue"] == "Vol. 137, No. 46.164"
    assert citations.ISSUE_RE.search(", No. 10.2,")["issue"] == "No. 10"


def test_every_citation_of_a_list_is_a_publication() -> None:
    found = _publications(
        "<lst type=bracket start=1>\n"
        "\\\"'Als Wegzeiger hin gestellt'. Stefan Zweig liest Arthur Schnitzlers "
        "''Der Weg ins Freie''\\\" in [[Stefan Zweig - Jüdische Relationen. Studien "
        "zu Werk und Biographie]] [Würzburg, 2017], No. 4, pp. 29-45\n\n"
        '\\"Utopie\\" in [[Stefan-Zweig-Handbuch]] [Berlin/Boston, 2018], '
        "IV. Systematische Aspekte: Literatur, Kunst, Kultur, No. 8, pp. 670-680\n"
        "</lst>\n\n[[Category:" + GERMAN + "]]",
        "Peck, Clemens",
        GERMAN,
    )
    assert [(p["id"].split("/")[1], p["title"]) for p in found] == [
        (
            "1-2017-a",
            "'Als Wegzeiger hin gestellt'. Stefan Zweig liest Arthur Schnitzlers "
            "Der Weg ins Freie",
        ),
        ("1-2018-a", "Utopie"),
    ]
    assert found[1]["places"] == ["Berlin", "Boston"]


def test_a_title_may_open_and_close_with_different_marks() -> None:
    (essay,) = _publications(
        "\\\"Begegnungen mit Stefan Zweig” in ''Stefan Zweig. Im Zeugnis seiner "
        "Freunde''. Edited by Hanns Arens. München/Wien: Langen Müller Verlag, 1968, "
        "No. 45, pp. 274-280. '''Reprinted in:''' ''Der große Europäer''\n",
        "Arens, Hanns",
        GERMAN,
    )
    assert essay["title"] == "Begegnungen mit Stefan Zweig"
    assert essay["places"] == ["München", "Wien"]
    assert essay["publisher"] == "Langen Müller Verlag"


def test_a_list_that_counts_on_resumes_after_the_contents_of_a_book() -> None:
    found = _publications(
        "<lst type=bracket start=1>\n"
        "''Vögelchen. Roman''. 240p. Berlin: S. Fischer Verlag, 1919\n</lst>\n"
        "'''Contents:'''\n<lst type=bracket start=1>\n"
        "“Antworten” in [[Der große Europäer Stefan Zweig]] [1956], pp. 283-294\n"
        "</lst>\n<lst type=bracket start=2>\n"
        "“Stefan Zweigs Verhältnis zum Judentum” in ''Aufbau'' [New York], "
        "26 May 1967 [No. 5], p. 27\n</lst>\n",
        "Zweig, Friderike Maria",
        GERMAN,
    )
    assert [p["year"] for p in found] == [1919, 1967]


def test_a_text_number_is_no_issue_and_a_dated_number_is_one() -> None:
    found = _publications(
        "<lst type=bracket start=1>\n"
        '\\"Protocoles compassionnels\\" in [[Le Magazine Littéraire]] [Paris], '
        "No. 531 [May 2013], No. 3, pp. 50-51\n"
        "\\\"Zum Geleit\\\" in ''Stefan Zweig. Für ein Europa des Geistes''. "
        "Salzburg: Salzburger Druckerei, 1992, No. 1, pp. 11-12\n</lst>\n",
        "Einhorn, Juliette",
        FRENCH,
    )
    assert [p["container"].get("issue") for p in found] == ["No. 531", None]


def test_a_volume_named_with_its_author_is_still_the_host() -> None:
    (essay,) = _publications(
        "\\\"Lotte Altmann und Stefan Zweig\\\" in Angela Staberoh. ''Freitod. "
        "Frauen, die Hand an sich legen''. Aachen: Der blaue Reiter, Verlag für "
        "Philosophie, 2009, pp. 230-234\n",
        "Staberoh, Angela",
        GERMAN,
    )
    assert essay["container"]["title"] == "Freitod. Frauen, die Hand an sich legen"
    assert essay["container"]["pages"] == "230-234"


def test_a_volume_of_a_set_gives_the_year_of_the_volume() -> None:
    (essay,) = _publications(
        '\\"Stefan Zweig. Estudio crítico\\" in [[Obras completas de Stefan '
        "Zweig]] [Barcelona, 1952-1978], Vol. 1 [1955], No. 1, pp. (11)-36\n",
        "Pérez, A.",
        "Secondary Literature / Authors (Spanish)",
    )
    assert essay["year"] == 1955


def test_a_missing_year_and_place_stay_a_gap() -> None:
    (essay,) = _publications(
        '\\"Comentario I: promessas não cumpridas de um olhar estrangeiro\\" in '
        "[[Brasil, um país do futuro?]]. No. 7, pp. (137)-144\n",
        "Ryff, Tito",
        "Secondary Literature / Authors (Portuguese)",
    )
    assert "year" not in essay and "places" not in essay
    assert essay["id"] == "klawiter:publication/1-undated-a"


@pytest.mark.parametrize(
    "text",
    [
        "See: [[Berlin, Jeffrey B.]]\n",
        "[[Category:" + GERMAN + "]]",
    ],
)
def test_a_page_that_only_refers_gives_no_publication(text: str) -> None:
    assert _publications(text, "Lindken, Hans-Ulrich", GERMAN) == []
