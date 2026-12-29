"""Day and month before a year, pages that only refer, and lists of printings.

The cases quote the Wiki text of the pages they name.
"""

import pytest
from lib.publications import (
    _credits,
    cited_container,
    numbering_units,
    only_refers,
    stated_date,
)


@pytest.mark.parametrize(
    ("text", "year", "found"),
    [
        ("Presse [Wien], 31 January 1925, pp. (1)-4", "1925", ("31 January", "-01-31")),
        ("Rundschau [Berlin], 32:5 [May 1921], pp. 485", "1921", ("May", "-05")),
        ("na [Skopje], 49:507 [October, 1993]", "1993", ("October,", "-10")),
        ("Symposium [24-25 November 1981]", "1981", ("24-25 November", "-11")),
        ("Ljubljana], 28:6/7 [June/July 1999]", "1999", ("June/July", "")),
        ("World [30 March-2 April 1981]", "1981", ("30 March-2 April", "")),
        ("CA], 6:2 [Spring 1967], pp. 32-38", "1967", ("Spring", "")),
        # The calendar has no such day, so only the month is machine-readable.
        ("Presse [Wien], 31 June 1925", "1925", ("31 June", "-06")),
        ("Ciweige ji [Beijing, 2000], No. 5", "2000", None),
        ("Leipzig: Insel-Verlag, 1927, No. 4", "1927", None),
    ],
)
def test_the_date_takes_the_day_and_month_before_the_year(text, year, found):
    at = text.index(year)
    result = stated_date(text, at, at + 4)
    if found is None:
        assert result is None
        return
    (start, end), iso = result
    assert (text[start:end], iso) == (f"{found[0]} {year}", f"{year}{found[1]}")


def test_a_page_that_only_refers_names_no_printing():
    assert only_refers('"Augusto Rodin". See: Rodin, Auguste / Spanish')  # 5934
    assert only_refers('"Buchmendel". See: Book-Mendel')  # 586
    assert not only_refers(
        '"Un poeme" in Le Figaro [Paris], 17 September 1938, p. 6. See: Augenblick'
    )
    assert only_refers('"Amok" [Der Amokläufer]. See: Der Amokläufer [Translations]')
    assert only_refers(  # 6791, the year is that of the volume referred to
        '"An die Veranstalter!". See: Worte [Wien, 2019], No. 19, pp. 119-122'
    )
    assert not only_refers("Duantou yanhou [1995]. See: Duantou yanhou")  # 819


def test_a_list_below_the_title_gives_its_first_printing():
    text = (  # 6158
        '"Qianyan" [Stefan Zweig\'s foreword]:\n\nCiweige zhuanji jinghua [Guilin, '
        "1998], Vol. 1: Liu da shi [Drei Meister], No. 2, pp. 11-12\nYu mo de fendou "
        "[Taiyuan/Xi'an, 1998], No. 2, pp. 191-292"
    )
    found = cited_container(text, 1998)
    assert {k: text[slice(*v)] for k, v in found.items()} == {
        "title": "Ciweige zhuanji jinghua",
        "issue": "Vol. 1",
        "pages": "11-12",
    }
    units = numbering_units(text, *found["issue"])
    assert [(u, text[slice(*at)]) for u, at in units] == [
        ("volume", "Vol. 1"),
        ("entry", "No. 2"),
    ]


@pytest.mark.parametrize(
    ("text", "year", "found"),
    [
        (  # 1259, the text is named by its original title only
            "[Morgenlicht] in Yin xian ji. Zaonian de huahuan [Beijing 2000], No. 24, "
            "p. 31 [Translated by Yan Zhu]",
            2000,
            ("Yin xian ji. Zaonian de huahuan", "No. 24", "31"),
        ),
        (  # 7347, the volume is cited with editor and imprint
            '"Vignette" in Der klingende Garten. Edited by X. Leipzig: Verlag, 1912, p. 149',
            1912,
            ("Der klingende Garten", None, "149"),
        ),
        (  # 4022, a journal with number and date
            '"Daß jeder Krieg" in Moskauer Rundschau. Wochenschrift [Moskau/Berlin], '
            "No. 25 [22 June 1930], pp. 1-2",
            1930,
            ("Moskauer Rundschau. Wochenschrift", "No. 25", "1-2"),
        ),
        # The year of the record does not stand before the pages (1670).
        ("[Ein Brief] in Diario. Locarno: Dadò, 2009, pp. 155-158", 1917, None),
    ],
)
def test_the_volume_before_the_year_of_the_record_is_read(text, year, found):
    spans = cited_container(text, year)
    read = {k: text[slice(*v)] for k, v in spans.items()}
    parts = ("title", "issue", "pages")
    assert (tuple(read.get(k) for k in parts) if read else None) == found


@pytest.mark.parametrize(
    ("text", "number", "unit"),
    [
        # A part heading stands between the book and the number (7048, 2437).
        (
            '"X" in Das Dämonische [Würzburg, 2008], Dämonie der Geschichte, '
            "No. 9, pp. 90-106",
            "No. 9",
            "entry",
        ),
        (
            '"X" in Stefan-Zweig-Handbuch [Berlin/Boston, 2018], III. Das Werk, 10. '
            "Romane, No. 10.1, pp. 365-375",
            "No. 10.1",
            "entry",
        ),
        # A linked volume without a year (2764) and a volume with its imprint.
        ('"X" in Brasil, um país do futuro?, No. 6, pp. (119)-1', "No. 6", "entry"),
        ('"X" in Für Europa. Berlin: Knaur, 1981, No. 3, pp. 7-9', "No. 3", "entry"),
        # The bracket of the volume is mistyped in the Wiki (6224).
        (
            '"X" in Ciweige sanwen {Beijing, 2008], No. 14, pp. 90-104',
            "No. 14",
            "entry",
        ),
        # A newspaper gives its date before the number (2613).
        ('"X" in Die Zeit [Hamburg], 1 August 2013, No. 32, p. 41', "No. 32", "issue"),
    ],
)
def test_a_number_before_the_pages_counts_texts_unless_dated(text, number, unit):
    at = text.index(number)
    span = (at, at + len(number))
    assert numbering_units(text, *span) == [(unit, span)]


def test_translated_and_edited_names_two_roles():
    text = "Translated from the Russian and edited by Dirk Poldauf. Berlin"  # 2289
    assert [(c["role"], c["name"]) for c in _credits(text)] == [
        ("translator", "Dirk Poldauf"),
        ("editor", "Dirk Poldauf"),
    ]
