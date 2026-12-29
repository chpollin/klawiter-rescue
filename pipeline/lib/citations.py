"""Citations on author pages that state no publication header.

A page of secondary literature sorted by author usually opens with a plain
citation instead of a "[1952]: Publisher, Place" line:

    "Title" [gloss] in ''Journal'' [Place], 12:3 [May 1990], pp. 1-9
    "Title" in [[Collected volume]] [Place, 1990], No. 4, pp. 1-9
    ''Title''. 253p. Place: Publisher, 1990

This module finds the citations that describe a publication of the page's
person and returns the source position of every part. It builds no record and
decides no role; ``lib.publications`` does both.

Design decisions:
- A citation counts only where a line opens with it. A line below a cue such as
  "This is a review of:" or "Reprinted in:" cites another publication, so the
  reader stops there until a number or a language heading opens the next item.
- A part the notation does not mark clearly is left out. A gap is a valid
  result, a guessed value is not.
"""

from __future__ import annotations

import re
from collections.abc import Set
from dataclasses import dataclass, field

from lib.vocabulary import LANGUAGE_MAP

Span = tuple[int, int]

_GLOSS = r"\[(?!\[)(?:[^\[\]\n]|\[[^\[\]\n]*\])*\]"
_OPEN = r'(?:\\"|"|“|”|„)'
# A title closes with the sort of mark it opened with.
_STRAIGHT = re.compile(r'\\"|"')
_CURLY = re.compile(r"[”“]")
_SEE_INSIDE = re.compile(r'(?:\\"|"|”)?\.\s+See:')
# A title takes no page reference; one that does has swallowed a citation.
_NO_TITLE = re.compile(r"\bpp?\.\s*\(?\d")
_GLOSSED = re.compile(r'(?:\\"|"|”)\s+\[')
_LEAD = re.compile(r"(?:<lst[^>]*>)?[\s:*#]*")
_NUMBER = re.compile(
    r"(?:''')?\[(?:\d+|[IVX]+)\](?:\.\s*\d{4}(?='''))?(?:''')?\s*\.?(?:''')?\s*\.?\s*"
)
# A list that counts on after an indented block resumes the person's texts.
_RESUMED = re.compile(r"<lst[^>]*start=[\\\"]*(?:[2-9]|\d{2,})\b")
_OWN_TEXTS = re.compile(r"(?:'''|=+)\s*Secondary\b")
# What may stand between a title and its host: a translation of the title in
# brackets, and who translated or introduced the text.
_BETWEEN = re.compile(
    rf"(?:\s*{_GLOSS})*\s*[.,]?"
    r"(?:\s*(?:Translated|Edited|Compiled|Proofread|Introduced|Interview|"
    r"Foreword|Illustrated|Photographs?)\b[^\n\"“”]{0,200}?)?"
    r"(?:\s+|(?<=[\"”\]]))in:?\s+(?:the\s+)?"
    # The author of the volume may stand before it.
    r"(?:(?:his |her |[^\W\d_a-z][^\n\"“”'\[\]:]{2,60}\.\s+)(?=''))?"
    r"(?:''(?!')(?P<italic>[^\n]+?)''(?!')"
    r"|\[\[(?P<link>(?:[^\[\]\n]|\[[^\[\]\n]*\])+)\]\]"
    r"|(?P<plain>[^\W\d_][^\[\]\n\\\"“”:]{1,80}?)(?=\s*\[))"
)
_ITALIC_TITLE = re.compile(
    r"(?P<mark>'''''|''(?!'))(?P<title>[^\n]+?)(?P=mark)(?!'(?!'))"
)
_LANGUAGE_WORD = "|".join(map(re.escape, LANGUAGE_MAP))
_LANGUAGE = re.compile(
    rf"(?:''')?\s*(?:{_LANGUAGE_WORD})(?:/[A-Z]\w+)?\s*:?\s*(?:''')?\s*:?"
)
_HEADING = re.compile(r"'''[^'\n].*'''\s*:?|[^\n]+:")
_ONLINE = re.compile(r"[^\n]*\bonline\b[^\n]*:", re.IGNORECASE)
_URL_LINE = re.compile(r"\s*<?(?P<url>https?://[^\s<>\]]+)")
_ABOUT_ANOTHER = re.compile(r"This is an? (?:\w+ )?(?:review|translation|excerpt)\b")
_REFERENCE = re.compile(r"(?:''')?\s*See\b")
# The statement of a publication ends where its history or its contents begin.
_STOP = re.compile(
    r"(?:(?<=[.\])?\d])|(?<=['”\"]))\s+(?='''|(?:See|Re(?:printed|published|"
    r"broadcast|issued)|Original(?:ly)?|A (?:corrected|retelling)|"
    r"This is|This was|On the same page|Contains|"
    r"An? (?:expanded|abridged|review|Spanish|German)|Also|Zweig references|"
    r"Stefan Zweig references|Translation(?! by\b)|Review of|Quotations|Excerpts?|Includes|"
    rf"Published online|(?:{_LANGUAGE_WORD}|American|British) "
    r"(?:translation|version|edition|original))\b)"
)
_YEAR = re.compile(r"(?<![\d.:/-])(1[89]\d\d|20[0-3]\d)(?!\d|p\.|:\d)")
# A set that ran over several years, and the bracket that dates one volume.
_RANGE_TAIL = re.compile(r"\s*[-–/]\s*\d{2,4}\b")
_BRACKET_YEAR = re.compile(r"\[[^\[\]\n]*?((?:1[89]|20)\d\d)\]")
_NUMERAL = re.compile(r"(?:Nos?|Vol|Issue|pp?|Heft|Nr)\.?\s*[\d/\-–]*$")
_PLACE = r"(?:St\. )?[^\W\d_][^\[\]\d,/;:.]{1,40}"
_REGION = r"(?:,\s?(?:[^\W\d_][^\[\]\d,/;:.]{1,30}|D\.\s?[CF]\.)\.?)?"
_PLACES = re.compile(
    rf"\[(?P<places>{_PLACE}{_REGION}(?:\s*/\s*{_PLACE}{_REGION})*)"
    r"(?P<year>,?\s*(?:ca\.\s*)?\d{4}(?:\s*[-–/]\s*\d{2,4})*)?"
    # The place and year of a second printing ("[Aalborg 1949 and København
    # 1954]", page 479) are its own.
    rf"(?(year)(?:\s+and\s+{_PLACE}\d{{4}})?)\]"
)
_NEXT_BRACKET = re.compile(rf"\s*({_GLOSS})")
# A body, a medium or a place the source itself doubts.
_NO_PLACE = re.compile(
    r"\?|\b(?:online|website|blog|forum|Universit\w+|Verband|Association|Verlag|Society|"
    r"Gesellschaft|supplement)\b|\w+forum\b",
    re.IGNORECASE,
)
_NOTE = r"(?:\s*\[[^\[\]\n\d]*\])?"
_TOWNS = rf"{_PLACE}(?: et al\.)?{_REGION}{_REGION}(?:\s*/\s*{_PLACE})*"
_HOUSE = rf"[^\[\]\n:]{{2,90}}?{_NOTE}"
_IMPRINT = re.compile(
    rf"(?<=[.\])'\"”])\s+\(?(?P<place>{_TOWNS})\)?{_NOTE}:\s+(?P<publisher>{_HOUSE})"
    rf"(?:\s+/\s+(?P<place2>{_TOWNS}):\s+(?P<publisher2>{_HOUSE}))?"
    r",\s*[\[(]?(?:ca\.\s*)?(?P<year>(?:1[89]|20)\d\d)(?!\d)"
)
_THESIS = re.compile(
    r"\b(?:dissertation|thesis|Diplomarbeit|Masterarbeit|Seminararbeit|"
    r"Hausarbeit|Magisterarbeit|C-Aufsatz|Habilitationsschrift|Staatsexamensarbeit)\b",
    re.IGNORECASE,
)
PAGES_RE = re.compile(
    # "Op. 9" (page 3278), "509p. 4th edition" (page 2408) and the pages of a preface
    # in brackets (page 2303) are none of the text. "ppp." is a slip (page 2204).
    r",?\s*(?<![\w\[)])p{1,3}\.\s*(?!\d{1,2} [A-Z][a-z]+ \d{4})"
    # A newspaper counts its sections by letters ("pp. A15-A20", page 1969).
    r"(?P<pages>[A-Z]{1,2}\d+(?:[-–][A-Z]{0,2}\d+)?"
    r"|\(?(?:\d|[ivxlc]+\b|[IVXLC]+\b)[\d()ivxlcIVXLC\-–]*"
    # "pp. 21, 23, 26-28" (page 6962)
    r"(?:, \(?\d{1,3}\)?(?:[-–]\(?\d{1,4}\)?)?(?![\d:/]| [A-Z]|p\.))*)"
)
ISSUE_RE = re.compile(
    r"[\s,\[](?P<issue>(?:(?P<volume>Vol\.?\s*(?:\d+|[IVXLC]+\b))(?!\d| of)[,:]?\s*)?"
    r"N(?:os?|rs?)(?:\.\s*|(?<=\d: No)\s)(?:\d{1,3}(?:\.\d+)+|\d{1,3},\d(?=, pp)|\d[\d/\-–]*)(?! above)"
    r"|Vol\.?\s*\d+(?!\d| of)"
    # A Roman volume or a bare number counts where its date and the pages follow, at
    # which a search for the number ends ("Vol. IV [June 2015]", page 3816; "36 [1992]",
    # page 1640).
    r"|(?:Vol\.\s*[IVXLC]+(?::\s?No\. \d+)?|(?<=, )\d{1,3}(?:/\d{1,3})?)(?= \[(?:[^\[\]\n]{0,30} )?\d{4}\](?:,? pp?\.|$))"
    # "19:05-19:30" is the time of a broadcast (page 6804).
    r"|\d+:(?:(?<!\d{4}:)\s)?\d[\d/\-–]*(?![\d/\-–:]))"
)
_PUBLISHED_BY = re.compile(
    r"\bPublished by (?:the\s+)?(?P<publisher>[^\W\d_][^\[\],\n]+?)\s*(?=\[|,|$)"
)
_PARTS = ("title", "year", "host", "publisher", "publisher2", "issue", "pages")


@dataclass
class Citation:
    """The parts of one citation as spans of the page text."""

    start: int
    end: int
    title: Span
    year: Span | None = None
    host: Span | None = None
    places: list[Span] = field(default_factory=list)
    publisher: Span | None = None
    publisher2: Span | None = None
    issue: Span | None = None
    pages: Span | None = None
    online: Span | None = None

    def shifted(self, by: int) -> Citation:
        """The same citation at its position in the page."""
        for name in _PARTS:
            if span := getattr(self, name):
                setattr(self, name, (span[0] + by, span[1] + by))
        self.places = [(left + by, right + by) for left, right in self.places]
        self.start, self.end = self.start + by, self.end + by
        return self


def _closing(mark: str) -> re.Pattern[str]:
    return _STRAIGHT if '"' in mark else _CURLY


def _article(line: str) -> tuple[Span, re.Match] | None:
    """A title and the host it stands in."""
    opening = re.match(_OPEN, line)
    if not opening:
        italic = _ITALIC_TITLE.match(line)
        found = italic and _BETWEEN.match(line, italic.end())
        return (italic.span("title"), found) if found else None
    same = _closing(opening[0])
    other = _CURLY if same is _STRAIGHT else _STRAIGHT
    # Quotation marks inside a title come in pairs. Some titles open with one
    # sort of mark and close with the other, some lack a mark of a pair.
    for marks, paired in ((same, True), (other, True), (same, False)):
        for inner, close in enumerate(marks.finditer(line, opening.end())):
            found = _BETWEEN.match(line, close.end())
            if not found or (paired and inner % 2) or close.start() == opening.end():
                continue
            # '"Présentation". See: "La Gouvernante" in [[...]]' names the
            # text it introduces between its own title and the host.
            see = _SEE_INSIDE.search(line, opening.end(), close.start())
            title = opening.end(), see.start() if see else close.start()
            if not paired and (glossed := _GLOSSED.search(line, *title)):
                title = title[0], glossed.start()
            return None if _NO_TITLE.search(line, *title) else (title, found)
    # A title nobody closed ends before its translation in brackets.
    for gloss in re.finditer(r"\s+(?=\[)", line[opening.end() :]):
        at = opening.end() + gloss.start()
        if found := _BETWEEN.match(line, at):
            doubled = re.match(_OPEN, line[opening.end() : at])
            title = opening.end() + (doubled.end() if doubled else 0), at
            return None if _NO_TITLE.search(line, *title) else (title, found)
    return None


def article_title(line: str) -> tuple[Span, str] | None:
    """The span of an article's title and the host text behind it."""
    found = _article(line)
    return (found[0], line[found[1].end() :]) if found else None


def _year(line: str, start: int, end: int) -> Span | None:
    for match in _YEAR.finditer(line, start, end):
        if not _NUMERAL.search(line[start : match.start()]):
            return match.span(1)
    return None


def _names(start: int, text: str) -> list[Span]:
    """The spans of names separated by slashes."""
    spans = []
    for name in re.finditer(r"[^/]+", text):
        if stripped := name[0].strip():
            left = start + name.start() + name[0].index(stripped)
            # "(Moskva)" leaves one bracket at the name it encloses.
            if stripped.endswith(")") and "(" not in stripped:
                stripped = stripped[:-1]
            spans.append((left, left + len(stripped)))
    return spans


def _imprint(line: str, start: int, end: int, cite: Citation) -> bool:
    """Read 'Place: Publisher, 1990', also with a second imprint after a slash."""
    match = _IMPRINT.search(line, start, end)
    # "Chair: Professor N. N. 385p. University, 1981" names no publisher.
    if not match or re.search(r"\dp\.", match["publisher"]):
        return False
    cite.places = _names(match.start("place"), match["place"])
    cite.publisher, cite.year = match.span("publisher"), match.span("year")
    if match["place2"]:
        cite.places += _names(match.start("place2"), match["place2"])
        cite.publisher2 = match.span("publisher2")
    return True


def _bracket_places(
    line: str, start: int, end: int, cite: Citation, linked: bool, attested: set[str]
) -> None:
    """Read the place a host is distinguished by, '[Paris]' or '[Paris, 1999]'."""
    at, found = start, None
    while match := _NEXT_BRACKET.match(line, at, end):
        place = _PLACES.fullmatch(match[1])
        # The last bracket wins, because a translated title stands before it. A
        # linked volume needs a year or a known place to tell it from a gloss.
        if place and linked and not place["year"]:
            known = re.split(r"\s*/\s*", place["places"])
            place = place if all(name in attested for name in known) else None
        if place or not re.search(r"\d", match[1]):
            found = (match.start(1), place) if place else None
        at = match.end()
    if not found:
        return
    offset, place = found
    if place["year"]:
        digits = re.search(r"\d{4}", place["year"])
        left = offset + place.start("year") + digits.start()
        cite.year = (left, left + 4)
    for left, right in _names(offset + place.start("places"), place["places"]):
        head, comma, tail = line[left:right].partition(", ")
        if comma and head in attested and _NO_PLACE.search(tail):
            # "[Bonn, Deutsch-Brasilianische Gesellschaft]" adds the body.
            comma, right = "", left + len(head)
        if _NO_PLACE.search(line[left:right]):
            continue
        # A gloss ("[The Pyramids]") looks like a place nobody has attested.
        if head not in attested and " and " in head:
            continue
        if head not in attested and re.match(r"[^\W\d_A-Z]|The (?!Hague)", head):
            if not head[0].isupper() or head.startswith("The "):
                continue
        if comma and head not in attested and len(tail.rstrip(".")) > 2:
            # "[Pirckheimer-Gesellschaft, Wiesbaden]" names a body first.
            if tail not in attested:
                continue
            left = right - len(tail)
        elif not comma and len(head.split()) > 3 and head not in attested:
            continue
        cite.places.append((left, right))


# A state or country behind a town ("[Dunkirk, N. Y.]", page 2517).
_REGION_NAME = re.compile(
    r"(?:[A-Z]{2}|[A-Z]\. ?[A-Z]\.|England|Scotland|Ireland|South Africa|Australia|"
    r"New Zealand|Canada|Egypt|Cyprus|Jordan|Israel|India|Germany|Switzerland|"
    r"Ukraine|Slovenia|California|Essex|Rheinland|East Java|Central Java|"
    r"Iraqi Kurdistan|A Coruña)\.?"
)
# What may stand between a title and its bracket: a volume or issue number.
_TOWN_BRACKET = re.compile(
    r"(?:, Vol\. \d+| \d{2}|\.|,)? ?"
    r"(?:\[(?P<square>[^\[\]\n{}]+?)(?:[\]}]|(?=, (?:No|pp?)\.))|\((?P<round>[^()\n]+)\))"
)
_NAME_PART = re.compile(r"[^,.\s][^,.]*(?:\. ?[A-Z]\.)?")
_TOWN_NAME = re.compile(r"[^\W\d_a-z][^\W\d_A-Z][\w'’ -]*")
_ONE_TOWN = re.compile(r"[^\W\d_a-z][\w'’-]+(?: [A-Z][\w-]+)?")
_NUMBER_BEHIND = re.compile(r",? ?(?:\d+:|Vol\. ?\d|Nos?\. ?\d|\d{1,2} [A-Z])")
_MONTH_NAME = re.compile(
    r"January|February|March|April|May|June|July|August|Septem|Octo"
)


def _town(bracket: str, attested: Set[str], behind: str) -> Span | None:
    """The town one bracket names beside a body, a region or a date."""
    body = re.sub(r"(?:,? \d{4}(?:[-/ ].*)?|,? et al\.)$", "", bracket)
    if "?" in body:
        return None
    dated, at = len(body) < len(bracket) and bracket[-1].isdigit(), 0
    if label := re.match(r"([^:]+): ", body):
        # "[Berlin: Walter de Gruyter GmbH]", "[Editorial Offices: Washington, D.C.]"
        if label[1] in attested:
            body = label[1]
        else:
            at, body, behind = label.end(), body[label.end() :], ""
    known = [name.strip() in attested for name in body.split("/")]
    if all(known) or (dated and any(known)):
        return at, at + len(body)
    if "/" in body:
        return None
    parts = [match.span() for match in _NAME_PART.finditer(body)]
    names = [body[slice(*part)] for part in parts]
    for i, name in enumerate(names):
        region = i + 1 < len(names) and _REGION_NAME.fullmatch(names[i + 1])
        plain = (
            _TOWN_NAME.fullmatch(name)
            and not _NO_PLACE.search(name)
            and not _REGION_NAME.fullmatch(name)
        )
        # "[Springer Verlag, Heidelberg]" names the body first.
        after_body = i and i == len(names) - 1 and _NO_PLACE.search(names[i - 1])
        if (
            name in attested
            or (plain and region and len(name.split()) < 4)
            or (plain and after_body and " " not in name)
        ):
            return at + parts[i][0], at + parts[i + 1 if region else i][1]
    alone = _ONE_TOWN.fullmatch(body) and not _NO_PLACE.search(body)
    if alone and _NUMBER_BEHIND.match(behind) and not _MONTH_NAME.match(body):
        return at, at + len(body)
    return None


def bracket_town(text: str, at: int, attested: Set[str]) -> Span | None:
    """The town in the brackets behind the title of a volume or journal.

    Read where the stricter reading of a citation finds none, on the displayed
    text. The last bracket that names one wins, because a translated title
    stands before it; a bracket the source doubts ("[Jakarta?]") names none.
    """
    found = None
    while match := _TOWN_BRACKET.match(text, at):
        group = "square" if match["square"] else "round"
        at = match.end()
        if town := _town(match[group], attested, text[at : at + 20]):
            found = match.start(group) + town[0], match.start(group) + town[1]
        elif re.search(r"\d{4}", match[group]):
            break
    return found


def _read_article(
    line: str, title: Span, host: re.Match, attested: set[str]
) -> Citation | None:
    name = next(key for key in ("italic", "link", "plain") if host[key])
    stop = _STOP.search(line, host.end())
    end = stop.start() if stop else len(line)
    cite = Citation(0, end, title, host=host.span(name))
    if name == "link" and "|" in host["link"]:
        cite.host = (host.start(name), host.start(name) + host["link"].index("|"))
    imprint = _imprint(line, host.end(), end, cite)
    if not imprint:
        _bracket_places(line, host.end(), end, cite, name == "link", attested)
        cite.year = cite.year or _year(line, host.end(), end)
        if publisher := _PUBLISHED_BY.search(line, host.end(), end):
            cite.publisher = publisher.span("publisher")
    if cite.year and _RANGE_TAIL.match(line, cite.year[1]):
        dated = _BRACKET_YEAR.search(line, cite.year[1], end)
        cite.year = dated.span(1) if dated else cite.year
    pages = PAGES_RE.search(line, host.end(), end)
    cite.pages = pages.span("pages") if pages else None
    issue = ISSUE_RE.search(line, host.end(), pages.start() if pages else end)
    if issue:
        cite.issue = issue.span("issue")
    # A host without date, place or pages is mentioned, not cited.
    return cite if cite.year or cite.places or cite.pages else None


def _read_book(line: str) -> Citation | None:
    if italic := _ITALIC_TITLE.match(line):
        span, after = italic.span("title"), italic.end()
    elif opening := re.match(_OPEN, line):
        close = _closing(opening[0]).search(line, opening.end())
        if not close:
            return None
        span, after = (opening.end(), close.start()), close.end()
    else:
        return None
    stop = _STOP.search(line, after)
    end = stop.start() if stop else len(line)
    cite = Citation(0, end, span)
    if _imprint(line, after, end, cite):
        return cite
    if _THESIS.search(line, after, end):
        # A thesis names its university, which is no publisher.
        cite.year = _year(line, after, end)
    return cite if cite.year else None


def read_citation(line: str, attested: set[str]) -> Citation | None:
    """Read the citation a line opens with, positions relative to the line."""
    if article := _article(line):
        return _read_article(line, *article, attested)
    return _read_book(line)


def _named_first(line: str, person: str) -> int:
    """Length of the author's name where a citation repeats it at the start."""
    surname = re.split(r"[,\s]", person.strip())[0].lower()
    match = re.match(
        r":?\s*(?:[^\"“'\[\]\\\n]|'(?!')){2,70}?[.,:]\s+(?=''|\\\"|“)", line
    )
    return match.end() if match and surname and surname in match[0].lower() else 0


def read_citations(text: str, person: str, attested: set[str]) -> list[Citation]:
    """Every publication an author page without headers cites as its person's."""
    found: list[Citation] = []
    is_open, numbered, listed, online = True, False, False, False
    under_heading = False
    for row in re.finditer(r"[^\n]+", text):
        raw = row[0]
        listed = listed or "<lst" in raw
        if _RESUMED.search(raw) and not under_heading:
            is_open = True
        lead = _LEAD.match(raw).end()
        line, offset = raw[lead:], row.start() + lead
        if number := _NUMBER.match(line):
            # Numbers that start below a cue count the works a review discusses.
            is_open = is_open or numbered or not found
            numbered = numbered or is_open
            line, offset = line[number.end() :], offset + number.end()
        elif numbered and not listed:
            is_open = False
        bare = line.strip()
        if not bare or bare.startswith(("[[Category:", "{{", "</lst>")):
            pass
        elif _LANGUAGE.fullmatch(bare) or _OWN_TEXTS.match(bare):
            is_open, numbered, online = True, False, False
        elif _ONLINE.fullmatch(bare):
            online = True
        elif url := _URL_LINE.match(line):
            last = found[-1] if found else None
            # Only the address directly below the citation is its own.
            if online and last and not last.online:
                between = text[last.end : row.start()]
                if len(re.findall(r"\n[^\n]*\S", between)) <= 1:
                    last.online = (offset + url.start("url"), offset + url.end("url"))
            online = False
        elif _ABOUT_ANOTHER.match(bare) or (
            _HEADING.fullmatch(bare) and not _article(line)
        ):
            is_open = online = False
        elif is_open and not _REFERENCE.match(line):
            online = False
            skip = _named_first(line, person)
            if cite := read_citation(line[skip:], attested):
                found.append(cite.shifted(offset + skip))
        if bare:
            under_heading = bool(_HEADING.fullmatch(bare))
        listed = listed and "</lst>" not in raw
    return found
