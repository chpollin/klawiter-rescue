"""Deterministic Work and Edition segmentation for Gate 1.

The module turns source-bound MediaWiki publication headers into proposed
Schema.org Work and Book nodes. It preserves every source slice, emits stable
source-derived identifiers, and routes ambiguous notation into review flags.
It never promotes a proposal to an expert-confirmed assertion.

The model and identifier contract come from knowledge/production-readiness.md.
The three sample pages and their independent reviews under
data/output/edition-samples/ are the regression evidence for the parser.
"""

from __future__ import annotations

import copy
import hashlib
import re
from dataclasses import dataclass
from typing import Iterable

from lib.encoding import source_value
from lib.patterns import (
    ABSENCE_MARKS,
    CORPORATE_SUFFIXES,
    EDITION_YEAR_PREFIX,
    HEADER_YEAR,
    PLACE_NAMES_STANDING_ALONE,
    PLACE_QUALIFIERS,
)
from lib.producers import EDITION_SAMPLE_DECIDER, confirms, may_confirm

# 1.6: widened bold year header grammar (ranges, lists, uncertain, reprint and
# copyright years, decades, bounds, full dates; operator decision 2026-11-29),
# body imprints on date-only headers, unnumbered '(N)p.' and multi-volume '&'
# extents. Moved edition identifiers are recorded in id-mapping.json.
ALGORITHM_VERSION = "1.6"
# Header grammar built from the shared year fragments in lib/patterns.py, so
# header years parse identically in the flat extraction and here. patterns.py
# is part of segment_editions.py's provenance code hash for this reason.
EDITION_HEADER_RE = re.compile(
    rf"^'''\s*\[{HEADER_YEAR}[\]}}]", re.MULTILINE | re.IGNORECASE
)
# Legacy header grammar of algorithm versions up to 1.5, '[YEAR]' and
# '[ca. YEAR]', used to compute the old->new identifier mapping.
LEGACY_EDITION_HEADER_RE = re.compile(
    rf"^'''\s*\[{EDITION_YEAR_PREFIX}\]", re.MULTILINE | re.IGNORECASE
)
# A year header followed only by a page locator is a heading inside a
# publication, not an edition ("'''[1911]''', p. 12" on page 3757). It still
# ends the block before it and counts under the selection rule.
LOCATOR_HEADER_RE = re.compile(
    rf"^'''\s*\[{HEADER_YEAR}[\]}}]\s*'''\s*,\s*pp?\.\s*[\d()\-–]+\s*$",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"(\d{4})")
COMPOUND_HEADER_RE = re.compile(rf"\s+/\s+(?=\[{HEADER_YEAR}[\]}}])", re.IGNORECASE)
HEADER_RE = re.compile(r"\s*\[([^\]}]*)[\]}]\s*[:.]?\s*(.*)$")
_DECADE_RE = re.compile(r"\d{4}s")
_BOUND_RE = re.compile(r"(?:pre|post)\s*\d{4}|No date indicated\.", re.IGNORECASE)
_NUMBER_RE = re.compile(r"\d+")
SERIES_RE = re.compile(r"\s*(\[[^\]]+\])\s*$")
# Multi-volume extent notation joined by '&' ("575/(1) & 469/(7)/(6)p.", page 36)
# or 'p. and ' ("960p. and 1010p.", page 75; "285/(3)p. and 528/(4)p.", page 271).
_VOL_EXTENT_PART = r"\d+(?:/\(\d+\))*"
MULTI_VOLUME_PAGE_COUNT_RE = re.compile(
    rf"(?<!\()\b({_VOL_EXTENT_PART}(?:\s*&\s*{_VOL_EXTENT_PART})+p\."
    rf"|{_VOL_EXTENT_PART}p\.(?:\s+and\s+{_VOL_EXTENT_PART}p\.)+)"
)
# Multi-section Arabic pagination joined by '/' ("8/343/9p.", page 824;
# "(1)/627/37/(1)p.", page 2525; "8/342/(1)p.", page 824). Every bare Arabic
# segment counts numbered pages; parenthesized segments stay unnumbered.
SLASH_PAGE_COUNT_RE = re.compile(
    r"(?<!\()\b(\d+(?:/\d+)+)(?:/\(\d+\))*p(?:\.|(?=[,;/\s]|$))"
)
# Edition-block page counts: N of 'N/(M)p.' is the numbered-page component,
# deliberately NOT the summed total that verify.py derives with
# lib/patterns.PARENS_PAGE_RE. Same notation, different question — kept as
# separate grammars with this pointer instead of a false unification.
STANDARD_PAGE_COUNT_RE = re.compile(
    r"(?<!\()\b(\d+)(?:p?/\(\d+\))*(?:p(?:\.|(?=[,;/\s]|$))"
    # A blank before the "p." ("343 p.", page 4135), which before a number would
    # name a page of an issue ("No. 81 p. 102").
    r"| p\.(?! ?[\d(?]))"
    # Numbered and unnumbered pages whose "p" the source left out ("192/(3).",
    # page 924).
    r"|(?<![\w/(.-])(\d{2,4})/\(\d+\)\.(?!\S)"
)
# Prefatory pages counted apart before the numbered pages, in roman numerals or
# unnumbered ("xi/237/(1)p.", page 892; "(4)/382p.", page 6416; "(xii)/266p.",
# page 3171). They belong to
# the raw extent notation; the numbered count stays the arabic one. "Vol. I/"
# names a volume, not prefatory pages.
PREFATORY_PAGES_RE = re.compile(
    r"(?:^|(?<=[\s.,;]))(?<!Vol\. )((?:(?:\(?(?:[ivxlcdm]+|[IVXLCDM]+)\)?|\(\d+\))/)+)\Z"
)
PAREN_PAGE_COUNT_RE = re.compile(r"\((\d+)\)p\.")
MALFORMED_PAGE_COUNT_RE = re.compile(r"\b(\d+)/(\d+)\)p\.")
PUBLISHER_PERIOD_RE = re.compile(
    r"\b(?:Verlag|Press|Publishing|Publishers|Éditions|Edition|Editore|Editorial)\.\s+",
    re.IGNORECASE,
)
STRUCTURAL_SECTION_RE = re.compile(
    r"^(?:'''\s*(?:Contents|Contains(?:\s+[^'\n:]{0,60})?|"
    r"[^'\n:\[\]]{1,40}\s*\[Contents\]|Anhang|Appendix(?:es)?|Photographs|"
    r"Some excerpts|Excerpts|Related topics|Translations|Original Manuscripts|"
    r"Volumes|Individual Stories|First printing|New edition|Page Proofs|German|"
    r"Note|See)\s*:?[\s']*|[ \t]*Contents\s*:[ \t]*)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class HeaderFields:
    """Source-derived fields for one edition represented in a header line."""

    year_raw: str
    year: int | None
    imprint: str | None
    imprints: tuple[Imprint, ...]
    series: str | None
    description: str | None
    flags: tuple[str, ...]
    further_years: tuple[int, ...] = ()

    @property
    def publishers(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(item.publisher for item in self.imprints if item.publisher)
        )

    @property
    def locations(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(item.place for item in self.imprints if item.place))

    @property
    def publisher(self) -> str | None:
        return self.publishers[0] if self.publishers else None

    @property
    def location(self) -> str | None:
        return self.locations[0] if self.locations else None


@dataclass(frozen=True)
class Boundary:
    """A source line that starts an edition candidate or structural section."""

    start: int
    line: str
    kind: str


def read_header_year(
    year_raw: str,
) -> tuple[int | None, tuple[int, ...], tuple[str, ...]]:
    """The primary year a header carries, its further years and its form flags.

    A range or list takes its first four-digit year as the primary anchor and
    records further years (including two-digit slash continuations such as
    '1948/49'). A decade ('1900s') or bound ('pre1969') names no single year,
    so it returns None with its flag rather than guessing one.
    """
    text = year_raw.strip()
    if _DECADE_RE.fullmatch(text):
        return None, (), ("decade-year",)
    if _BOUND_RE.match(text):
        return None, (), ("bounded-year",)
    flags: list[str] = []
    if re.match(r"ca?\.", text, re.IGNORECASE):
        flags.append("approximate-year")
    if "?" in text:
        flags.append("uncertain-year")
    years = [match.group() for match in _NUMBER_RE.finditer(text)]
    four_digit = [index for index, number in enumerate(years) if len(number) == 4]
    if not four_digit:
        return None, (), tuple(flags)
    first = four_digit[0]
    year = int(years[first])
    further: list[int] = []
    for number in years[first + 1 :]:
        if len(number) == 4:
            further.append(int(number))
        elif len(number) == 2 and "/" in text:
            further.append(int(years[first][:2] + number))
    if re.search(r"Reprinted", text):
        flags.append("reprint-year")
    elif re.search(r",\s*c\.?\s*\d{4}", text):
        flags.append("copyright-year")
    elif further:
        flags.append(
            "year-range" if re.search(r"\d\s*[-–]\s*\d", text) else "year-list"
        )
    return year, tuple(dict.fromkeys(further)), tuple(flags)


# Body imprints on date-only headers: "Place: Publisher, YEAR" on the header
# tail or first body line, shared by Gate 1 and the publication layer so both
# read identical imprints (2026-11-29 data review, exports.md Finding 4).
_IMPRINT_NAME = r"(?:[^:;.\n]|\.(?=\S)|(?<=\b[A-ZÀ-Þ])\.\s)+?"
_IMPRINT_PART = rf"[^\W\d_][^:;.\n\[\]]{{0,40}}:\s{_IMPRINT_NAME}"
_IMPRINT_CHAIN = (
    rf"(?:^|(?<=[.;]\s))(?P<chain>{_IMPRINT_PART}(?:\s+/\s+{_IMPRINT_PART})*)"
)
BODY_IMPRINT_RE = re.compile(
    rf"{_IMPRINT_CHAIN},\s*\(?(?P<year>\d{{4}})\b\)?", re.MULTILINE
)
HEADER_TAIL_IMPRINT_RE = re.compile(rf"{_IMPRINT_CHAIN}\s*\.?\s*$")
BODY_IMPRINT_PART_RE = re.compile(r"^([^\W\d_][^:\d]{0,40}?):\s*(.+)$")


def imprint_chain(chain: str) -> tuple[str | None, list[str]]:
    """Publisher and places of one 'Place: Publisher' chain."""
    parts = [
        BODY_IMPRINT_PART_RE.match(part.strip()) for part in re.split(r"\s+/\s+", chain)
    ]
    if not parts[0] or not chain[0].isupper():
        return None, []
    places = [source_value(part.group(1)) for part in parts if part]
    if any(len(place.split()) > 4 for place in places):
        return None, []
    return source_value(parts[0].group(2)), list(dict.fromkeys(places))


def body_imprint(
    block_body: str, year: str | None, header_tail: str | None = None
) -> tuple[str | None, list[str]]:
    """Publisher and places of a 'Place: Publisher, YEAR' statement at the
    header, for a header that names no imprint of its own."""
    if not year:
        return None, []
    lines = [line for line in block_body.splitlines() if line.strip()]
    candidates = [text for text in (header_tail, lines[0] if lines else None) if text]
    for text in candidates:
        for match in BODY_IMPRINT_RE.finditer(text):
            if match.group("year") != year:
                continue
            publisher, places = imprint_chain(match.group("chain"))
            if places:
                return publisher, places
    if header_tail:
        match = HEADER_TAIL_IMPRINT_RE.search(header_tail)
        if match:
            return imprint_chain(match.group("chain"))
    return None, []


def _letter_suffix(index: int) -> str:
    """Return a, b, ..., z, aa, ab for a one-based occurrence index."""
    if index < 1:
        raise ValueError("Edition occurrence index must be positive")
    letters: list[str] = []
    number = index
    while number:
        number, remainder = divmod(number - 1, 26)
        letters.append(chr(ord("a") + remainder))
    return "".join(reversed(letters))


def _split_series(value: str) -> tuple[str, str | None]:
    match = SERIES_RE.search(value)
    # A bracket after a comma is an imprint segment, the supplied place of
    # "Milliyet Yayınları, [Istanbul]" or the "[s.l.]" of "[s.n.], [s.l.]".
    # Parallel bracketed production places ("Ring-Film [Wien] / Kammerspiel-Film
    # [Hamburg]", page 3563) are co-imprint places, not a trailing series.
    if (
        not match
        or value[: match.start()].rstrip().endswith(",")
        or re.search(r"\[[^\[\]]+\]\s+/\s+[^\[]+\[[^\[\]]+\]\s*$", value)
    ):
        return value.strip(), None
    return value[: match.start()].strip(), match.group(1)


# The imprint continues after the closing bold: either the bold holds only the
# year ("'''[2010]:''' The Continuum International Publishing Group, New
# York", page 1949), or the bold imprint breaks off before a gloss and the place
# ("'''[2009]: al-Markaz al-Qawmī li-l-Tarjamah''' [National Center for
# Translation], al-Qāhirah [Cairo]", page 4216).
# A sentence after the bold is a description, not an imprint ("'''[2009]'''.
# Story read by … Berlin: Argon Verlag, 2009", page 279), so the suffix may
# open only with the colon, holds no sentence break and ends in no number. The
# period of a single capital initial is no sentence break ("'''[1983]:''' S.
# Fischer Verlag, Frankfurt am Main", page 66), as in lib/publications.py.
_IMPRINT_SUFFIX_RE = re.compile(
    r"^:?\s*(?=[^\W\d_])(?!.*'')(?!.*(?<!\b[A-ZÀ-Þ])\.\s)[^\n]*,[^\n\d]*$"
)
_GLOSS_CONTINUATION_RE = re.compile(r"^(?:\s*\[[^\[\]\n]*\])*\s*,\s*\S")
_EXTENT_IN_SUFFIX_RE = re.compile(r"\d\)?p\.")


def _continues_imprint(field_text: str, suffix: str) -> str | None:
    """The imprint text when the suffix after the bold continues it."""
    if _EXTENT_IN_SUFFIX_RE.search(suffix):
        return None
    if not field_text.strip():
        if _IMPRINT_SUFFIX_RE.match(suffix):
            return suffix.lstrip(":").strip()
        return None
    if field_text.rstrip().endswith(",") or _GLOSS_CONTINUATION_RE.match(suffix):
        joiner = "" if suffix.lstrip().startswith(",") else " "
        return f"{field_text.strip()}{joiner}{suffix.strip()}"
    return None


@dataclass(frozen=True)
class Imprint:
    """One publisher and place pair of a header, both in source wording."""

    publisher: str | None
    place: str | None
    resolved: bool


def protected_mask(text: str) -> list[bool]:
    """Mark the characters inside balanced brackets or paired quotation marks.

    A comma or separator there belongs to a name ("Izdatel'stvo \\"Mir knigi,
    Literatura\\"", "[Pune, formerly Poona]") and never splits the imprint. An
    opener without its closer protects nothing, so one stray bracket cannot
    swallow the rest of the header.
    """
    mask = [False] * len(text)
    stack: list[int] = []
    for index, char in enumerate(text):
        if char in "[(":
            stack.append(index)
        elif char in "])" and stack:
            start = stack.pop()
            for position in range(start, index + 1):
                mask[position] = True
    for opener, closer in (('"', '"'), ("“", "”"), ("„", "“")):
        start = text.find(opener)
        while start >= 0:
            end = text.find(closer, start + 1)
            if end < 0:
                break
            for position in range(start, end + 1):
                mask[position] = True
            start = text.find(opener, end + 1)
    return mask


def _cuts(text: str, pattern: re.Pattern[str], mask: list[bool]) -> list[re.Match]:
    return [match for match in pattern.finditer(text) if not mask[match.start()]]


def _segments(text: str) -> list[tuple[int, int]]:
    """Spans of the comma segments of one imprint, outside protected regions."""
    mask = protected_mask(text)
    spans = []
    start = 0
    for index, char in enumerate(text):
        if char == "," and not mask[index]:
            spans.append((start, index))
            start = index + 1
    spans.append((start, len(text)))
    return [
        (start + len(text[start:end]) - len(text[start:end].lstrip()), end)
        for start, end in spans
        if text[start:end].strip()
    ]


def _segment_text(text: str, span: tuple[int, int]) -> str:
    return text[span[0] : span[1]].strip()


def _is_qualifier(segment: str) -> bool:
    if segment in PLACE_QUALIFIERS:
        return True
    # A bracket standing alone after a comma supplies the place or glosses it
    # ("Milliyet Yayınları, [Istanbul]", "ʿAṭāʾī, Tihrān, [Tehran]").
    return segment.startswith("[") and segment.endswith("]")


def _pair(text: str, *, continuation: bool = False) -> Imprint:
    """Read one publisher and its place from a single imprint statement.

    The place is the last comma segment, together with the trailing segments
    that qualify it (a state, a country, a supplied bracket). The publisher is
    everything before. The pair is resolved where the publisher is one segment
    once its legal-form suffixes are joined to it; otherwise the boundary
    between a publisher name with commas and a place hierarchy stays open.
    """
    spans = _segments(text)
    segments = [_segment_text(text, span) for span in spans]
    if not segments:
        return Imprint(None, None, True)
    if len(segments) == 1:
        single = segments[0]
        if single in PLACE_NAMES_STANDING_ALONE:
            return Imprint(None, single, True)
        period = PUBLISHER_PERIOD_RE.search(single)
        if period:
            return Imprint(
                single[: period.end() - 2].strip() or None,
                single[period.end() :].strip() or None,
                True,
            )
        return Imprint(_present(single), None, True)
    qualifiers = 0
    while qualifiers < len(segments) - 1 and _is_qualifier(
        segments[len(segments) - 1 - qualifiers]
    ):
        qualifiers += 1
    place_index = len(segments) - 1 - qualifiers
    if qualifiers and place_index == 0:
        # "Publisher, Country" and "Place, Country" read alike; a continuation
        # after "and" has no publisher of its own, a first statement has one.
        if continuation:
            return Imprint(None, text[spans[0][0] :].strip(), False)
        place_index = 1
    place = _present(text[spans[place_index][0] :].strip().rstrip(",").strip())
    publisher_segments = segments[:place_index]
    names = [item for item in publisher_segments if item not in CORPORATE_SUFFIXES]
    publisher = _present(text[: spans[place_index][0]].strip().rstrip(",").strip())
    return Imprint(publisher, place, len(names) <= 1)


def _present(value: str | None) -> str | None:
    """A publisher or place value, or None where the source marks its absence."""
    if not value:
        return None
    cleaned = re.sub(r"'{2,3}", "", value).strip()
    if not cleaned or cleaned in ABSENCE_MARKS:
        return None
    return cleaned


# Co-imprints: "Nauka i izkustvo, Sofija / DPK St. Dobrev-Strandzhata, Varna".
# A slash counts only with space before it, so "Berlin/Darmstadt/Wien" and the
# parallel name "Trst/Trieste" stay one place.
_CO_IMPRINT_RE = re.compile(r"\s+/{1,2}\s*|;\s+")
_AND_RE = re.compile(r"(?<!,) and ")
# "Longmans, Green and Company": the word after "and" continues a firm name.
_FIRM_CONTINUATIONS = frozenset({"Company", "Co.", "Sons", "Son", "Brothers"})


def split_imprint(value: str) -> tuple[Imprint, ...]:
    """Split an imprint statement into publisher and place pairs.

    Co-imprints are separated at " / ", " // ", "; " and at an "and" that joins
    two complete statements. A part without a comma names no place and belongs
    to the publisher of the part after it ("Acantilado / Quaderns Crema, S. A.
    U., Barcelona"). Every value keeps its source wording.
    """
    text = value.strip()
    if not text:
        return ()
    mask = protected_mask(text)
    bounds = [0]
    for match in _cuts(text, _CO_IMPRINT_RE, mask):
        bounds.append(match.start())
        bounds.append(match.end())
    bounds.append(len(text))
    raw_parts = [
        (bounds[index], bounds[index + 1]) for index in range(0, len(bounds), 2)
    ]
    # Parallel bracketed places ("Ring-Film [Wien] / Kammerspiel-Film [Hamburg]",
    # page 3563): every co-imprint chunk names "Publisher [Place]" without commas.
    if len(raw_parts) >= 2 and all(
        not any(char == "," and not mask[s + i] for i, char in enumerate(text[s:e]))
        for s, e in raw_parts
    ):
        bracketed = [
            re.match(r"^(.+?)\s*\[([^\[\]]+)\]\s*$", text[s:e].strip())
            for s, e in raw_parts
        ]
        if all(bracketed):
            return tuple(
                Imprint(_present(m.group(1)), _present(m.group(2)), True)
                for m in bracketed
                if m is not None
            )
    # Merge a part without its own place into the part after it, keeping the
    # separator as the source writes it.
    parts: list[tuple[int, int]] = []
    pending: int | None = None
    for start, end in raw_parts:
        chunk = text[start:end]
        begin = pending if pending is not None else start
        if not any(char == "," and not mask[start + i] for i, char in enumerate(chunk)):
            pending = begin
            continue
        parts.append((begin, end))
        pending = None
    if pending is not None:
        # A last part without a comma continues the place before it: the
        # parallel seats of "Holger Schildts Förlag, Stockholm / Helsingfors"
        # (page 4377) form one place statement.
        if parts:
            parts[-1] = (parts[-1][0], len(text))
        else:
            parts.append((pending, len(text)))

    imprints: list[Imprint] = []
    for start, end in parts:
        statement = text[start:end]
        local_mask = mask[start:end]
        pieces = [0]
        for match in _AND_RE.finditer(statement):
            if local_mask[match.start()]:
                continue
            left = statement[pieces[-1] : match.start()]
            right = statement[match.end() :]
            right_first = right.split(",", 1)[0].split()
            if (
                "," in left
                and "," in right
                and right_first
                and right_first[0] not in _FIRM_CONTINUATIONS
            ):
                pieces.extend((match.start(), match.end()))
        pieces.append(len(statement))
        for index in range(0, len(pieces), 2):
            imprints.append(
                _pair(
                    statement[pieces[index] : pieces[index + 1]],
                    continuation=index > 0,
                )
            )
    return tuple(imprints)


def attested_place(value: str, attested: Iterable[str]) -> bool:
    """Whether the location stock attests a value, or every part of a slash
    list such as "London/New York" (page 1565)."""
    return value in attested or all(part in attested for part in value.split("/"))


def resolve_imprints(
    fields: HeaderFields, attested: Iterable[str]
) -> tuple[list[Imprint], list[str]]:
    """The header's imprint pairs read with the reviewed location stock, and
    the places of a trailing attested run.

    The string rules of split_imprint cannot tell a lone place from a lone
    publisher. A single segment the stock attests is a place ("'''[1930]:
    Oslo'''", page 5057; "Beirut", page 4101), and an undecided header whose
    trailing run of two or more segments the stock attests carries several
    places ("Nasionale Pers Beperk, Bloemfontein, Kaapstad (Capetown)", page
    4209). Gate 1 and the publication layer share this reading.
    """
    imprints = list(fields.imprints)
    segments = [" ".join(part.split()) for part in (fields.imprint or "").split(",")]
    segments = [segment for segment in segments if segment]
    run_places: list[str] = []
    if len(imprints) == 1 and not imprints[0].resolved:
        run = 0
        while run < len(segments) - 1 and segments[len(segments) - 1 - run] in attested:
            run += 1
        if run >= 2:
            imprints = [Imprint(", ".join(segments[:-run]), None, True)]
            run_places = segments[-run:]
    imprints = [
        Imprint(None, item.publisher, True)
        if item.place is None
        and item.publisher
        and attested_place(item.publisher, attested)
        else item
        for item in imprints
    ]
    return imprints, run_places


def _split_publisher_location(
    value: str,
) -> tuple[tuple[Imprint, ...], bool]:
    """The imprint pairs of a header field, and whether residue was repaired."""
    cleaned = re.sub(r"\]{2,}$", "", value).strip().rstrip("'").strip()
    normalized = cleaned != value.strip().rstrip("'").strip()
    return split_imprint(cleaned), normalized


def parse_header_line(line: str) -> list[HeaderFields]:
    """Parse one exact source header while retaining every ambiguous feature."""
    stripped = line.strip()
    body = stripped[3:].lstrip() if stripped.startswith("'''") else stripped
    if "'''" in body:
        header_text, suffix = body.split("'''", 1)
        suffix = suffix.strip() or None
        missing_close = False
    else:
        header_text = body
        suffix = None
        missing_close = True
    suffix_series = None
    if suffix and SERIES_RE.fullmatch(suffix):
        suffix_series = suffix
        suffix = None

    parts = COMPOUND_HEADER_RE.split(header_text)
    parsed: list[HeaderFields] = []
    for index, part in enumerate(parts):
        match = HEADER_RE.match(part)
        if not match:
            parsed.append(
                HeaderFields(
                    year_raw="",
                    year=None,
                    imprint=part.strip() or None,
                    imprints=(Imprint(part.strip() or None, None, True),),
                    series=None,
                    description=suffix,
                    flags=("unparsed-header",),
                )
            )
            continue

        year_raw = match.group(1).strip()
        year, further_years, year_flags = read_header_year(year_raw)
        description = suffix
        continued = None
        if suffix and index == len(parts) - 1:
            continued = _continues_imprint(match.group(2), suffix)
        if continued is not None:
            # The trailing bracket of a continued imprint glosses its place
            # ("al-Qāhirah [Cairo]"); a series never follows the bold here.
            field_text, series, description = continued, None, None
        else:
            field_text, series = _split_series(match.group(2).strip())
        series = series or suffix_series
        imprints, normalized = _split_publisher_location(field_text)
        if "," not in field_text and PUBLISHER_PERIOD_RE.search(field_text):
            normalized = True
        imprint = re.sub(r"\]{2,}$", "", field_text).strip().rstrip("'").strip()
        flags: list[str] = []
        if len(parts) > 1:
            flags.append("compound-header")
        flags.extend(year_flags)
        if year is None and not {"decade-year", "bounded-year"}.intersection(
            year_flags
        ):
            flags.append("missing-year")
        if not any(item.place for item in imprints):
            flags.append("missing-location")
        if missing_close:
            flags.append("malformed-bold-header")
        if description:
            flags.append("header-suffix")
        if series:
            flags.append("header-series")
        if normalized:
            flags.append("normalized-header-residue")
        parsed.append(
            HeaderFields(
                year_raw=year_raw,
                year=year,
                imprint=imprint or None,
                imprints=imprints,
                series=series,
                description=description,
                flags=tuple(dict.fromkeys(flags)),
                further_years=further_years,
            )
        )
    return parsed


def _boundaries(
    text: str, header_re: re.Pattern[str] = EDITION_HEADER_RE
) -> list[Boundary]:
    boundaries: list[Boundary] = []
    offset = 0
    for line_with_end in text.splitlines(keepends=True):
        line = line_with_end.rstrip("\r\n")
        if header_re.match(line):
            boundaries.append(Boundary(offset, line, "edition"))
        elif STRUCTURAL_SECTION_RE.match(line):
            boundaries.append(Boundary(offset, line, "section"))
        offset += len(line_with_end)
    if offset < len(text):
        line = text[offset:]
        if header_re.match(line):
            boundaries.append(Boundary(offset, line, "edition"))
        elif STRUCTURAL_SECTION_RE.match(line):
            boundaries.append(Boundary(offset, line, "section"))
    return boundaries


_RELATED_SECTION = re.compile(
    r"^[ \t]*(?:'''[ \t]*(?:Excerpts?|Reviews?)[ \t]*:?[ \t]*'''|This is a review of\b"
    # The later editions a page lists under one header (page 4486).
    r"|(?:''')?Subsequent editions(?:/reprints)?:)",
    re.I | re.M,
)
# A sub-volume heading inside a multi-volume set opens an individual volume's
# description, whose extent describes only that volume, not the whole set
# (pages 9, 94, 98, 783, 1925, 2506). Numbered single-volume items "[1]." stay.
_SUB_VOLUME_HEAD_RE = re.compile(
    r"^[ \t]*(?:'''[ \t]*)?(?:Vol\.?\s*(?:1|I|l)\b|Band\s*(?:1|I)\b|\[I\](?:'{3})?\.)",
    re.MULTILINE,
)


def publication_statement(text: str) -> str:
    """Keep the host and extent of a review, an excerpt or a later edition out
    of the parent record."""
    end = _RELATED_SECTION.search(text)
    return text[: end.start()] if end else text


def extent_statement(block: str) -> str:
    # A list following a title describes parts or related publications.
    # A list immediately after the imprint may contain the title itself.
    # A sub-volume heading ("Vol. 1.", "[I].") opens one volume of a set.
    text = publication_statement(block)
    newline = text.find("\n")
    if newline >= 0:
        sub_vol = _SUB_VOLUME_HEAD_RE.search(text, newline + 1)
        if sub_vol:
            text = text[: sub_vol.start()]
    before, _, _ = text.partition("<lst")
    return before if before.partition("\n")[2].strip() else text


def _page_count(
    block: str,
) -> tuple[int | None, int | None, str | None, tuple[str, ...]]:
    block = extent_statement(block)
    multi = MULTI_VOLUME_PAGE_COUNT_RE.search(block)
    if multi:
        raw_body = re.sub(r"p\.\s*$", "", multi.group(1))
        volumes = [
            part.strip()
            for part in re.split(r"\s*&\s*|p\.\s+and\s+", raw_body)
            if part.strip()
        ]
        numbered = sum(int(part.split("/")[0]) for part in volumes)
        return numbered, None, multi.group(0), ()
    slash = SLASH_PAGE_COUNT_RE.search(block)
    if slash:
        prefix = PREFATORY_PAGES_RE.search(block, 0, slash.start())
        raw = (prefix.group(1) if prefix else "") + slash.group(0)
        numbered = max(int(part) for part in slash.group(1).split("/"))
        return numbered, None, raw, ()
    standard = STANDARD_PAGE_COUNT_RE.search(block)
    if standard:
        prefix = PREFATORY_PAGES_RE.search(block, 0, standard.start())
        raw = (prefix.group(1) if prefix else "") + standard.group(0)
        return int(standard.group(1) or standard.group(2)), None, raw, ()
    parenthesized = PAREN_PAGE_COUNT_RE.search(block)
    if parenthesized:
        # '(40)p.' denotes unnumbered pages only; keep numbered empty rather
        # than counting unnumbered leaves as numbered pages.
        return (
            None,
            None,
            parenthesized.group(0),
            ("unnumbered-page-count",),
        )
    malformed = MALFORMED_PAGE_COUNT_RE.search(block)
    if malformed:
        return (
            int(malformed.group(1)),
            None,
            malformed.group(0),
            ("normalized-page-count-notation",),
        )
    return None, None, None, ()


def _one_or_all(values: tuple[str, ...]) -> str | list[str]:
    return values[0] if len(values) == 1 else list(values)


def segment_page(
    page_id: int,
    text: str,
    work_title: str,
    attested_places: Iterable[str] = frozenset(),
    header_re: re.Pattern[str] = EDITION_HEADER_RE,
) -> dict:
    """Segment one page into proposed edition nodes and exact annotations.

    Values leave the dump form (encoding.source_value), as in the publication
    layer; the header line, selectors and hashes keep it.
    """
    boundaries = _boundaries(text, header_re=header_re)
    editions: list[dict] = []
    annotations: list[dict] = []
    sections: list[dict] = []
    occurrences: dict[int | None, int] = {}

    for index, boundary in enumerate(boundaries):
        end = boundaries[index + 1].start if index + 1 < len(boundaries) else len(text)
        if boundary.kind == "section":
            sections.append(
                {
                    "heading": boundary.line.strip("' ").rstrip(":"),
                    "start": boundary.start,
                    "end": end,
                }
            )
            continue

        if LOCATOR_HEADER_RE.match(boundary.line.strip()):
            continue
        block = text[boundary.start : end]
        page_count, page_count_candidate, page_count_raw, page_flags = _page_count(
            block
        )
        block_body = (
            block[len(boundary.line) :] if block.startswith(boundary.line) else block
        )
        for fields in parse_header_line(boundary.line):
            imprints, run_places = resolve_imprints(fields, attested_places)
            publishers = tuple(
                dict.fromkeys(
                    source_value(item.publisher) for item in imprints if item.publisher
                )
            )
            locations = tuple(
                dict.fromkeys(
                    [source_value(item.place) for item in imprints if item.place]
                    + [source_value(place) for place in run_places]
                )
            )
            if not fields.imprint and not publishers and not locations:
                tail = None if "compound-header" in fields.flags else fields.description
                body_pub, body_places = body_imprint(
                    block_body,
                    str(fields.year) if fields.year is not None else None,
                    tail,
                )
                if body_pub:
                    publishers = (body_pub,)
                if body_places:
                    locations = tuple(body_places)
            occurrences[fields.year] = occurrences.get(fields.year, 0) + 1
            suffix = _letter_suffix(occurrences[fields.year])
            year_anchor = str(fields.year) if fields.year is not None else "x"
            edition_id = f"klawiter:edition/{page_id}-{year_anchor}-{suffix}"
            raw_flags = (
                flag
                for flag in (*fields.flags, *page_flags)
                if not (flag == "missing-location" and locations)
            )
            flags = list(dict.fromkeys(raw_flags))
            source_hash = hashlib.sha256(block.encode("utf-8")).hexdigest()
            edition: dict = {
                "@id": edition_id,
                "@type": "schema:Book",
                "schema:exampleOfWork": {"@id": f"klawiter:work/{page_id}"},
                "klawiter:sourcePageId": page_id,
                "klawiter:headerLine": boundary.line,
                "klawiter:yearRaw": fields.year_raw,
                "klawiter:reviewStatus": "proposed",
                "klawiter:reviewFlags": flags,
                "klawiter:sourceSliceSha256": source_hash,
            }
            if fields.year is not None:
                edition["schema:datePublished"] = str(fields.year)
            # A co-imprint names several publishers and places; the pairing
            # itself lives in the publication layer.
            if publishers:
                edition["schema:publisher"] = _one_or_all(publishers)
            if locations:
                edition["schema:locationCreated"] = _one_or_all(locations)
            if page_count is not None:
                edition["schema:numberOfPages"] = page_count
            if page_count_candidate is not None:
                edition["klawiter:pageCountCandidate"] = page_count_candidate
            if page_count_raw is not None:
                edition["klawiter:pageCountRaw"] = page_count_raw
            if fields.series:
                edition["klawiter:headerSeries"] = fields.series
            if fields.description:
                edition["schema:description"] = source_value(fields.description)
            editions.append(edition)

            annotation_id = edition_id.replace(
                "klawiter:edition/", "klawiter:annotation/"
            )
            annotations.append(
                {
                    "@id": annotation_id,
                    "@type": "oa:Annotation",
                    "oa:hasBody": {"@id": edition_id},
                    "oa:hasTarget": {
                        "@type": "oa:SpecificResource",
                        "oa:hasSource": {"@id": f"klawiter:sourceText/{page_id}"},
                        "oa:hasSelector": {
                            "@type": "oa:TextPositionSelector",
                            "oa:start": boundary.start,
                            "oa:end": end,
                        },
                    },
                }
            )

    work = {
        "@id": f"klawiter:work/{page_id}",
        "@type": "schema:CreativeWork",
        "schema:name": work_title,
        "klawiter:sourcePageId": page_id,
        "schema:workExample": [{"@id": edition["@id"]} for edition in editions],
    }
    return {
        "work": work,
        "editions": editions,
        "annotations": annotations,
        "unsegmentedSections": sections,
    }


def _resolve_claim(
    claim: dict,
    edition: dict,
    works: dict,
    annotation: dict,
    resolution: dict,
) -> dict:
    """Close a contested work binding with the recorded decision.

    The claim stays in the graph with its interpretations and review history,
    now marked resolved, so the decision can be traced and revised. The
    accepted interpretation must propose a work candidate; that candidate
    becomes a work under its stable identifier, bound to the edition, and the
    rejected readings keep their objects without a binding. Returns the new
    work node.
    """
    selected = resolution["selected_interpretation"]
    accepted = [
        item for item in claim["klawiter:interpretation"] if item["@id"] == selected
    ]
    if len(accepted) != 1:
        raise ValueError(f"Resolution selects no interpretation of {claim['@id']}")
    work_id = accepted[0]["klawiter:proposedObject"]["@id"]
    if not work_id.startswith("klawiter:work-candidate/"):
        raise ValueError(f"Resolution of {claim['@id']} selects no work candidate")
    for item in claim["klawiter:interpretation"]:
        item["klawiter:interpretationStatus"] = (
            "accepted" if item["@id"] == selected else "rejected"
        )
    claim["klawiter:claimStatus"] = "resolved"
    claim["klawiter:decisionStatus"] = resolution["decision_status"]
    basis = f"{resolution['provenance']} {resolution['basis']}"
    claim["klawiter:hasReviewAction"].append(
        {
            "@id": resolution["review_id"],
            "@type": "klawiter:ReviewAction",
            "prov:wasAssociatedWith": {"@id": resolution["decided_by"]},
            "prov:used": [
                {"@id": annotation["@id"]},
                *({"@id": source} for source in resolution["evidence"]),
            ],
            "klawiter:reviewOutcome": "confirm",
            "klawiter:reviewBasis": basis,
            "dcterms:date": resolution["decided_on"],
        }
    )
    notes = resolution.get("review_notes", [])
    if notes:
        claim["klawiter:reviewNote"] = [note["detail"] for note in notes]

    specification = resolution["work"]
    work = {
        "@id": work_id,
        "@type": "schema:CreativeWork",
        "schema:name": specification["label"],
        "schema:creator": specification["creator"],
        "schema:genre": specification["genre"],
        "schema:isBasedOn": {"@id": specification["based_on"]},
        "schema:description": specification["relation"],
        "schema:workExample": [{"@id": edition["@id"]}],
        "prov:wasDerivedFrom": {"@id": claim["@id"]},
    }
    if specification["based_on"] not in works:
        raise ValueError(
            f"Adapted work is absent from Gate 1: {specification['based_on']}"
        )
    edition["schema:exampleOfWork"] = {"@id": work_id}
    edition["schema:translationOfWork"] = [
        {"@id": source} for source in resolution["translation_of"]
    ]
    edition["klawiter:reviewStatus"] = "confirmed"
    edition["klawiter:reviewDecision"] = "confirm"
    edition["klawiter:reviewBasis"] = basis
    edition["klawiter:bindingStatus"] = "decided"
    edition["klawiter:reviewFlags"] = list(
        dict.fromkeys(
            [
                *(
                    flag
                    for flag in edition["klawiter:reviewFlags"]
                    if flag != "contested-work-identity"
                ),
                *(note["code"] for note in notes),
            ]
        )
    )
    return work


def _record_proposed_resolution(
    claim: dict, annotation: dict, resolution: dict
) -> None:
    """Keep an LLM agent's resolution of a claim as a proposal in its history.

    The claim stays open and its edition contested; the reading the agent
    selected, its basis and its review notes stay readable for the person
    who decides.
    """
    claim["klawiter:hasReviewAction"].append(
        {
            "@id": resolution["review_id"],
            "@type": "klawiter:ReviewAction",
            "prov:wasAssociatedWith": {"@id": resolution["decided_by"]},
            "prov:used": [
                {"@id": annotation["@id"]},
                *({"@id": source} for source in resolution["evidence"]),
            ],
            "klawiter:reviewOutcome": "propose",
            "klawiter:reviewBasis": (
                "Proposed by an LLM agent, no person: selects "
                f"{resolution['selected_interpretation']}. "
                f"{resolution['provenance']} {resolution['basis']}"
            ),
            "dcterms:date": resolution["decided_on"],
        }
    )
    notes = resolution.get("review_notes", [])
    if notes:
        claim["klawiter:reviewNote"] = [note["detail"] for note in notes]


def apply_review_reconciliation(
    dataset: dict, reconciliation: dict, modeling_decisions: dict
) -> dict:
    """Apply independently verified sample decisions without hiding uncertainty."""
    reviewed = copy.deepcopy(dataset)
    editions = {edition["@id"]: edition for edition in reviewed["editions"]}
    works = {work["@id"]: work for work in reviewed["works"]}
    annotations = {
        annotation["oa:hasBody"]["@id"]: annotation
        for annotation in reviewed["annotations"]
    }

    claim_specs = {
        item["edition_id"]: item
        for item in modeling_decisions.get("contested_claims", [])
    }
    contested_claims: list[dict] = []
    candidate_works: list[dict] = []

    for decision in reconciliation["case_decisions"]:
        edition_id = decision["edition_id"]
        if edition_id not in editions:
            raise ValueError(f"Reviewed edition is absent from Gate 1: {edition_id}")
        edition = editions[edition_id]
        source = decision["source"]
        annotation = annotations[edition_id]
        selector = annotation["oa:hasTarget"]["oa:hasSelector"]
        if [selector["oa:start"], selector["oa:end"]] != source["selector"]:
            raise ValueError(f"Reviewed selector changed for {edition_id}")
        if edition["klawiter:sourceSliceSha256"] != source["slice_sha256"]:
            raise ValueError(f"Reviewed source slice changed for {edition_id}")
        if edition["klawiter:headerLine"].rstrip() != source["header"].rstrip():
            raise ValueError(f"Reviewed header changed for {edition_id}")

        # The sample was decided by two agent reviewers and an LLM verifier;
        # their disposition stays as evidence, and only a person or an exact
        # rule would make the edition confirmed.
        disposition = decision["disposition"]
        if disposition == "unresolved":
            status = "contested"
        elif may_confirm(EDITION_SAMPLE_DECIDER):
            status = "confirmed"
        else:
            status = "proposed"
        edition["klawiter:reviewStatus"] = status
        edition["klawiter:reviewDecision"] = disposition
        edition["klawiter:reviewBasis"] = decision["basis"]
        if disposition == "unresolved":
            specification = claim_specs.get(edition_id)
            if specification is None:
                raise ValueError(
                    f"Unresolved edition lacks a contested-claim specification: {edition_id}"
                )
            edition["klawiter:reviewFlags"] = list(
                dict.fromkeys(
                    (*edition["klawiter:reviewFlags"], "contested-work-identity")
                )
            )
            work_binding = edition.pop("schema:exampleOfWork")
            claim_id = specification["claim_id"]
            edition["klawiter:hasContestedClaim"] = {"@id": claim_id}
            edition["klawiter:bindingStatus"] = "contested"
            work = works[work_binding["@id"]]
            work["schema:workExample"] = [
                example
                for example in work["schema:workExample"]
                if example["@id"] != edition_id
            ]

            interpretations = []
            for item in specification["interpretations"]:
                proposed_object = item["proposed_object"]
                interpretations.append(
                    {
                        "@id": item["interpretation_id"],
                        "@type": "klawiter:ClaimInterpretation",
                        "schema:name": item["label"],
                        "schema:description": item["basis"],
                        "klawiter:proposedObject": {"@id": proposed_object},
                        "klawiter:interpretationStatus": "contested",
                    }
                )
                candidate = item.get("candidate_work")
                if candidate:
                    candidate_works.append(
                        {
                            "@id": candidate["work_id"],
                            "@type": "klawiter:WorkIdentityCandidate",
                            "schema:name": candidate["label"],
                            "klawiter:identityStatus": "contested",
                            "prov:wasDerivedFrom": {"@id": annotation["@id"]},
                        }
                    )

            review_actions = []
            for reviewer, outcome in sorted(decision["reviewers"].items()):
                review_actions.append(
                    {
                        "@id": f"klawiter:review/{edition_id.rsplit('/', 1)[1]}/reviewer-{reviewer}",
                        "@type": "klawiter:ReviewAction",
                        "prov:wasAssociatedWith": {
                            "@id": f"klawiter:agent/sample-reviewer-{reviewer}"
                        },
                        "prov:used": {"@id": annotation["@id"]},
                        "klawiter:reviewOutcome": outcome,
                    }
                )
            review_actions.append(
                {
                    "@id": f"klawiter:review/{edition_id.rsplit('/', 1)[1]}/reconciliation",
                    "@type": "klawiter:ReviewAction",
                    "prov:wasAssociatedWith": {
                        "@id": "klawiter:agent/reconciliation-verifier"
                    },
                    "prov:used": [
                        {"@id": annotation["@id"]},
                        {"@id": "klawiter:evidence/sample-reconciliation"},
                    ],
                    "klawiter:reviewOutcome": "unresolved",
                    "klawiter:reviewBasis": decision["basis"],
                }
            )
            resolution = specification.get("resolution")
            decided = bool(resolution) and may_confirm(resolution["decided_by"])
            claim = {
                "@id": claim_id,
                "@type": "klawiter:ContestedClaim",
                "klawiter:claimSubject": {"@id": edition_id},
                "klawiter:claimPredicate": {"@id": specification["predicate"]},
                "klawiter:claimStatus": "contested",
                "klawiter:decisionStatus": "decided" if decided else "open",
                "klawiter:sourcePageId": edition["klawiter:sourcePageId"],
                "klawiter:sourceSliceSha256": edition["klawiter:sourceSliceSha256"],
                "oa:hasTarget": copy.deepcopy(annotation["oa:hasTarget"]),
                "prov:wasDerivedFrom": [
                    {"@id": annotation["@id"]},
                    {"@id": "klawiter:evidence/sample-reconciliation"},
                ],
                "klawiter:interpretation": interpretations,
                "klawiter:hasReviewAction": review_actions,
            }
            if resolution and not decided:
                _record_proposed_resolution(claim, annotation, resolution)
            elif resolution:
                work = _resolve_claim(claim, edition, works, annotation, resolution)
                reviewed["works"].append(work)
                works[work["@id"]] = work
                candidate_works[:] = [
                    item for item in candidate_works if item["@id"] != work["@id"]
                ]
            contested_claims.append(claim)

    carriers: list[dict] = []
    for relation in modeling_decisions["carrier_relations"]:
        edition_id = relation["edition_id"]
        edition = editions.get(edition_id)
        if edition is None:
            raise ValueError(
                f"Carrier decision references absent edition: {edition_id}"
            )
        carrier_id = relation["carrier_id"]
        edition["schema:isPartOf"] = {"@id": carrier_id}
        carriers.append(
            {
                "@id": carrier_id,
                "@type": "schema:PublicationVolume",
                "schema:name": relation["source_label"],
                "klawiter:identityScope": "source-occurrence",
                # Recorded with the agentic sample modelling; no person or
                # exact rule has confirmed the relation.
                "klawiter:reviewStatus": "proposed",
                "klawiter:sourceEdition": {"@id": edition_id},
            }
        )

    reviewed["carriers"] = carriers
    reviewed["contestedClaims"] = contested_claims
    reviewed["candidateWorks"] = candidate_works
    reviewed["klawiter:reviewEvidenceSha256"] = modeling_decisions[
        "sample_reconciliation_sha256"
    ]
    reviewed["klawiter:reviewContract"] = (
        "Agentic sample decisions are recorded within their exact selectors as "
        "proposals; only a person or an exact rule confirms an edition. Contested "
        "bindings remain explicit claims with open decisions, an LLM agent's "
        "resolution standing in their review history as a proposal."
    )
    return reviewed


def count_edition_headers(
    text: str, header_re: re.Pattern[str] = EDITION_HEADER_RE
) -> int:
    """Count source lines that satisfy the ratified edition-header rule.

    A year heading followed only by a page locator opens no publication, so it
    counts as no edition header (page 3757 sorts letters under such headings).
    """
    return sum(
        1
        for line in text.split("\n")
        if header_re.match(line) and not LOCATOR_HEADER_RE.match(line.strip())
    )


def legacy_id_mapping(
    rows: Iterable[dict[str, str]], attested_places: Iterable[str] = frozenset()
) -> list[dict]:
    """Record every edition identifier that moved between algorithm 1.5 and 1.6.

    Matches editions by (sourcePageId, selector start offset, part index within
    a compound header) between LEGACY_EDITION_HEADER_RE and EDITION_HEADER_RE.
    """
    moved: list[dict] = []
    for row in sorted(rows, key=lambda r: int(r["page_id"])):
        if row.get("page_namespace", "0") != "0":
            continue
        text = row.get("content", "")
        if count_edition_headers(text, LEGACY_EDITION_HEADER_RE) < 2:
            continue
        page_id = int(row["page_id"])
        title = row.get("page_title", "")
        old_seg = segment_page(
            page_id, text, title, attested_places, header_re=LEGACY_EDITION_HEADER_RE
        )
        new_seg = segment_page(
            page_id, text, title, attested_places, header_re=EDITION_HEADER_RE
        )

        def _index_by_anchor(seg: dict) -> dict[tuple[int, int], tuple[str, str]]:
            starts = {
                a["oa:hasBody"]["@id"]: a["oa:hasTarget"]["oa:hasSelector"]["oa:start"]
                for a in seg["annotations"]
            }
            seen: dict[int, int] = {}
            indexed: dict[tuple[int, int], tuple[str, str]] = {}
            for edition in seg["editions"]:
                start = starts[edition["@id"]]
                part = seen.get(start, 0)
                seen[start] = part + 1
                indexed[(start, part)] = (
                    edition["@id"],
                    edition["klawiter:headerLine"],
                )
            return indexed

        old_index = _index_by_anchor(old_seg)
        new_index = _index_by_anchor(new_seg)
        for anchor, (old_id, header_line) in sorted(old_index.items()):
            new_entry = new_index.get(anchor)
            if new_entry and new_entry[0] != old_id:
                moved.append(
                    {
                        "oldId": old_id,
                        "newId": new_entry[0],
                        "sourcePageId": page_id,
                        "start": anchor[0],
                        "headerLine": header_line,
                    }
                )
    return moved


def build_corpus(
    rows: Iterable[dict[str, str]], attested_places: Iterable[str] = frozenset()
) -> dict:
    """Build the deterministic Gate-1 graph for every intended source page.

    attested_places is the reviewed location stock (docs/data/locations.json)
    that tells a lone place from a lone publisher in a header.
    """
    works: list[dict] = []
    editions: list[dict] = []
    annotations: list[dict] = []
    page_summaries: list[dict] = []
    source_hasher = hashlib.sha256()

    ordered_rows = sorted(rows, key=lambda row: int(row["page_id"]))
    for row in ordered_rows:
        if row.get("page_namespace", "0") != "0":
            continue
        text = row.get("content", "")
        header_count = count_edition_headers(text)
        if header_count < 2:
            continue
        page_id = int(row["page_id"])
        result = segment_page(page_id, text, row.get("page_title", ""), attested_places)
        works.append(result["work"])
        editions.extend(result["editions"])
        annotations.extend(result["annotations"])
        source_hasher.update(f"{page_id}\0".encode("utf-8"))
        source_hasher.update(text.encode("utf-8"))
        source_hasher.update(b"\0")
        page_summaries.append(
            {
                "sourcePageId": page_id,
                "sourceTextId": int(row["text_id"]) if row.get("text_id") else None,
                "headerCount": header_count,
                "editionCount": len(result["editions"]),
                "reviewFlagCount": sum(
                    bool(edition["klawiter:reviewFlags"])
                    for edition in result["editions"]
                ),
            }
        )

    return {
        "@context": {
            "schema": "https://schema.org/",
            "klawiter": "https://chpollin.github.io/klawiter-rescue/vocab/",
            "oa": "http://www.w3.org/ns/oa#",
            "prov": "http://www.w3.org/ns/prov#",
            "dcterms": "http://purl.org/dc/terms/",
            "xsd": "http://www.w3.org/2001/XMLSchema#",
            "schema:datePublished": {"@type": "xsd:gYear"},
            # Every top-level array key must be a defined term: JSON-LD drops
            # undefined keys silently, which collapsed this dataset to 6 RDF
            # triples and made the SHACL gate validate an empty graph.
            "works": {"@id": "klawiter:works", "@container": "@set"},
            "editions": {"@id": "klawiter:editions", "@container": "@set"},
            "annotations": {"@id": "klawiter:annotations", "@container": "@set"},
            "carriers": {"@id": "klawiter:carriers", "@container": "@set"},
            "contestedClaims": {
                "@id": "klawiter:contestedClaims",
                "@container": "@set",
            },
            "candidateWorks": {
                "@id": "klawiter:candidateWorks",
                "@container": "@set",
            },
            "pageSummaries": {
                "@id": "klawiter:pageSummaries",
                "@container": "@set",
            },
            # Summary children must survive expansion as well as the container.
            "sourcePageId": {"@id": "klawiter:sourcePageId", "@type": "xsd:integer"},
            "sourceTextId": {"@id": "klawiter:sourceTextId", "@type": "xsd:integer"},
            "headerCount": {"@id": "klawiter:headerCount", "@type": "xsd:integer"},
            "editionCount": {"@id": "klawiter:editionCount", "@type": "xsd:integer"},
            "reviewFlagCount": {
                "@id": "klawiter:reviewFlagCount",
                "@type": "xsd:integer",
            },
        },
        "@id": "klawiter:dataset/work-editions",
        "@type": "schema:Dataset",
        "dcterms:license": {"@id": "https://creativecommons.org/licenses/by/4.0/"},
        # This graph is the canonical dataset for pages with multiple
        # editions (operator decision 2026-08-26); the flat dataset is its
        # derived convenience projection.
        "klawiter:derivedProjection": {"@id": "klawiter:klawiter-bibliography"},
        "klawiter:authorityNote": (
            "This Work/Edition graph is the canonical dataset for pages "
            "with multiple editions; the flat dataset klawiter.jsonld is a "
            "derived convenience projection."
        ),
        "klawiter:algorithmVersion": ALGORITHM_VERSION,
        "klawiter:selectionRule": "namespace 0 page with at least two source lines matching a bold year header (single, approximate, range, list, uncertain, reprint, copyright, full date, decade or bound) that a page locator alone does not follow",
        "klawiter:sourceCorpusSha256": source_hasher.hexdigest(),
        "works": works,
        "editions": editions,
        "annotations": annotations,
        "pageSummaries": page_summaries,
    }


def apply_confirmed_work_links(dataset, work_decisions, szd_authorities):
    """Attach confirmed SZD/GND identities as schema:sameAs on work nodes.

    The edition graph is the canonical dataset (operator decision
    2026-08-26); the human-confirmed work identities must live here, not
    only in a reconciliation side file. Only confirmed or corrected
    decisions by a person or an exact rule produce links; an LLM agent's
    decision, like everything else, stays a candidate.
    """
    by_szd = {authority["szdId"]: authority for authority in szd_authorities}
    links = {}
    for decision in work_decisions.get("decisions", []):
        if not confirms(decision):
            continue
        authority = by_szd.get(decision.get("szdId"))
        if not authority:
            continue
        uris = [authority["szdUri"]]
        if authority.get("gndUri"):
            uris.append(authority["gndUri"])
        links[decision["subjectId"]] = uris
    for work in dataset["works"]:
        uris = links.get(work["@id"])
        if uris:
            work["schema:sameAs"] = [{"@id": uri} for uri in uris]
    return len(links)
