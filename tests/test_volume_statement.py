"""Authors, numbers and pages stated behind the name of a volume or journal.

The cases quote the entries they name.
"""

import pytest
from lib.citations import ISSUE_RE, PAGES_RE
from lib.publications import numbering_units
from lib.volume_statement import numbers_behind, text_authors, volume_authors


@pytest.mark.parametrize(
    ("behind", "found"),
    [
        (". 2 vols. Vol. 2, pp. 529-780", {"issue": "Vol. 2", "pages": "529-780"}),
        (
            ". Edited by Gotthart Wunberg. 2 vols. Tübingen: Niemeyer Verlag, 1976, "
            "Vol. 2, pp. 1154-1157",
            {"issue": "Vol. 2", "pages": "1154-1157"},
        ),
        (
            " [Berlin], 70:46 [16 November 1901], cols. 1094-1097",
            {"issue": "70:46", "columns": "1094-1097"},
        ),
        (
            ". Jerusalem: Encyclopedia Judaica, 1971-1972, Vol. 16 [1971], "
            "columns 1248-1249. Contains a photograph",
            {"issue": "Vol. 16", "columns": "1248-1249"},
        ),
        (" [Lanzhou, 1991], No. B 16", {"issue": "No. B 16"}),
        (
            " [Toulouse/Paris, 2018], No. V, pp. 37-(540",
            {"issue": "No. V", "pages": "37-(540"},
        ),
        (
            ". Selected with an introduction by Rolf L. Temming, pp. 137-151",
            {"pages": "137-151"},
        ),
        (
            " [Leiden Daily] [Leiden], Vol. 79 No. 24011 [7 July 1938], pp. 4 & 8",
            {"issue": "Vol. 79 No. 24011", "pages": "4 & 8"},
        ),
        # The number of the series and the pages of another part are not those of the text.
        (
            ', pp. 1-16. Translated by L. Ye. [Series: Sanlian, No. 2]. "Dank", p. 3',
            {"pages": "1-16"},
        ),
        (". Edited by H. Lieberman. 707p. Biographical sketch, p. 604", {}),
        (". Printed in Freiburg. (54)p. 24 portraits [2016]", {}),
        (" [Berlin], 7 November 1926. Reprinted in: Welttheater, No. 3, p. 9", {}),
    ],
)
def test_number_and_pages_behind_the_name(behind, found) -> None:
    text = f"“Text” in Volume{behind}"
    at = text.index("Volume") + len("Volume")
    read = {k: text[slice(*v)] for k, v in numbers_behind(text, at).items()}
    assert read == found


@pytest.mark.parametrize(
    ("behind", "names"),
    [
        (". By Hans Bunge. Afterword by Stephan Hermlin. München", ["Hans Bunge"]),
        (
            ". By Isaak Maksovich Linder and Vladimir Isaakovich Linder. Translated by",
            ["Isaak Maksovich Linder", "Vladimir Isaakovich Linder"],
        ),
        (". Edited by Bernhard Spies. 253p.", []),
        (" [Berlin], 7 November 1926. Reprinted in: X. By Oskar Fontana", []),
    ],
)
def test_the_author_of_a_volume_stands_directly_behind_it(behind, names) -> None:
    assert [behind[a:b] for a, b in volume_authors(behind, 0)] == names


@pytest.mark.parametrize(
    ("line", "names"),
    [
        (
            '"Nachwort" [Afterword] [By Arturo Larcati, Klemens Renoldner, and Martina '
            "Wörgötter] in X",
            ["Arturo Larcati", "Klemens Renoldner", "Martina Wörgötter"],
        ),
        (
            'Donald G. Daviau and Harvey I. Dunkle. "Nachwort" in Monatshefte',
            ["Donald G. Daviau", "Harvey I. Dunkle"],
        ),
        ('Review by Eric Ormsby. "Nachwort" in X', []),
        ('"Nachwort" [Translated by Harry Zohn] in X', []),
    ],
)
def test_several_authors_of_a_text(line, names) -> None:
    at = line.index("Nachwort")
    spans = text_authors(line, (at, at + len("Nachwort")))
    assert [line[a:b] for a, b in spans] == names


@pytest.mark.parametrize(
    ("text", "pages"),
    [
        (". xi/509p. 4th edition. Paris: Gallimard, 1948, pp. 195-197", "195-197"),
        (". Op. 9. 84p. New York, 1905, pp. (3)-(4)", "(3)-(4)"),
        (". Preface by B. Tecchi [pp. xiii-xx]. Milano, 1967, pp. 97-106", "97-106"),
        (", No. 15, ppp. (96)-103. With reference to", "(96)-103"),
        (", No. 33, pp. 807-808, 810-1818", "807-808, 810-1818"),
    ],
)
def test_only_the_word_for_pages_opens_them(text, pages) -> None:
    assert PAGES_RE.search(text)["pages"] == pages


@pytest.mark.parametrize(
    ("text", "issue"),
    [
        (" [2005], Vol. I, No. 4, pp. 116-119", "Vol. I, No. 4"),
        (" Historische Biografien, No. 11,6, pp. 432-437", "No. 11,6"),
        (" [Chicago], Vol. 6: No 3 [21 January 1939], p. 3", "Vol. 6: No 3"),
        (" [Wien], 23 April 2019, 19:05-19:30 [Series]", None),
    ],
)
def test_the_whole_number_is_read(text, issue) -> None:
    found = ISSUE_RE.search(text)
    assert (found and found["issue"]) == issue


@pytest.mark.parametrize(
    ("text", "number", "units"),
    [
        (
            " [Paris], No 531 [May 2013], No. 9, pp. 61-62",
            "No. 9",
            [("issue", "No 531"), ("entry", "No. 9")],
        ),
        (
            " [Riverside, CA], 14: 3/4 [1981], No. 17, pp. 357-360",
            "14: 3/4",
            [("issue", "14: 3/4"), ("entry", "No. 17")],
        ),
        (" [Lanzhou, 1991], No. B 16", "No. B 16", [("entry", "No. B 16")]),
        (
            ". Zürich: Kindler, 1965-1972, Vol. 1 [1965], No. 1, cols. 564-565",
            "Vol. 1",
            [("volume", "Vol. 1"), ("entry", "No. 1")],
        ),
    ],
)
def test_a_text_in_an_issue_has_two_numbers(text, number, units) -> None:
    at = text.index(number)
    read = numbering_units(text, at, at + len(number))
    assert [(unit, text[slice(*span)]) for unit, span in read] == units


def test_the_author_of_the_volume_is_none_of_the_text(build_layer) -> None:
    """Pages 2302 and 2289 name the author behind the title of the volume."""
    bunge = build_layer(2302)["publications"][0]
    assert bunge["container"]["authors"] == ["Hans Bunge"]
    assert not any(c["role"] == "author" for c in bunge.get("credits", []))
    linder = build_layer(2289)["publications"]
    assert ["Isaak Maksovich Linder", "Vladimir Isaakovich Linder"] in [
        p.get("container", {}).get("authors") for p in linder
    ]


def test_a_text_on_an_author_page_names_its_other_author(build_layer) -> None:
    texts = build_layer(2788)["publications"]
    credits = [c for p in texts for c in p.get("credits", [])]
    named = [c["name"] for c in credits if c["role"] == "author"]
    assert named == ["Harvey I. Dunkle"]


@pytest.mark.parametrize(
    ("page", "publication"),
    # A reprint, an excerpt, a condensed version and a review of the book.
    [
        (500, "500-1944-a"),
        (4422, "4422-1938-a"),
        (4161, "4161-1933-a"),
        (36, "36-1932-a"),
    ],
)
def test_the_volume_of_another_text_is_none_of_the_book(
    build_layer, page, publication
) -> None:
    found = {p["id"]: p for p in build_layer(page)["publications"]}
    assert "container" not in found[f"klawiter:publication/{publication}"]


def test_the_columns_of_a_volume_stand_without_the_pages_of_the_next(
    build_layer,
) -> None:
    """Page 3718: "Vol. 6 [1972], No. 5, cols. 879-880. Ergänzungsband A-Z [1974], No. 5, pp."."""
    volumes = [p.get("container", {}) for p in build_layer(3718)["publications"]]
    lexicon = next(v for v in volumes if "columns" in v)
    assert lexicon["columns"] == "879-880"
    assert "pages" not in lexicon


@pytest.mark.parametrize(
    ("page", "title"),
    [
        (2215, "Europe. Revue littéraire mensuelle"),
        (6592, "Stefan Zweig. Die geistige Einheit der Welt"),
    ],
)
def test_no_number_belongs_to_the_name_of_a_volume(build_layer, page, title) -> None:
    volumes = [p.get("container", {}) for p in build_layer(page)["publications"]]
    assert title in [v.get("title") for v in volumes]
