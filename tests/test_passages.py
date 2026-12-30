"""A statement about another publication never describes the publication it follows.

Every text is quoted from the dump, shortened behind the passage that matters.
"""

import pytest
from lib.passages import other_passages, own_text
from lib.publications import _credit_readings


@pytest.mark.parametrize(
    "text, role, foreign, own",
    [
        # A section runs to the end of the block.
        (
            "''Igrachŭt na shakh'' [Schachnovelle]. Translated by Rumiana Khristova. 67p."
            "\n\n'''Individual Story:'''\n\n'''[2]'''. \"Igrachŭt na shakh\" in [[Igrachŭt na"
            " shakh]] [Varna, 1992], No. 1, pp. 3-78. Translated by An. Liubenova",
            "single-text",
            "An. Liubenova",
            "Rumiana Khristova",
        ),  # page 1740
        (
            "''Weib. Roman''. VIII/257(1)p. 36th impression, 1922\n\n\n"
            "'''French original:'''\n\nMagdeleine Paz. ''Femme''. VIII/308p.",
            "original",
            "VIII/308p.",
            "VIII/257(1)p.",
        ),  # page 3268
        (
            "\"A Book for the Salzburg Babbitts\" in ''Zweigheft 06'', pp. 13-15. This is a"
            " review of: Count Ferdinand Czernin. ''This Salzburg''. xvi/181p.",
            "review",
            "xvi/181p.",
            "pp. 13-15",
        ),  # page 3317
        (
            "Zweig's preface, pp. (9)-(10). An excerpt: \"Muted Voices\" in ''Free Vistas''."
            " Edited by Joseph Ishill.",
            "excerpt",
            "Joseph Ishill",
            "pp. (9)-(10)",
        ),  # page 4422
        # An aside ends, and the publication's own statement goes on.
        (
            "''Momentos estelares de la humanidad''. See: [[Sternstunden der Menschheit."
            " Vierzehn historische Miniaturen]]. Translated by Berta Vias Mahou. 306/(3)p.",
            "reference",
            "Vierzehn historische Miniaturen",
            "Translated by Berta Vias Mahou. 306/(3)p.",
        ),  # page 2877
        (
            "''Maria Stuart''. 522/(3)p. Illustrated. See: '''[1951]: S. Fischer Verlag'''"
            "\n\n*1st edition. 5,000 copies. 1949",
            "reference",
            "S. Fischer Verlag",
            "*1st edition. 5,000 copies. 1949",
        ),  # page 35
        (
            "''Conqueror of the Seas''. This is a reprint of the 1938 Viking Press edition."
            " With a new foreword by Sam Sloan. xv/335p. Illustrated.",
            "reprint",
            "1938 Viking Press",
            "With a new foreword by Sam Sloan. xv/335p.",
        ),  # page 912
        (
            "''The Royal Game''. Translated by Benjamin W. Huebsch. 17p. This is a reprint"
            ' of: "The Royal Game" [Schachnovelle. Translated by Benjamin W. Huebsch] in'
            " ''Woman's Home Companion'' [Springfield, Ohio], LXXI:3, pp. 22-23",
            "reprint",
            "Woman's Home Companion",
            "17p.",
        ),  # page 500
    ],
)
def test_a_passage_about_another_publication_has_a_role_and_an_end(
    text, role, foreign, own
):
    assert [passage.role for passage in other_passages(text)] == [role]
    kept = own_text(text)
    assert foreign not in kept
    assert own in kept
    # Every offset still addresses the source.
    assert len(kept) == len(text)
    assert kept.index(own) == text.index(own)


@pytest.mark.parametrize(
    "text",
    [
        # The opening words belong to the publication itself.
        "'''Review:''' \"Schöne Literatur\" in ''Der Bibliothekar'', p. 4",
        # "See" inside a title (page 4917)
        "''Episode am Genfer See''. Translated by A. B. 40p.",
        # The translations are part of the volume (page 6382).
        "''Gesammelte Werke''. 390p.\n\n'''Translations by Stefan Zweig'''",
        "''Marie Antoinette''. 639p. 1st and 2nd reprints. 6th reprint 2013",
    ],
)
def test_a_statement_of_its_own_stays_whole(text):
    assert other_passages(text) == []
    assert own_text(text) == text


def test_an_editor_behind_a_title_without_a_full_stop_is_read_at_his_own_place():
    # Page 6493. The editor was once read from the companion volume below.
    text = (
        "''Stars and Sand: Jewish Notes by Non-Jewish Notables'' Edited by Joseph Louis"
        " Baron. 555p. Illustrated\n\nReviews of this volume:\n\nThis is a companion"
        " volume to Candles in the Night. Edited by Joseph Louis Baron. 391p."
    )
    ((credit, spans),) = _credit_readings(own_text(text))
    assert (credit["role"], credit["name"]) == ("editor", "Joseph Louis Baron")
    assert spans["name"][0] == text.index("Joseph Louis Baron")
