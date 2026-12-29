"""Authors, numbers and pages stated behind the name of a volume or journal.

The readers of ``lib.citations`` expect a number and the pages in the usual
order and notation. This module reads what they leave open, on the displayed
text and only within the statement that follows the name:

    Volume. By Author. Place: Publisher, 1970, pp. 63-68
    Volume. 2 vols. Vol. 2, pp. 529-780
    Volume [Lanzhou, 1991], No. B 16

Pages count only where they follow a number, a bracket, an imprint, an extent or
a person of the volume. Behind another phrase they belong to what it names
("Biographical sketch, p. 604", page 500).
"""

from __future__ import annotations

import re

Span = tuple[int, int]

_BRACKET = re.compile(r"\[(?!\d+\])[^\[\]\n]*\]")
# Another title, another statement or a remark ends the statement of the volume.
_END = re.compile(
    r"\n|;|\\?[\"“”]|\b(?:Reprint|Republish|See\b|Reviews?\b|Excerpts?\b|Translation\b|"
    r"Contains\b|Published\b|This (?:is|was|chapter)\b|Zweig references)|\* "
)
_LEAF = r"(?:[A-Z]{1,2} ?)?\(?\d+\)?"
_PAGES = re.compile(
    r"(?P<word>(?<![\d)])\bpp? ?[.,]{1,2}p?|\bpp(?= \d)|\bcols?\.|\bcolumns?(?= \d)) *\.?(?P<pages>"
    rf"{_LEAF}(?:[-–]{_LEAF})?(?:(?:, | & ){_LEAF}(?:[-–]{_LEAF})?(?![\d:/]| [A-Z]|p\.))*"
    r"|[ivxlc]+(?:[-–][ivxlc]+)?\b)"
)
_BEFORE_PAGES = re.compile(r"(?:^|[\]\d)]|\dp|\b(?:Vol|No)\. ?[IVXLC]+)$")
_PERSON_BEFORE_PAGES = re.compile(r"(?:^|[.\]] )[A-Z][^.]*\bby (?:[^.,\d]|\b[A-Z]\.)+$")
_NUMBER = re.compile(
    r"(?:(?P<volume>\bVol\.? ?(?:\d+|[IVXLC]+\b))(?:[:,]? ?N[or]\.? ?\d[\d/\-]*)?"
    r"|\bHeft Nr\. ?\d[\d/]*"
    r"|\bN(?:os?|r)(?:[.,] ?| )(?:\[\d+\]|(?:[A-Z] )?\d+(?:[.\-/]\d+)*|[IVXLC]+\b)"
    r"|(?<![\d:])\d+:(?:No\. ?)?\d+(?:[/\-]\d+)*)"
    r"(?=\.? ?(?:[,\[:]|$)|\. )(?!\.? of\b|:\d+:)"
)
_BY = re.compile(r"[\"”]?\.? By (?=[^\W\d_a-z])")
_NAMED = re.compile(r"[\"”](?: \[[^\[\]\n]*\])* \[By (?P<names>[^\[\]\n]+)\]")
_NAME = r"[^\W\d_a-z][^\[\]\n\"“”:]{2,40}?"
_NAMES_BEFORE = re.compile(
    rf"(?:\[\d+\][.:]? )?(?P<first>{_NAME})(?: \[[^\[\]\n]*\])? (?:and|&) "
    rf"(?P<second>{_NAME})(?: \[[^\[\]\n]*\])?\. [\"“]?"
)
_BETWEEN_NAMES = re.compile(r",? and |, | & ")


def _statement(text: str, at: int) -> str:
    """The text behind the name up to the end of its statement.

    What stands in brackets is blanked out, so a number of the series or the
    note of a reprint in there is not read.
    """
    line = text[at : text.find("\n", at) if "\n" in text[at:] else len(text)]
    line = _BRACKET.sub(lambda m: f"[{'_' * (len(m[0]) - 2)}]", line)
    # The quotation mark that closes the name itself is no end.
    end = _END.search(line, 1)
    return line[: end.start()] if end else line


def numbers_behind(text: str, at: int) -> dict[str, Span]:
    """Number ("issue") and "pages" or "columns" behind a name that ends at ``at``."""
    line, found = _statement(text, at), {}
    stop = len(line)
    if pages := _PAGES.search(line):
        lead = line[: pages.start()].rstrip(" ,.")
        if _BEFORE_PAGES.search(lead) or _PERSON_BEFORE_PAGES.search(lead):
            unit = "columns" if pages["word"].startswith("col") else "pages"
            found[unit] = pages.span("pages")
            stop = pages.start()
        else:
            # The number before such a phrase may be that of another part as well.
            return {}
    if number := _NUMBER.search(line, 0, stop):
        found["issue"] = number.span()
    return {part: (at + a, at + b) for part, (a, b) in found.items()}


def _names(text: str, start: int, end: int) -> list[Span]:
    """The names of a list such as "A, B, and C"."""
    spans, at = [], start
    for between in [*_BETWEEN_NAMES.finditer(text, start, end), None]:
        stop = between.start() if between else end
        spans.append((at, stop))
        at = between.end() if between else end
    return spans


def volume_authors(text: str, at: int) -> list[Span]:
    """The authors named by "By ..." directly behind the name of a volume."""
    if not (lead := _BY.match(text, at)):
        return []
    # An initial does not end the name ("By H. G. Wells.").
    end = re.compile(r"(?<!\b[^\W\d_])[.\[\n]| \[|$").search(text, lead.end())
    return _names(text, lead.end(), end.start())


def text_authors(text: str, title: Span) -> list[Span]:
    """The authors the source names beside the title of a text that has several.

    They stand in a bracket behind it ("[By A and B]") or open its line
    ('A and B. "Title"').
    """
    if named := _NAMED.match(text, title[1]):
        return _names(text, *named.span("names"))
    start = text.rfind("\n", 0, title[0]) + 1
    if not (lead := _NAMES_BEFORE.fullmatch(text, start, title[0])):
        return []
    return [lead.span("first"), lead.span("second")]
