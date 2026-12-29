"""Publication- and contribution-scoped facts for one source page.

A wiki page can describe several publications. The flat record answers with one
value per field, so it can combine one publication's imprint with another
publication's language and describe a publication the source does not document.
This module structures the same source text by publication, so every field
belongs to the publication it was written under.

Data flow: stage 05 reads the stage-04 row, calls ``build_page_publications``
with the source text and the frozen attested-place stock, and projects the
result into the frontend record. The canonical Work/Edition graph (Gate 1) is
unchanged; this layer reuses its exact segmentation through
``lib.editions.segment_page``, so publication identifiers, source slices and
extents agree with the edition graph wherever both cover a page.

Contract decisions (operator specification 2026-09-08, see knowledge/data.md):
- Every value is rule-extracted from the source slice it is reported with. No
  model value and no editor value enters this layer.
- The publications of one page assert co-occurrence on that source page. No
  translation, edition or work relation between them is asserted here.
- Source wording is preserved. An undecidable case becomes an explicit review
  flag instead of a guessed value.
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
from collections.abc import Mapping
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

from lib.citations import (
    ISSUE_RE,
    PAGES_RE,
    Citation,
    article_title,
    bracket_town,
    read_citation,
    read_citations,
)
from lib.config import LOCATIONS_JSON
from lib.editions import (
    _SUB_VOLUME_HEAD_RE,
    COMPOUND_HEADER_RE,
    EDITION_HEADER_RE,
    HEADER_RE,
    LOCATOR_HEADER_RE,
    MALFORMED_PAGE_COUNT_RE,
    MULTI_VOLUME_PAGE_COUNT_RE,
    PAREN_PAGE_COUNT_RE,
    PREFATORY_PAGES_RE,
    SERIES_RE,
    SLASH_PAGE_COUNT_RE,
    STANDARD_PAGE_COUNT_RE,
    HeaderFields,
    Imprint,
    _continues_imprint,
    extent_statement,
    parse_header_line,
    protected_mask,
    publication_statement,
    resolve_imprints,
    segment_page,
    split_imprint,
)
from lib.editions import (
    BODY_IMPRINT_RE as _BODY_IMPRINT_RE,
)
from lib.editions import _letter_suffix as letter_suffix
from lib.editions import _page_count as page_count
from lib.editions import (
    body_imprint as _body_imprint,
)
from lib.editions import (
    imprint_chain as _imprint_chain,
)
from lib.encoding import source_value, unescape_dump_quotes
from lib.page_kinds import INVERTED_NAME_RE, classify_wiki_page
from lib.patterns import (
    _TRANSLATOR_NAME_RE,
    ABSENCE_MARKS,
    BRACKET_KNOWN_RE,
    BRACKET_PLACE_RE,
    CATEGORY_LANGUAGE_RE,
    CORPORATE_SUFFIXES,
    LOCATION_RE,
    clean_location,
    credited_name,
    extract_language_from_title,
    extract_translator,
    find_explicit_language,
    location_from_header,
    publisher_shape_ok,
    read_credit_words,
)
from lib.value_spans import (
    category_gap,
    category_links,
    display_form,
    displayed_span,
    gap,
    locate,
    raw_span,
)
from lib.vocabulary import LANGUAGE_MAP, language_to_iso
from lib.volume_statement import numbers_behind, text_authors, volume_authors

ROLE_VOCABULARY = ("author", "translator", "editor", "illustrator", "contributor")
PAGE_KINDS = ("author-page", "edition-page", "single-publication")

# A credit is read only where the source names a contribution role. A label
# without one of these stems ("Cover design by") stays unread rather than
# entering the record as an untyped contributor.
_ROLE_STEMS = (
    ("translat", "translator"),
    # Adapting a text into another language is translating it; the generic
    # "adapt" below stays a contribution.
    ("adapted into", "translator"),
    ("edited", "editor"),
    ("editing", "editor"),
    ("illustrat", "illustrator"),
    ("foreword", "contributor"),
    ("afterword", "contributor"),
    ("preface", "contributor"),
    ("introduc", "contributor"),
    ("annotat", "contributor"),
    ("compil", "contributor"),
    ("select", "contributor"),
    ("revis", "contributor"),
    ("adapt", "contributor"),
    ("arrang", "contributor"),
)

# A credit label opens a line, a sentence or a bracket. Anchoring it there keeps
# a mid-sentence "…and translated into French by" out of the credit list.
_CREDIT_RE = re.compile(
    r"(?:^|(?<=\. )|(?<=\[)|(?<=\] )(?=[A-Z]))("
    r"(?P<via>Translated from the [^\W\d_]+ version entitled "
    r"[^\[\]\n;]{1,160}?\([^()\n;]{1,80}, \d{4}\) by"
    # "Translated from the English intermediate translation \"…\" by" (page 5832).
    r"|Translated from the [^\W\d_]+ intermediate translation"
    r"(?: \\?\"[^\"\n]{1,80}\")? by)(?=[ \t]+\S)"
    r"|[^.\[\]\n;]{2,80}?\bby)\s+",
    re.MULTILINE,
)
_CREDIT_STOP_TOKENS = frozenset(
    {"A", "An", "The", "This", "These", "Contains", "See", "In", "Written"}
)
# Labels that credit the publication itself to its author. They open with a
# stop token, so they are named whole rather than read by the role stems; the
# graphic novel on pages 4916 and 5110 is the case the corpus holds.
_AUTHOR_LABELS = frozenset({"A graphic novel by"})
# A second credit chained onto a name without a sentence break ("A graphic
# novel by <author> adapted into German by <translator>"). Without it the first
# name runs on into the label of the second credit.
_CHAINED_CREDIT_RE = re.compile(
    r"([^\W\d_][^\W\d_'’.\-]*(?: [^\W\d_][^\W\d_'’.\-]*){0,3}) "
    r"(adapted into [A-Z][a-z]+ by)\s+"
)
# A "See" cross-reference ends the statement a series bracket closes: the
# brackets of "See: [[Le Joueur d'échecs]] [2015]" are the target page and its
# date, not a series. A wiki link without "See" can name the set a volume
# belongs to ("[[Kassette VI: …]]. Vol. 2") and stays readable as a series.
_CROSS_REFERENCE_RE = re.compile(r"\bSee\b")
# The one "See" reference that does state membership: the target is a
# multi-volume set and a volume number follows it ("See: [[Z díla Stefana
# Zweiga]], Vol. 7"), with an optional bracketed qualifier in between.
_SET_REFERENCE_RE = re.compile(
    r"\bSee:?\s*\[\[([^\[\]\n]+)\]\]\s*(?:\[[^\[\]\n]*\])?[.,]?\s*Vol\.\s*([0-9IVXLC]+)\b"
)
_LANGUAGE_HEADING_RE = re.compile(
    r"^'''\s*([A-Za-z][A-Za-z\- ]{1,20}?)\s*'''\s*$", re.MULTILINE
)
_LIST_BLOCK_RE = re.compile(r"<lst[^>]*>(.*?)</lst>", re.DOTALL)
_CATEGORY_LINK_RE = re.compile(r"\[{1,2}Category:[^\]]+\]\]")
_EXTENT_RE = re.compile(r"(?<!\()\b(\d+)(?:p?/\((\d+)\))?p(?:\.|(?=[,;/\s]|$))")
# The unnumbered component of "444/(3)p.", "(40)p.", or malformed "463/1)p."
# that Gate 1 reads as 463 numbered pages (page 56).
# The "p" can follow a blank or be left out ("142/(2) p.", "192/(3).").
_UNNUMBERED_RE = re.compile(r"(?:/|^)\(?(\d+)\)(?: ?p(?:\.|(?=[,;/\s]|$))|\.$)")
_VOLUME_UNNUMBERED_RE = re.compile(r"/\((\d+)\)")
_EDITION_STATEMENT_RE = re.compile(
    r"\b((?:\d{1,2}(?:st|nd|rd|th)|lst|First|New|Newly|Revised)"
    r"(?:\s+[a-z]+){0,2}\s+(?:edition\b|ed\.))"
)
# What kind of edition it is, read where the block numbers none.
_EDITION_KIND_RE = re.compile(r"\b((?:Licensed|Special|Braille)\s+edition)\b")
# "Sereis" is the source's misspelling of the label on page 3772.
_SERIES_LABEL_RE = re.compile(r"\[\s*(?:Series|Sereis)\s*:")
_SERIES_LABEL_PREFIX_RE = re.compile(r"^(?:Series|Sereis)\s*:\s*")
_BRACKET_RE = re.compile(r"\[([^\[\]\n]{2,200})\]")
_SERIES_VOLUME_RE = re.compile(r",\s*(?:Vol\.\s*)?(\d{1,4})\s*$")
# A volume number the source set after a bracket that closed too early:
# "[Series: Maṭbūʿāt Kitābī : iṣdār jadīd (‘My Book’-Prints: New edition)], 48]"
# on page 1685.
_STRAY_VOLUME_RE = re.compile(r"\s*,\s*(\d{1,4})\s*\]")
# The English gloss the source adds to a series name in a closing square
# bracket ("Tvorba národov [The Formation of Nations)", page 5039). A trailing
# parenthesis stays part of the name: it glosses as often as it names a place
# or publisher ("Collection Folio bilingue (Paris)", page 675).
_SERIES_GLOSS_RE = re.compile(r"^(.*?\S)\s+\[(.+)[\])]$")
# "Vol. 2" after a wiki link that names a set, the volume within that set.
_LINK_VOLUME_RE = re.compile(r"\]?\.?\s*,?\s*Vol\.\s*(\d{1,4})\b")
# What may stand between the extent and a wiki link that names the set: a
# separating slash, "In:", or the volume statement "Vol. 10 of:" / "Vol. 1 of
# the 10-volume set" (pages 3058, 226, 25). Other prose says the link is
# something else, the source of an expanded edition or of a translation.
_SET_LINK_LEAD_RE = re.compile(
    r"(?:^|\s/|\.)\s*(?:In:|(?:This is )?Vol\.\s*\w+\.? of(?: the [\w-]+ set)?:?)?\s*$"
)
_TITLE_ITALIC_RE = re.compile(r"'''''(.+?)'''''|(?<!')''(?!')(.+?)''")
_TITLE_QUOTED_RE = re.compile(r'\\?"(.+?)\\?"|“(.+?)”')
# A bold list number is no name ("in '''[2]'''. [[Stefan Zweig. ...]]", page 6592).
_CONTAINER_RE = re.compile(
    r"\bin\s+(?P<listed>'''\[\d+\]'''\.\s+\[\[)?(?(listed)|'')"
    r"(?P<title>.+?)(?(listed)\]\]|'')"
)
_CONTAINER_TAIL_RE = re.compile(
    r"\[([^\[\]\n]{2,60})\]\s*,\s*([^,\[\]\n]{1,20})\s*\[\d{4}\]\s*,\s*pp?\.\s*([\d()\-–]+)"
)
_URL_RE = re.compile(r"https?://\S+")
_URL_NOTE_RE = re.compile(r"\[([^\[\]\n]{2,60})\]\s*:?\s*$")
_PLAIN_URL_NOTE_RE = re.compile(r'^([^"\'\[\]\n]{3,90}?):\s*$')
_ONLINE_LABEL_CUE_RE = re.compile(
    r"\b(?:online|cover|bookshop|bookseller|publishing house|poster|audio|"
    r"streaming|preview|pdf|download|digitized|e-?book|contents|title page|"
    r"full text|cast and crew)\b",
    re.IGNORECASE,
)
# A contribution's own pages are the first page statement outside brackets.
# What follows it states the pages of a part ("Notes, pp. 319-320") or of
# another printing ("An excerpt from the chapter … [1981], pp. 386-390",
# page 202), which the line-final statement used to be mistaken for.
# Accepts Arabic ranges, Roman numeral ranges (including mixed "(vi)-170"),
# and explicit unknown markers ("pp. ??").
_CONTRIBUTION_PAGES_RE = re.compile(
    r",\s*pp?\.\s*("
    r"[()\-–]*\d[\d()\-–]*"
    r"|\(?[ivxlcdmIVXLCDM]+\)?(?:\s*[-–]\s*\(?(?:[ivxlcdmIVXLCDM]+|\d+)\)?)?(?![A-Za-z])"
    r"|\?\?"
    r")"
)
_ARABIC_PAGES_RE = re.compile(r"^[\d()\-–]+$")
_CONTENTS_HEADING_RE = re.compile(
    r"^(?:contents|contains(?:\s+.+)?|.+?\[contents\])$", re.IGNORECASE
)
_TRAILING_NOTE_RE = re.compile(r"^\s*\[(.+)\]\s*\.?\s*$")
# A cross-reference opens a new sentence or a bold label. The pages after it
# belong to the referenced publication ("pp. (339)-371. See: [[Gesamtausgabe
# des erzählerischen Werkes]] [1936], Vol. 2, No. 14, pp. 7-45", page 141).
# "Episode am Genfer See" shows why a bare "See" is no marker. A statement of
# the first or a later printing carries that printing's pages the same way
# ("pp. 371-377. First printed in ''Die Neue Rundschau'' [...], pp. 1315-1321",
# page 3757).
_CROSS_REFERENCE_MARK_RE = re.compile(
    r"(?:(?<=[.;])\s+|'''\s*|^)(?:See\b|(?:First |Re)?[Pp]rinted in\b)"
)
# Headings that end a contents list although Gate 1 does not segment at them:
# the wiki's own section headings and the bold labels of the sections that
# follow a volume's contents (page 259 "Reprinted in:", page 527
# "==Individual Stories==", page 2083 "Correspondence:", page 3178 "Reprint of
# the autobiography:", page 6369 '"Charles Baudelaire" also printed in:').
_CONTENTS_END_RE = re.compile(
    rf"^(?:={{2,}}[^=\n]+={{2,}}\s*$|'''\s*(?:Reprinted\b|Reprints?\b|"
    rf"Reprint of\b|First reprint\b|Altered form reprinted\b|Individual Stor(?:y|ies)|"
    rf"Reviews?|Illustrated reviews?\b|Illustrations?\b|See(?: also)?|Reserialization|"
    rf"Film|Excerpts?|Some excerpts?\b|Letters(?:/| and )Excerpts\b|Translations?|"
    rf"TRANSLATIONS\b|Correspondence|Correspondance|Secondary Literature|"
    rf"Autobiography|Biography|NB|[A-Z][a-z]+ Editions/Reprints|"
    rf"(?:{'|'.join(map(re.escape, LANGUAGE_MAP))}) translation\b|"
    rf"[^\n']+also printed in\b)\b)",
    re.MULTILINE,
)
# A standalone "See:" line between two Contents sections signals that the later
# Contents belongs to the referenced work, not to the parent publication
# (pages 813 and 6862).
_SEE_BOUNDARY_RE = re.compile(
    r"^[ \t]*(?:'''[ \t]*)?See(?:\s+also)?:?(?:[ \t]*''')?[ \t]+\S",
    re.MULTILINE,
)
# A <lst> block whose first line opens bibliographic history (reprints,
# premieres, book editions, original edition) holds metadata about an item
# above it rather than constituent chapters (page 796 "Drei Dramen").
_METADATA_LIST_OPEN_RE = re.compile(
    r"^(?:Reprinted in|First printed in|Book editions:|German premiere:|"
    r"French original:)\b",
    re.IGNORECASE,
)
# A bold label announcing the edition in another language ("'''French
# edition:'''", page 2083) opens a publication without a year header, so the
# contents after it belong to that edition, not to the publication before it.
_LANGUAGE_EDITION_RE = re.compile(
    rf"^'''\s*(?:{'|'.join(map(re.escape, LANGUAGE_MAP))}) edition\s*:?\s*'''\s*$",
    re.MULTILINE,
)
_CONTRIBUTION_NOTE_RE = re.compile(r"^(.*?)\s*\[(.+)\]$", re.DOTALL)
_CONTRIBUTION_NOTE_TAIL_RE = re.compile(
    r"^(.*?)\s*\[([^\[\]]+)\]\s*[.,]\s*(.+)$", re.DOTALL
)
_PAGE_NUMBER_RE = re.compile(r"\d+")
_NAME_SHAPED_RE = re.compile(
    r"^[^\W\d_][^\W\d_'’.\- ]*(?:[ ]+(?:[^\W\d_]\.|[^\W\d_][^\W\d_'’.\-]*))+$"
)

# Minimum similarity for reading a spelling as a variant of a credited name.
# Combined with an identical token count and an identical final token, so a
# different person with a similar name is not folded into one identity.
_VARIANT_SIMILARITY = 0.85

# Fields whose provenance the publication record reports individually.
_PROVENANCE_EXCLUDED = frozenset(
    {
        "id",
        "provenance",
        "sourceSlice",
        "reviewFlags",
        "editionId",
        "reviewStatus",
        "reviewDecision",
        "reviewProducer",
        "valueSpans",
    }
)


def load_attested_places() -> set[str]:
    """Place names attested by the frozen, reviewed location stock.

    The stock is the Gate-2 input docs/data/locations.json, refrozen only by the
    gated reconciliation tool. It is the evidence that lets a header with three
    or more comma segments be split into a publisher and several places; from
    the string alone that split is not decidable.
    """
    document = json.loads(Path(LOCATIONS_JSON).read_text(encoding="utf-8"))
    return set(document)


def _flat(value: str) -> str:
    return " ".join(value.split())


def _unescaped(value):
    """The record with the dump's quote escape undone in every string.

    The source slice and its offsets stay in the dump's form; only the values
    read from it leave the source, so the escape ends here.
    """
    if isinstance(value, str):
        return unescape_dump_quotes(value)
    if isinstance(value, list):
        return [_unescaped(item) for item in value]
    if isinstance(value, dict):
        return {
            key: item if key == "sourceSlice" else _unescaped(item)
            for key, item in value.items()
        }
    return value


def _unique(values: list) -> list:
    return list(dict.fromkeys(values))


def _put(target: dict, key: str, value, cast=None) -> None:
    """Set a field only where the source supports a value; empty stays absent."""
    if value is None or value == "" or value == [] or value == {}:
        return
    target[key] = cast(value) if cast else value


def _mask(text: str) -> str:
    """Blank the regions that carry no publication-level statement.

    Contents lists hold contribution-scoped credits and category links hold wiki
    infrastructure; both would otherwise be read as publication credits.
    Blanking rather than deleting keeps every source offset intact.
    """

    def blank(match: re.Match[str]) -> str:
        return " " * (match.end() - match.start())

    return _CATEGORY_LINK_RE.sub(blank, _LIST_BLOCK_RE.sub(blank, text))


def _language_scopes(text: str) -> list[tuple[int, str, tuple[int, int]]]:
    """Offsets of the bold language headings that scope the following blocks,
    each with the span of its name."""
    scopes = []
    for match in _LANGUAGE_HEADING_RE.finditer(text):
        name = match.group(1).strip()
        if name in LANGUAGE_MAP:
            scopes.append((match.start(), name, match.span(1)))
    return scopes


def _language_at(
    scopes: list[tuple[int, str, tuple[int, int]]], start: int
) -> tuple[str | None, tuple[int, int] | None]:
    """The language heading a block stands under, that is the last one above
    it, with the span of its name."""
    enclosing = [(name, span) for offset, name, span in scopes if offset < start]
    return enclosing[-1] if enclosing else (None, None)


def _category_languages(categories: list[str]) -> list[str]:
    names = []
    for category in categories:
        match = CATEGORY_LANGUAGE_RE.search(category)
        if match and match.group(1) in LANGUAGE_MAP and match.group(1) not in names:
            names.append(match.group(1))
    return names


_DATE_SEGMENT_RE = re.compile(
    r"^\d{1,2}\.?\s+(?:January|February|March|April|May|June|July|August|"
    r"September|October|November|December)\b"
)
# Editorial placeholders and section-like headers that state the absence of a
# publisher or introduce a serialization list rather than naming an imprint
# ("No publisher indicated", page 1818; "Publisher not indicated", page 378;
# "No publisher or city indicated", page 3481; "Company not indicated", page
# 4628; "Production Company [not indicated]", page 4643; "Prepublication
# serializations", page 34).
_NON_PUBLISHER_RE = re.compile(
    r"^(?:no\s+publisher(?:\s+or\s+city)?\s+indicated"
    r"|(?:production\s+)?(?:publisher|company)\s+\[?not\s+indicated\]?"
    r"|prepublication\s+serializations?)$",
    re.IGNORECASE,
)
_TRAILING_DASH_RE = re.compile(r"\s+[-–]+$")


def _clean_publisher(raw: str | None) -> str | None:
    """Normalize a publisher candidate and drop dates or absence placeholders."""
    if not raw:
        return None
    cleaned = _TRAILING_DASH_RE.sub("", _flat(raw))
    # "Shtëpia Botuese "8 Nëntori", 1989, Tiranë" repeats the year of the
    # header behind the publisher (page 5308).
    cleaned = re.sub(r",\s*(?:1[89]|20)\d\d$", "", cleaned)
    if (
        not cleaned
        or _DATE_SEGMENT_RE.match(cleaned)
        or _NON_PUBLISHER_RE.match(cleaned)
    ):
        return None
    return cleaned


def _split_imprint(
    fields: HeaderFields, attested: set[str]
) -> tuple[str | None, list[str], list[dict], dict | None]:
    """Publisher, places and imprint pairs of a header, in source wording.

    The string rules of lib.editions.split_imprint read qualifiers, legal-form
    suffixes and co-imprints, and lib.editions.resolve_imprints the readings
    that need the reviewed location stock, which Gate 1 shares. What stays
    undecided is reported as a review flag.
    """
    imprints, run_places = resolve_imprints(fields, attested)
    # "Tartin Editionen / Salzburg & Paris" sets the places behind a slash
    # (page 2860).
    if len(imprints) == 1 and not imprints[0].place and imprints[0].publisher:
        head, slash, tail = imprints[0].publisher.rpartition(" / ")
        names = [_flat(name) for name in tail.split("&")]
        if slash and all(name in attested for name in names):
            imprints, run_places = [Imprint(head, None, True)], names
    segments = [_flat(part) for part in (fields.imprint or "").split(",")]
    segments = [segment for segment in segments if segment]
    # A film header can set its broadcast date where an imprint names the
    # publisher ("'''[1973]: 13 February and 31 October, Warszawa'''", page
    # 4474); a date or editorial absence phrase is no publisher.
    publishers = [
        pub
        for item in imprints
        if (pub := _clean_publisher(item.publisher)) is not None
    ]
    places = _unique(
        [_flat(item.place) for item in imprints if item.place] + run_places
    )
    pairs = []
    if len(imprints) > 1:
        for item in imprints:
            pair: dict = {}
            _put(pair, "publisher", _clean_publisher(item.publisher))
            _put(pair, "place", item.place and _flat(item.place))
            pairs.append(pair)
    flag = None
    if not all(item.resolved for item in imprints):
        flag = {
            "code": "imprint-segments-unresolved",
            "detail": (
                "The boundary between publisher and place is not decidable from "
                "the source wording of the publication header: "
                f"{'; '.join(segments)}"
            ),
        }
    return (publishers[0] if publishers else None), places, pairs, flag


_VOLUME_HOST_RE = re.compile(
    r"\A\s*\\?[\"“][^\n]+?\\?[\"”] in Stefan Zweig\. \'\'(.+?)\'\'"
)


def _title(block_body: str) -> tuple[str, tuple[int, int]] | None:
    """The publication title, the first italic or quoted string of the block,
    with the span it was read from.

    Whichever notation comes first wins, so an article title in quotes is not
    displaced by the italic journal name that follows it.
    """
    candidates = [
        match
        for match in (
            _TITLE_ITALIC_RE.search(block_body),
            _TITLE_QUOTED_RE.search(block_body),
        )
        if match
    ]
    if not candidates:
        return None
    first = min(candidates, key=lambda m: m.start())
    group = 1 if first.group(1) is not None else 2
    title = _flat(first.group(group))
    # Stray quote markup can leave a title of punctuation alone, which names
    # nothing; the source then documents no title for this publication.
    return (title, first.span(group)) if re.search(r"\w", title) else None


# Only the opening statement can supply a fallback. The words after each
# delimiter distinguish titles from headings, cross-references and credits.
_GLOSS = r" \[[^\[\]\n]+\]\. Translated (?:by|into|with)\b"
_OPENING_TITLES = (
    re.compile(r"([^\W\d_][^\[\]\n<>:]*?)" + _GLOSS),
    re.compile(r"\[\[([^\[\]|\n]+)\]\]\. \d+/\(\d+\)\. Private printing"),
    re.compile(r"'''([^\n]+?)'''\. (?:New edition\.|Edited with |Editor-in-Chief )"),
    # A quotation mark on one side and wiki emphasis on the other.
    re.compile(r"""\\?"([^"\n]+?)''\. \d+(?:/\(\d+\))?p\."""),
    re.compile(r"""'''([^"\n\\]+)\\?" \[[^\]\n]+\]\. A TV series\."""),
)
# Contents lists stay masked except for explicit opening descriptions of
# a translated volume with its own extent or a film with a type line.
_LIST_START = re.compile(r"<lst type=bracket start=\d+>\s+")
_LIST_TITLES = (
    re.compile(
        r"''([^\n]+?)''" + _GLOSS + r"[^\n]+ \d+p\. \d+(?:st|nd|rd|th) edition "
    ),
    re.compile(r'\\?"([^"\n]+?)\\?"\s+A documentary TV film\b'),
)
_VOLUME_TITLE = re.compile(r"\s*Volume \d+\. ([^\[\]\n]+) \[[^\]\n]+\], \d+p\.")


def _opening_title(body: str) -> tuple[str, tuple[int, int]] | None:
    at = len(body) - len(body.lstrip())
    patterns = _OPENING_TITLES
    if listing := _LIST_START.match(body, at):
        at = listing.end()
        patterns = _LIST_TITLES
    for pattern in patterns:
        if match := pattern.match(body, at):
            return _flat(match[1].replace("''", "")), match.span(1)
    return None


def _listed_statement(body: str) -> tuple[int, int] | None:
    """The first item of a list that opens with the publication itself, whose
    other items name sets that reprint it (page 2791)."""
    listing = _LIST_START.match(body, len(body) - len(body.lstrip()))
    if listing and any(p.match(body, listing.end()) for p in _LIST_TITLES):
        end = body.find("\n", listing.end())
        return listing.end(), len(body) if end < 0 else end
    return None


def _inline_header_title(header_line: str) -> tuple[str, tuple[int, int]] | None:
    """A title placed after the closing bold marker on the header line itself
    (\"'''[2000]: Publisher, Paris'''. ''Hommes et destins''.\", page 190)."""
    stripped = header_line.lstrip()
    if not stripped.startswith("'''"):
        return None
    lead = len(header_line) - len(stripped)
    close = stripped.find("'''", 3)
    if close < 0:
        return None
    tail_at = lead + close + 3
    found = _title(header_line[tail_at:])
    if not found and (volume := _VOLUME_TITLE.match(header_line, tail_at)):
        return volume[1], volume.span(1)
    if not found:
        return None
    return found[0], (tail_at + found[1][0], tail_at + found[1][1])


def _extent(page_count_raw: str | None, numbered: int | None) -> dict | None:
    """Extent in the original source notation beside the normalized number."""
    if not page_count_raw:
        return None
    extent: dict = {"raw": page_count_raw}
    if numbered is not None:
        extent["numbered"] = numbered
    if "&" in page_count_raw or "p. and " in page_count_raw:
        raw_body = re.sub(r"p\.\s*$", "", page_count_raw)
        volumes = []
        total_unnumbered = 0
        for part in re.split(r"\s*&\s*|p\.\s+and\s+", raw_body):
            token = part.strip()
            vol: dict[str, int] = {"numbered": int(token.split("/")[0])}
            unnum = sum(int(m.group(1)) for m in _VOLUME_UNNUMBERED_RE.finditer(token))
            if unnum:
                vol["unnumbered"] = unnum
                total_unnumbered += unnum
            volumes.append(vol)
        extent["volumes"] = volumes
        if total_unnumbered:
            extent["unnumbered"] = total_unnumbered
        return extent
    unnumbered = _UNNUMBERED_RE.search(page_count_raw)
    if unnumbered:
        extent["unnumbered"] = int(unnumbered.group(1))
    return extent


def _closing_bracket(text: str, start: int) -> int | None:
    """Offset of the bracket that closes the one opening at start.

    Square brackets and parentheses count alike, because the source closes a
    square bracket with a parenthesis now and then ("[Tvorba národov [The
    Formation of Nations)]", page 5039). The scan stays on one line.
    """
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "\n":
            return None
        if char in "[(":
            depth += 1
        elif char in "])":
            depth -= 1
            if depth == 0:
                return index
    return None


def _series_start(block_body: str) -> int | None:
    """Where the series bracket opens: an explicitly labelled bracket, or the
    bracket that closes the extent statement on the same source line."""
    labelled = _SERIES_LABEL_RE.search(block_body)
    if labelled:
        return labelled.start()
    extent = _EXTENT_RE.search(block_body)
    if not extent:
        return None
    tail = block_body[extent.end() :]
    line_end = tail.find("\n")
    line = tail if line_end < 0 else tail[:line_end]
    reference = _CROSS_REFERENCE_RE.search(line)
    if reference:
        line = line[: reference.start()]
    opening = line.find("[")
    if line[opening + 1 : opening + 2] == "[":
        # A wiki link names the set a volume belongs to ("[[Ausgewählte Werke
        # in vier Bänden]]. Vol. 2", page 37), unless prose introduces it as
        # something else ("This is an expanded edition of [[…]]", page 2054).
        if not _SET_LINK_LEAD_RE.search(line[:opening]):
            return None
        opening += 1
    if opening < 0 or opening > 60:
        return None
    # A bracket after an italic or quoted title glosses, places or credits that
    # title ("serialized in ''Le Monde'' [Paris]", page 675; "\"Predislovie\"
    # [Ivan Inozemtsev]", page 2485), and one after a contribution label names
    # its author ("Afterword [Josef Polišenský]", page 2598); neither is a
    # series statement.
    gap = line[:opening]
    if (
        "''" in gap
        or '"' in gap
        or "“" in gap
        or _CONTRIBUTION_LABEL_END_RE.search(gap)
    ):
        return None
    return extent.end() + opening


_CONTRIBUTION_LABEL_END_RE = re.compile(
    r"\b(?:Afterword|Foreword|Preface|Introduction|Epilogue|Postface|Notes|"
    r"Commentary|Nachwort|Vorwort|Einleitung)\s*:?\s*$"
)
# A bracket that records a printing, a reprint, a source edition or a copy
# count is a note, not a series ("[Reprinted 1967]", pages 846 and 1848; "[4th
# impression 1961. 8th impression 1973 …]", page 151; "[Based on the 1957
# Reclam edition]", page 2336; "[111.-130. Tsd.]", page 263).
_SERIES_NOTE_RE = re.compile(
    r"^(?:Reprint|Reissu|Based on|This is|Licen[cs]ed|Braille|School edition|"
    r"Illustrated by|Translated|Edited by|First|No\.\s*\d|\d)"
    r"|\b(?:edition|edtion|impression|printing|reprint(?:ed)?|copies)\b"
)


def _series(block_body: str) -> dict | None:
    """The series statement split into name, volume number and gloss.

    The volume is its own value, so no consumer can print it twice; the gloss
    is the source's translation of the series name and stays apart from it.
    Returns the offset after the statement as well, for the note that follows.
    A bracket longer than a series statement, or one whose nested brackets are
    no trailing gloss, is a note and yields nothing.
    """
    start = _series_start(block_body)
    if start is None:
        return None
    end = _closing_bracket(block_body, start)
    if end is None:
        return None
    content = _flat(block_body[start + 1 : end])
    if not 2 <= len(content) <= 200 or _EXTENT_RE.search(content):
        return None
    content = _SERIES_LABEL_PREFIX_RE.sub("", content)
    volume = None
    stray = _STRAY_VOLUME_RE.match(block_body, end + 1)
    link_volume = _LINK_VOLUME_RE.match(block_body, end + 1)
    if stray:
        volume, end = stray.group(1), stray.end() - 1
    elif block_body[start - 1 : start] == "[" and link_volume:
        volume, end = link_volume.group(1), link_volume.end() - 1
    else:
        match = _SERIES_VOLUME_RE.search(content)
        if match:
            volume, content = match.group(1), content[: match.start()].rstrip()
    gloss = None
    glossed = _SERIES_GLOSS_RE.match(content)
    if glossed and _closing_bracket(content, glossed.start(2) - 1) == len(content) - 1:
        content, gloss = glossed.group(1), glossed.group(2).strip()
    if not content or "[" in content or "]" in content:
        return None
    # A parenthesized gloss may translate "edition" inside a series name
    # ("iṣdār jadīd (‘My Book’-Prints: New edition)", page 1685).
    if _SERIES_NOTE_RE.search(re.sub(r"\([^()]*\)", "", content)):
        return None
    if block_body[end + 1 : end + 2] == "]":
        end += 1
    return {
        "series": content,
        "volume": volume,
        "gloss": gloss,
        "start": start,
        "end": end + 1,
    }


def _set_reference(block_body: str) -> tuple[str, str, dict] | None:
    """The multi-volume set and volume number a "See" reference names, with
    the spans they were read from."""
    extent = _EXTENT_RE.search(block_body)
    if not extent:
        return None
    tail = block_body[extent.end() :]
    line_end = tail.find("\n")
    line = tail if line_end < 0 else tail[:line_end]
    match = _SET_REFERENCE_RE.search(line)
    if not match:
        return None
    base = extent.end()
    spans = {
        "series": (base + match.start(1), base + match.end(1)),
        "seriesVolume": (base + match.start(2), base + match.end(2)),
    }
    return _flat(match.group(1)), match.group(2), spans


def _series_note(
    block_body: str, series_end: int
) -> tuple[str, tuple[int, int]] | None:
    """Prose that follows the series statement on the same line, such as the
    note that a volume was originally a thesis, with its line's span."""
    tail = block_body[series_end:]
    line_end = tail.find("\n")
    line = tail if line_end < 0 else tail[:line_end]
    note = _flat(line.lstrip(". "))
    if len(note) < 20:
        return None
    return note, (series_end, series_end + len(line))


# A verb of publication history before "in ''…''" says where the publication
# appeared besides ("This edition was serialized in ''Le Monde'' [Paris], 29
# August - 8 September 1972", page 675); the journal is then no container.
_HISTORY_BEFORE_IN_RE = re.compile(
    r"\b(?:seriali[sz]ed|reprinted|printed|published|appeared|excerpted|"
    r"reviewed|announced|quoted|reproduced)\s*$",
    re.IGNORECASE,
)


# Between the title of a book and the volume of another text stand a new paragraph
# ("Individual Essay:", page 157; "Condensed version:", page 4161) or a reference
# ("This is a reprint of:", page 500; "See also", page 279; "An excerpt:", page 4422).
_OTHER_TEXT_RE = re.compile(r"\n\s*\S|\breprint of\b|\bSee(?: also)?\b|\bAn excerpt\b")


# The brackets directly after a periodical's title: a translation of the title,
# then the place ("''Al-Sharq al-awsaṭ'' [The Middle East] [London] No. 13482",
# page 4500).
_CONTAINER_NOTES_RE = re.compile(r"(?:\s*\[[^\[\]\n]+\])+")
_CONTAINER_NOTE_RE = re.compile(r"\[([^\[\]\n]+)\]")
# The issue and the pages follow within the statement of the article, which a
# sentence break after a bracket, a page number or a year closes.
_ARTICLE_END_RE = re.compile(r"(?<=[\]\d)])\.(?=\s|$)|\n")


def _article_parts(text: str, at: int, attested: set[str]) -> dict[str, tuple]:
    """Spans of place, issue and pages behind the title of a periodical."""
    spans: dict[str, tuple] = {}
    notes = _CONTAINER_NOTES_RE.match(text, at)
    if not notes:
        return spans
    place = list(_CONTAINER_NOTE_RE.finditer(text, at, notes.end()))[-1]
    names = [_flat(name) for name in place.group(1).split("/")]
    if not all(name in attested for name in names):
        return spans
    spans["place"] = place.span(1)
    end = _ARTICLE_END_RE.search(text, notes.end())
    stop = end.start() if end else len(text)
    pages = PAGES_RE.search(text, notes.end(), stop)
    issue = ISSUE_RE.search(text, notes.end() - 1, pages.start() if pages else stop)
    # Another host or an imprint between them belongs to another statement.
    between = text[notes.end() : (pages or issue).start()] if pages or issue else ""
    if (
        "''" in between
        or "[[" in between
        or re.search(r"(?<=[^\W\d_]): ", _BRACKET_RE.sub("", between))
    ):
        return spans
    if issue:
        spans["issue"] = issue.span("issue")
    if pages:
        spans["pages"] = pages.span("pages")
    return spans


# A heading over the reviews of a book, whose newspapers are no container of the
# book ("Review of this volume:", page 3009; "Reviews/Interview of the 2011
# German version", page 1642).
_REVIEWS_HEADING_RE = re.compile(r"^[ \t']*Reviews?\b[^\n]{0,60}$", re.MULTILINE)


def _container(
    block_body: str, attested: set[str] = frozenset()
) -> tuple[dict, dict] | None:
    """Journal, place, issue and pages of an article-shaped publication, and
    the spans they were read from."""
    block_body = _own_block(publication_statement(block_body))
    reviews = _REVIEWS_HEADING_RE.search(block_body)
    if reviews:
        block_body = block_body[: reviews.start()]
    see_cut = _SEE_BOUNDARY_RE.search(block_body)
    if see_cut:
        block_body = block_body[: see_cut.start()]
    match = next(
        (
            m
            for m in _CONTAINER_RE.finditer(block_body)
            if not _HISTORY_BEFORE_IN_RE.search(block_body[: m.start()])
        ),
        None,
    )
    if not match:
        return None
    container: dict = {"title": _flat(match["title"])}
    spans = {"title": match.span("title")}
    tail = _CONTAINER_TAIL_RE.search(block_body, match.end())
    if tail:
        for index, part in enumerate(("place", "issue", "pages"), start=1):
            container[part] = _flat(tail.group(index))
            spans[part] = tail.span(index)
    else:
        for part, span in _article_parts(block_body, match.end(), attested).items():
            container[part] = _flat(block_body[slice(*span)])
            spans[part] = span
    return container, spans


# The volume of a set or the number of a text, without a year of its own because
# the header states it ("in Maria Stuart * Marie Antoinette. Zwei Romane, No. 2,
# pp. (341)-762", page 36).
_NUMBERED_VOLUME_RE = re.compile(
    r"[\"“][^\n\"“”]+[\"”](?:\s*\[[^\]\n]*\])*\s+in:?\s+"
    r"(?P<title>[^\W\d_a-z](?:(?!Edited by|Translated by|\d+p\.|, (?:Vol|No|pp?)\.)[^\[\]\n\"“”])+)"
    r"(?=, (?:Vol|No|pp?)\.)"
    r"(?:, (?P<issue>Vol\. \d+(?:, No\. \d+)?|No\. \d+))?"
    r"(?:,{1,2} ?pp\. ?(?P<pages>\(?[\divxlc][\d()ivxlc\-–]*(?:, \d+[-–]\d+(?=\s|$))?))?(?=[\s.,]|$)"
)
# "Maher, Mustafa" or "Ghūntir Ghrās [Günter Grass]. Al-Ṭuyūr": the author of the
# volume stands before its title.
_AUTHOR_BEFORE_VOLUME_RE = re.compile(
    r"\s*\[[^\]\n]*\](?:\s*\[et al\.\])?(?:'|\s+and [^.\n]+)?\.\s+"
    r"(?!Edited|Translated|Introduction|Foreword|Illustrated|On back|\d)"
)


# Extent and editor behind the name of a volume (pages 3708 and 500).
_BEHIND_VOLUME_RE = re.compile(
    r"\.\s+(?:\d+(?:/\(\d+\))?p\.|(?:Designed|Edited|Selected|Translated)\b|By (?=[A-Z]))"
)


def _volume_of_text(
    display, title: tuple[int, int], end: int, year: object
) -> tuple[dict, dict] | None:
    """The volume a header's publication cites its text in, with raw spans.

    '"Stefan Zweigs Verwirrung der Gefühle ..." in Der Mensch als Konstrukt.
    Edited by ...' (page 1830) stands under a header like a book, but its title
    is that of one text.
    """
    shown, stop = displayed_span(display, *title), displayed_span(display, 0, end)
    if not shown or not stop or display.text[shown[0] - 1 : shown[0]] not in ('"', "“"):
        return None
    at = shown[0] - 1
    text = display.text[at : stop[1]]
    spans = cited_container(text, year)
    if not spans.keys() & {"issue", "pages"}:
        found = _NUMBERED_VOLUME_RE.match(text)
        spans = (
            {
                part: found.span(part)
                for part in ("title", "issue", "pages")
                if found[part]
            }
            if found
            else {}
        )
    if spans and (extra := _BEHIND_VOLUME_RE.search(text, *spans["title"])):
        spans["title"] = spans["title"][0], extra.start()
    name = text[slice(*spans["title"])] if spans else ""
    # "Badawī, 'Abd al-Raḥmān. Al-Mawt wa'l-'abqariyyah" (page 4101)
    if author := re.match(r"[^\W\d_a-z][\w'-]+, '[^.,\n]{2,30}\. ", name):
        spans["title"] = spans["title"][0] + author.end(), spans["title"][1]
        name = name[author.end() :]
    # The number of the issue is none of the name (page 2215).
    if number := re.search(r", \d+:\d[\d/]*$", name):
        name = name[: number.start()]
        spans["title"] = spans["title"][0], spans["title"][0] + number.start()
    if (
        not name
        or name.count('"') % 2
        or "vols." in name
        or "\n" in text[: spans["title"][0]]
        or INVERTED_NAME_RE.fullmatch(name)
        or _AUTHOR_BEFORE_VOLUME_RE.match(text, spans["title"][1])
    ):
        return None
    return (
        {part: _flat(text[slice(*span)]) for part, span in spans.items()},
        {part: raw_span(display, at + a, at + b) for part, (a, b) in spans.items()},
    )


def _town_behind(
    display, host: tuple[int, int], attested: set[str]
) -> tuple[str, tuple[int, int]] | None:
    """The town in the bracket behind a host, and its raw span."""
    shown = displayed_span(display, *host)
    if not shown:
        return None
    at = shown[1] + (display.text[shown[1] : shown[1] + 1] in ('"', "”"))
    town = bracket_town(display.text, at, attested)
    return town and (_flat(display.text[slice(*town)]), raw_span(display, *town))


def _online(block_body: str) -> tuple[dict, dict] | None:
    """An online address with the qualification the source gives it, and the
    spans they were read from."""
    match = _URL_RE.search(block_body)
    if not match:
        return None
    online = {"url": match.group(0).rstrip(".,;")}
    spans = {"url": (match.start(), match.start() + len(online["url"]))}
    head = block_body[: match.start()].rstrip()
    line_start = head.rfind("\n") + 1
    prefix = head[line_start:]
    note = _URL_NOTE_RE.search(prefix)
    if note:
        online["note"] = _flat(note.group(1))
        spans["note"] = (line_start + note.start(1), line_start + note.end(1))
        return online, spans
    # Plain-text label on the same line ("Online: https://...") or the line
    # immediately above (at most one blank line between label and URL, e.g.
    # "Published online:\nhttps://...", page 1685; "Title page and contents
    # published online:\n\nhttp://...", page 5167).
    between_newlines = block_body[len(head) : match.start()].count("\n")
    if between_newlines <= 2:
        stripped = prefix.lstrip()
        plain = _PLAIN_URL_NOTE_RE.match(stripped)
        if plain and _ONLINE_LABEL_CUE_RE.search(plain.group(1)):
            lead = len(prefix) - len(stripped)
            online["note"] = _flat(plain.group(1))
            spans["note"] = (
                line_start + lead + plain.start(1),
                line_start + lead + plain.end(1),
            )
    return online, spans


def _name_region(text: str, start: int, name: str) -> tuple[int, int]:
    """The span of a name read at start: the name itself where it stands
    there verbatim, else the rest of its line."""
    if text.startswith(name, start):
        return start, start + len(name)
    line_end = text.find("\n", start)
    return start, len(text) if line_end < 0 else line_end


_COLLABORATORS_RE = re.compile(r"\s+(with the collaboration of)\s+(?=[A-Z])")


def _credits(text: str) -> list[dict]:
    """Read the credited roles a source passage states, with their labels."""
    return [credit for credit, _ in _credit_readings(text)]


def _credit_readings(text: str) -> list[tuple[dict, dict]]:
    """The credits of a passage, each with the spans of its name and label."""
    readings: list[tuple[dict, dict]] = []
    source, text = text, read_credit_words(text)

    def add(credit: dict, spans: dict) -> None:
        if all(credit != known for known, _ in readings):
            readings.append((credit, spans))

    for match in _CREDIT_RE.finditer(text):
        label = _flat(match.group(1))
        tokens = label.split()
        stated = _flat(source[slice(*match.span(1))])
        if match.group("via"):
            role = "translator"
        elif label in _AUTHOR_LABELS:
            role = "author"
        else:
            if len(tokens) > 12 or tokens[0] in _CREDIT_STOP_TOKENS:
                continue
            if not tokens[0][:1].isupper():
                continue
            lowered = label.lower()
            role = next((role for stem, role in _ROLE_STEMS if stem in lowered), None)
            # "Edited with introductions, copious notes, translations, and an
            # appendix by" (page 1969) names the editor.
            if lowered.startswith("edited with") and "translated" not in lowered:
                role = "editor"
            # A long wording around an illustration describes a picture ("Page
            # 64 contains a photograph of an illustration by", page 3795).
            if role is None or (role == "illustrator" and len(tokens) > 8):
                continue
            if role == "editor" and _in_series_bracket(text, match.start()):
                continue
        chained = _CHAINED_CREDIT_RE.match(text, match.end())
        if chained:
            add(
                {"role": role, "name": chained.group(1), "creditLabel": stated},
                {"name": chained.span(1), "creditLabel": match.span(1)},
            )
            second = credited_name(text, chained.end())
            if second:
                add(
                    {
                        "role": "translator",
                        "name": second,
                        "creditLabel": chained.group(2),
                    },
                    {
                        "name": _name_region(text, chained.end(), second),
                        "creditLabel": chained.span(2),
                    },
                )
            continue
        name = credited_name(text, match.end())
        if not name:
            continue
        # "Edited by A with the collaboration of B, C and D" names one editor and
        # several contributors (page 2050).
        cue = _COLLABORATORS_RE.search(name)
        if cue and text.startswith(name, match.end()):
            at = match.end()
            add(
                {"role": role, "name": name[: cue.start()], "creditLabel": stated},
                {"name": (at, at + cue.start()), "creditLabel": match.span(1)},
            )
            people = [(name[cue.end() :], (at + cue.end(), at + len(name)))]
            for person, span in people + _further_names(text, at + len(name)):
                add(
                    {
                        "role": "contributor",
                        "name": person,
                        "creditLabel": cue.group(1),
                    },
                    {"name": span, "creditLabel": (at + cue.start(1), at + cue.end(1))},
                )
            continue
        credit = {"role": role, "name": name, "creditLabel": stated}
        if _uncertain_after(text, match.end(), name):
            credit["uncertain"] = True
        add(
            credit,
            {
                "name": _name_region(text, match.end(), name),
                "creditLabel": match.span(1),
            },
        )
        # "Translated from the Russian and edited by" names two roles (page 2289).
        if role == "translator" and re.search(r"\btranslated\b", label, re.IGNORECASE):
            if re.search(r"\bedited\b", label, re.IGNORECASE):
                add({**credit, "role": "editor"}, dict(readings[-1][1]))
        if text.startswith(name, match.end()):
            second = _SECOND_CREDIT_RE.match(text, match.end() + len(name))
            if second and (second_name := credited_name(text, second.end())):
                second_label = _flat(second.group(1))
                second_role = next(
                    (r for stem, r in _ROLE_STEMS if stem in second_label.lower()), None
                )
                if second_role:
                    add(
                        {
                            "role": second_role,
                            "name": second_name,
                            "creditLabel": second_label,
                        },
                        {
                            "name": _name_region(text, second.end(), second_name),
                            "creditLabel": second.span(1),
                        },
                    )
            for further, span in _further_names(text, match.end() + len(name)):
                add(
                    {"role": role, "name": further, "creditLabel": stated},
                    {"name": span, "creditLabel": match.span(1)},
                )
    return readings


def _in_series_bracket(text: str, at: int) -> bool:
    """Whether a credit stands in the bracket of a series, which has editors of
    its own ("226p. [New Yorker Studien … Edited by Joseph Strelka. 7]", page
    2141).

    That bracket follows the end of a statement. One directly behind a title
    is a gloss and names the people of the title ("Bal'zak [Balzac. … Edited
    by E. Zaks]", page 2991; "Orient [Haifa. Edited by …]", page 2312).
    """
    line = text[text.rfind("\n", 0, at) + 1 : at]
    opened = line.rfind("[")
    return (
        opened > line.rfind("]")
        and bool(line[opened + 1 :].strip())
        and bool(re.search(r"(?:[.()\d]|Illustrated)\s*$", line[:opened]))
    )


# "… with a new Introduction by Leon Botstein" (page 495).
_SECOND_CREDIT_RE = re.compile(r"\s+(?:with|and)\s+(an?\s[^.,;\[\]\n]{3,40}?\bby)\s+")
# A credit that lists its people sets commas between them and closes the clause
# after the last ("Translated by Heitor Moniz, Faustino Nascimento, Aurelia
# Pinheiro.", page 4395; "… Yuan Lin et al.", page 405).
_NAME_SEPARATOR_RE = re.compile(r",[ \t]+(?:and[ \t]+)?|[ \t]+(?:and|&)[ \t]+")
_LISTED_NAME_RE = re.compile(r"[^\W\d_a-zß-ÿ]\S*(?:[ \t]+\S+){1,8}")
# The numbers of the contents a person of the list translated ("[Nos. 1, 3]",
# page 92).
_NAME_SHARE_RE = re.compile(r"(?:[ \t]*\[Nos?\. [\d, –-]+\])?")
_NAME_LIST_END_RE = re.compile(r"[ \t]*(?:,?[ \t]*et al\b|[.;\[(\])]|$)", re.MULTILINE)


def _further_names(text: str, start: int) -> list[tuple[str, tuple[int, int]]]:
    """The people a credit lists after the first, each with its span.

    A list counts only as a whole: every member has the shape of a full name
    and the clause ends after the last. One name after a bare comma is none,
    because an affiliation or a place stands there too ("Harry Zohn, Brandeis
    University", page 1586; "Inter Nationes, Bad Godesberg", page 4118).
    """
    names = []
    listed = False
    start = _NAME_SHARE_RE.match(text, start).end()
    while separator := _NAME_SEPARATOR_RE.match(text, start):
        name = _TRANSLATOR_NAME_RE.match(text, separator.end())
        if not name:
            return []
        value = name.group(1)
        # The name grammar runs over the "and" before the last two of a list
        # ("…, Konrad Feilchenfeldt and Sandra H. Hawrylchak", page 1645).
        pair = value.split(" and ")
        if " by " in value or not all(map(_LISTED_NAME_RE.fullmatch, pair)):
            return []
        listed = (
            listed
            or separator.group(0).strip(", \t") in ("and", "&")
            or value.endswith(" et al")
            or len(pair) > 1
        )
        at = name.start(1)
        for person in pair:
            names.append((_flat(person), (at, at + len(person))))
            at += len(person) + len(" and ")
        start = _NAME_SHARE_RE.match(text, name.end(1)).end()
    if len(names) < 2 and not listed:
        return []
    return names if _NAME_LIST_END_RE.match(text, start) else []


# The source's mark of a doubtful attribution right after a name ("Translated
# by Jacqueline Des Gouttes (?)", page 675).
_UNCERTAINTY_MARK_RE = re.compile(r"\s*\(\?\)")


def _uncertain_after(text: str, start: int, name: str) -> bool:
    """Whether the credited name at start is followed by the mark "(?)"."""
    offset = text.find(name, start, start + len(name) + 8)
    if offset < 0:
        return False
    return bool(_UNCERTAINTY_MARK_RE.match(text, offset + len(name)))


def _outside_brackets(text: str, offset: int) -> bool:
    """Whether an offset lies outside every balanced bracket; a bracket the
    source never closes ("Ĭozef Rot [Joseph Roth (Eulogy), pp. 488-497", page
    1796) encloses nothing."""
    return not protected_mask(text)[offset]


def _own_statement(line: str) -> str:
    """A contents line up to its first cross-reference outside brackets."""
    for mark in _CROSS_REFERENCE_MARK_RE.finditer(line):
        if mark.start() > 0 and _outside_brackets(line, mark.start()):
            return line[: mark.start()].rstrip()
    return line


def _contents_text(section_text: str) -> str:
    """The contents list of a section, cut at a heading that starts another
    kind of section."""
    first_line_end = section_text.find("\n")
    if first_line_end < 0:
        return section_text
    end = _CONTENTS_END_RE.search(section_text, first_line_end + 1)
    return section_text[: end.start()] if end else section_text


def _lines(text: str, base: int):
    """The lines of text as str.splitlines() yields them, each with its offset."""
    offset = base
    for chunk in text.splitlines(keepends=True):
        parts = chunk.splitlines()
        yield (parts[0] if parts else ""), offset
        offset += len(chunk)


def _contributions(section_text: str) -> list[tuple[dict, dict]]:
    """Parse the contents lines of a publication into scoped contributions,
    each with the spans in section_text its parts were read from ("" names
    the whole contents line)."""
    contributions = []
    for list_block in _LIST_BLOCK_RE.finditer(section_text):
        first_nonempty = next(
            (ln.strip() for ln in list_block.group(1).splitlines() if ln.strip()),
            "",
        )
        if first_nonempty and _METADATA_LIST_OPEN_RE.match(first_nonempty):
            continue
        for raw_line, offset in _lines(list_block.group(1), list_block.start(1)):
            at = offset + len(raw_line) - len(raw_line.lstrip())
            spans = {"": (at, at + len(raw_line.strip()))}
            line = _own_statement(raw_line.strip())
            if len(line) < 3:
                continue
            scope: dict = {}
            rebuilt = None
            pages = next(
                (
                    match
                    for match in _CONTRIBUTION_PAGES_RE.finditer(line)
                    if _outside_brackets(line, match.start())
                ),
                None,
            )
            if pages:
                scope["pages"] = _flat(pages.group(1))
                spans["pages"] = spans["pageStart"] = spans["pageEnd"] = (
                    at + pages.start(1),
                    at + pages.end(1),
                )
                if _ARABIC_PAGES_RE.fullmatch(scope["pages"]):
                    numbers = [int(n) for n in _PAGE_NUMBER_RE.findall(pages.group(1))]
                    if numbers:
                        scope["pageStart"] = numbers[0]
                        scope["pageEnd"] = numbers[-1]
                remainder = _TRAILING_NOTE_RE.match(line[pages.end() :])
                after_pages = pages.end()
                line = line[: pages.start()].strip()
                # The bracket after the pages names the original of a translated
                # poem ("Die Riesin, p. 178 [\"La Géante\" … in ''Les Fleurs du
                # mal'', pp. (48)-49]", page 39).
                if remainder and not _CONTRIBUTION_NOTE_RE.match(line):
                    line = f"{line} [{remainder.group(1)}]"
                    rebuilt = (
                        at + after_pages + remainder.start(1),
                        at + after_pages + remainder.end(1),
                    )
            note = _CONTRIBUTION_NOTE_RE.match(line)
            if note:
                title = _flat(note.group(1))
                spans["title"] = (at, at + note.end(1))
                scope["note"] = _flat(note.group(2))
                if rebuilt is None:
                    spans["note"] = (at + note.start(2), at + note.end(2))
                elif "[" not in note.group(1) and note.group(2) == remainder.group(1):
                    spans["note"] = rebuilt
                if "note" in spans:
                    spans["credits"] = spans["note"]
                credits = _credits(f"[{note.group(2)}]")
                if credits:
                    scope["credits"] = credits
            else:
                tail_note = _CONTRIBUTION_NOTE_TAIL_RE.match(line)
                tail_credits = _credits(tail_note.group(3)) if tail_note else []
                if tail_note and tail_credits:
                    title = _flat(tail_note.group(1))
                    spans["title"] = (at, at + tail_note.end(1))
                    scope["note"] = _flat(tail_note.group(2))
                    spans["note"] = (
                        at + tail_note.start(2),
                        at + tail_note.end(2),
                    )
                    combined = _credits(f"[{tail_note.group(2)}]")
                    for cr in tail_credits:
                        if cr not in combined:
                            combined.append(cr)
                    scope["credits"] = combined
                    spans["credits"] = (
                        at + tail_note.start(2),
                        at + tail_note.end(3),
                    )
                else:
                    title = _flat(line)
                    spans["title"] = (at, at + len(line))
            contribution = {"title": title, **scope} if title else scope
            if contribution:
                contributions.append((contribution, spans))
    return contributions


def _pagination_flag(extent: dict | None, contributions: list[dict]) -> dict | None:
    """Report contents that run past the extent stated for them.

    The extent counts numbered and unnumbered pages: "444/(3)p." declares 447,
    so contents ending on the unnumbered page (445) stay inside it (page 1891).
    """
    numbered = (extent or {}).get("numbered")
    ends = [c["pageEnd"] for c in contributions if "pageEnd" in c]
    if numbered is None or not ends:
        return None
    total = numbered + extent.get("unnumbered", 0)
    if max(ends) <= total:
        return None
    return {
        "code": "contents-pagination-exceeds-extent",
        "detail": (
            f"The contents end at page {max(ends)}, the stated extent "
            f"{extent['raw']} counts {total} pages."
        ),
    }


def _bracket_name_candidates(text: str) -> list[tuple[str, str]]:
    """Name-shaped strings inside brackets, with the source line they stand in."""
    candidates = []
    for match in _BRACKET_RE.finditer(text):
        line_start = text.rfind("\n", 0, match.start()) + 1
        line_end = text.find("\n", match.end())
        context = _flat(text[line_start : line_end if line_end >= 0 else len(text)])
        for segment in match.group(1).split(","):
            value = _flat(segment)
            if _NAME_SHAPED_RE.match(value):
                candidates.append((value, context))
    return candidates


def _name_variants(text: str, credited: list[str]) -> list[dict]:
    """Spellings that differ slightly from a credited name, held unresolved.

    The source is not corrected: the variant is recorded with the line it stands
    in, and no identity between the two spellings is asserted.
    """
    variants: list[dict] = []
    seen: set[str] = set()
    for value, context in _bracket_name_candidates(text):
        if value in credited or value in seen:
            continue
        for name in credited:
            if len(value.split()) != len(name.split()):
                continue
            if value.split()[-1] != name.split()[-1]:
                continue
            if SequenceMatcher(None, value, name).ratio() < _VARIANT_SIMILARITY:
                continue
            seen.add(value)
            variants.append(
                {
                    "name": value,
                    "variantOf": name,
                    "status": "unresolved",
                    "sourceContext": context,
                    "provenance": "regex",
                }
            )
            break
    return variants


def is_author_page(categories: list[str]) -> bool:
    """Whether the page is filed under the authors of secondary literature."""
    return any("Authors" in category.split("(")[0] for category in categories)


def _page_kind(categories: list[str], publication_count: int) -> str:
    """The page type the card labels by, read from the source category path.

    A 'Secondary Literature / Authors' page is indexed under an author name, so
    its page title is a person and its publications are independent works.
    """
    if is_author_page(categories):
        return "author-page"
    return "edition-page" if publication_count > 1 else "single-publication"


def _header_regions(line: str) -> list[dict]:
    """Offsets within a header line of each part's year statement and imprint
    field, read by the grammar of lib.editions.parse_header_line.

    The imprint field of the last part runs to the end of the line where the
    text after the closing bold continues it, as parse_header_line joins it.
    """
    stripped = line.strip()
    lead = len(line) - len(line.lstrip())
    body, body_at = stripped, lead
    if stripped.startswith("'''"):
        rest = stripped[3:]
        body = rest.lstrip()
        body_at = lead + 3 + len(rest) - len(body)
    suffix = None
    if "'''" in body:
        cut = body.index("'''")
        header_text = body[:cut]
        suffix = body[cut + 3 :].strip() or None
    else:
        header_text = body
    if suffix and SERIES_RE.fullmatch(suffix):
        suffix = None
    bounds, position = [], 0
    for separator in COMPOUND_HEADER_RE.finditer(header_text):
        bounds.append((position, separator.start()))
        position = separator.end()
    bounds.append((position, len(header_text)))
    regions = []
    for index, (start, end) in enumerate(bounds):
        at = body_at + start
        match = HEADER_RE.match(header_text[start:end])
        if not match:
            regions.append({"imprint": (at, body_at + end)})
            continue
        field_end = at + match.end(2)
        if (
            suffix
            and index == len(bounds) - 1
            and _continues_imprint(match.group(2), suffix) is not None
        ):
            field_end = lead + len(stripped)
        regions.append(
            {
                "yearRaw": (at + match.start(1), at + match.end(1)),
                "imprint": (at + match.start(2), field_end),
            }
        )
    return regions


# An extent whose "p" the source left out, directly after the translator
# ("Translated by Jean-Paul Zimmermman. 503. Reprinted 1987", page 915).
_BARE_EXTENT_RE = re.compile(
    r"\b[Tt]ranslated by [^.\n\d]{3,60}\.\s+((\d{2,4})\.)(?=\s|$)"
)


def _extent_region(block: str) -> tuple[int, int] | None:
    """The span of the extent statement lib.editions reads from a block."""
    block = extent_statement(block)
    multi = MULTI_VOLUME_PAGE_COUNT_RE.search(block)
    if multi:
        return multi.span()
    slash = SLASH_PAGE_COUNT_RE.search(block)
    if slash:
        prefix = PREFATORY_PAGES_RE.search(block, 0, slash.start())
        return (prefix.start(1) if prefix else slash.start()), slash.end()
    standard = STANDARD_PAGE_COUNT_RE.search(block)
    if standard:
        prefix = PREFATORY_PAGES_RE.search(block, 0, standard.start())
        return (prefix.start(1) if prefix else standard.start()), standard.end()
    for pattern in (PAREN_PAGE_COUNT_RE, MALFORMED_PAGE_COUNT_RE):
        match = pattern.search(block)
        if match:
            return match.span()
    return None


def _first_line_end(text: str) -> int:
    """The end of the first line of text that holds a statement."""
    match = re.search(r"[^\n]*\S[^\n]*", text)
    return match.end() if match else 0


# The parts of a compound value whose own wording the source gives; a role,
# a mark such as "uncertain" and the numbers of a page range read from the
# notation beside them are no further passages.
_VALUE_PARTS = {
    "imprints": ("publisher", "place"),
    "extent": ("raw", "numbered", "unnumbered"),
    "credits": ("name", "creditLabel"),
    "container": ("title", "place", "issue", "pages", "columns"),
    "online": ("url", "note"),
}
_CONTRIBUTION_PARTS = ("title", "pages", "pageStart", "pageEnd", "note")


def publication_values(publication: dict):
    """Every value a publication publishes, in its order, as (field, part,
    path, value); the structural keys carry none."""
    for field, value in publication.items():
        if field in _PROVENANCE_EXCLUDED:
            continue
        if field == "contributions":
            for index, item in enumerate(value):
                for part in _CONTRIBUTION_PARTS:
                    if part in item:
                        yield field, part, (field, index, part), str(item[part])
                for number, credit in enumerate(item.get("credits", [])):
                    for part in _VALUE_PARTS["credits"]:
                        yield (
                            field,
                            f"credits.{part}",
                            (field, index, "credits", number, part),
                            credit[part],
                        )
        elif field in ("imprints", "credits"):
            for index, item in enumerate(value):
                for part in _VALUE_PARTS[field]:
                    if part in item:
                        yield field, part, (field, index, part), str(item[part])
        elif field in _VALUE_PARTS:
            for part in _VALUE_PARTS[field]:
                if part in value:
                    yield field, part, (field, part), str(value[part])
            if field == "container":
                for index, name in enumerate(value.get("authors", [])):
                    yield field, "authors", (field, "authors", index), name
        elif isinstance(value, list):
            for index, item in enumerate(value):
                yield field, None, (field, index), str(item)
        else:
            yield field, None, (field,), str(value)


def _region_of(regions: dict, path: tuple):
    """The region recorded for a value's path or for the nearest enclosing one."""
    for length in range(len(path), 0, -1):
        if path[:length] in regions:
            return regions[path[:length]]
    return None


def _value_spans(publication: dict, regions: dict, display) -> dict:
    """The evidence entry of every published value, grouped by field."""
    spans: dict[str, list[dict]] = {}
    for field, part, path, value in publication_values(publication):
        region = _region_of(regions, path)
        if isinstance(region, list):
            entry = category_gap(value, region)
        elif region == "page-title":
            entry = gap(value, "page-title")
        else:
            derivation = "language-code" if field == "languageCode" else None
            entry = locate(value, display, region, derivation)
        if part:
            entry = {"value": entry.pop("value"), "part": part, **entry}
        spans.setdefault(field, []).append(entry)
    return spans


def _places_of(publication: dict) -> list[str]:
    """Every place a publication was issued at, for the page-level place facet.

    An article carries its place in the container statement rather than in an
    imprint header; without it the article would not be findable under the place
    the source names for it.
    """
    container_place = publication.get("container", {}).get("place")
    return [
        *publication.get("places", []),
        *([container_place] if container_place else []),
    ]


def _credited_names(publications: list[dict]) -> list[str]:
    names: list[str] = []
    for publication in publications:
        for scope in (publication, *publication.get("contributions", [])):
            for credit in scope.get("credits", []):
                if credit["name"] not in names:
                    names.append(credit["name"])
    return names


def _governing_extent(text: str, block_end: int, section_start: int) -> dict | None:
    """The extent stated last between a publication block and its contents.

    A multi-volume set states each volume's extent before that volume's
    contents (page 1875), so a later contents list is measured against the
    extent it follows rather than the first volume's.
    """
    region = _mask(text[block_end:section_start])
    matches = list(_EXTENT_RE.finditer(region))
    if not matches:
        return None
    last = matches[-1]
    extent: dict = {"raw": last.group(0), "numbered": int(last.group(1))}
    if last.group(2):
        extent["unnumbered"] = int(last.group(2))
    return extent


# What may stand between a citation and its contents list: tags, blank lines and
# a subheading of the volume ("'''Band I: 1914-1916'''. 897/(1)p.", page 1674).
_BEFORE_CONTENTS_RE = re.compile(
    r"\s*(?:(?:<[^<>\n]*>|'''[^'\n]+'''[^'\n]{0,20}$)\s*)*", re.MULTILINE
)


# A contents list on an author page ends with its indented block or before the
# next numbered citation ("'''[2]'''. ''...", page 2051).
_CITED_CONTENTS_END_RE = re.compile(
    r"</div\b|(?<=</lst>)\s*<div\b|^'''\[\d+\]\.?'''\.?\s*(?:''|\\?[\"“])", re.MULTILINE
)


def _follows_directly(text: str, end: int, start: int) -> bool:
    """Whether nothing but subheadings parts the line of a citation from start."""
    line_end = text.find("\n", end)
    if line_end < 0 or line_end > start:
        return False
    return bool(_BEFORE_CONTENTS_RE.fullmatch(text, line_end, start))


def _attach_contributions(
    publications: list[tuple[int, int, dict]],
    sections: list[dict],
    text: str,
    *,
    cited: bool = False,
) -> None:
    """Attach a contents section to the publication block it follows, and
    record the pagination flag of each contents list against its extent.

    Between two cited publications can stand a third the rule does not read,
    so there a contents list belongs only to the citation right before it."""
    last_contents_start: dict[int, int] = {}
    last_contents_end: dict[int, int] = {}
    for section in sections:
        if not _CONTENTS_HEADING_RE.match(section["heading"].strip()):
            continue
        owner = None
        for start, end, publication in publications:
            if start < section["start"]:
                owner = (start, end, publication)
        if owner is None:
            continue
        block_start, block_end, publication = owner
        listed_to = last_contents_end.get(id(publication), block_end)
        if cited and not _follows_directly(text, listed_to, section["start"]):
            continue
        if _LANGUAGE_EDITION_RE.search(text, block_start, section["start"]):
            continue
        prev_start = last_contents_start.get(id(publication))
        if prev_start is not None and _SEE_BOUNDARY_RE.search(
            text, prev_start, section["start"]
        ):
            continue
        section_end = section["end"]
        if cited:
            ends = [start for start, _, _ in publications if start > section["start"]]
            if closing := _CITED_CONTENTS_END_RE.search(text, section["start"]):
                ends.append(closing.start())
            section_end = min([section_end, *ends])
        contents_slice = _contents_text(text[section["start"] : section_end])
        readings = _contributions(contents_slice)
        if not readings:
            continue
        last_contents_start[id(publication)] = section["start"]
        last_contents_end[id(publication)] = section["start"] + max(
            part_end for _, spans in readings for _, part_end in spans.values()
        )
        listed = publication.setdefault("contributions", [])
        for contribution, spans in readings:
            for part, (part_start, part_end) in spans.items():
                path = ("contributions", len(listed)) + ((part,) if part else ())
                publication["_regions"][path] = (
                    section["start"] + part_start,
                    section["start"] + part_end,
                )
            listed.append(contribution)
        if "online" not in publication:
            list_matches = list(_LIST_BLOCK_RE.finditer(contents_slice))
            if list_matches:
                tail_start = list_matches[-1].end()
                tail_text = contents_slice[tail_start:]
                if not _SEE_BOUNDARY_RE.search(tail_text):
                    online_read = _online(tail_text)
                    if online_read:
                        _put(publication, "online", online_read[0])
                        for part_key, (os, oe) in online_read[1].items():
                            publication["_regions"][("online", part_key)] = (
                                section["start"] + tail_start + os,
                                section["start"] + tail_start + oe,
                            )
        contributions = [contribution for contribution, _ in readings]
        # A set can paginate its volumes continuously (page 363) or anew (page
        # 1875), so the contents fit if they fit either extent.
        candidates = [
            extent
            for extent in (
                publication.get("extent"),
                _governing_extent(text, block_end, section["start"]),
            )
            if extent and "numbered" in extent
        ]
        extent = max(
            candidates,
            key=lambda item: item["numbered"] + item.get("unnumbered", 0),
            default=None,
        )
        flag = _pagination_flag(extent, contributions)
        if flag and flag not in publication["_flags"]:
            publication["_flags"].append(flag)


_PLACE_YEAR_RE = re.compile(r"(?:^|\s+)\d{4}(?:-\d{4})?$")
_EVENT_RUN_RE = re.compile(r"Programm: \d")


def _build_publication(
    edition: dict,
    fields: HeaderFields,
    block: str,
    start: int,
    end: int,
    language: str | None,
    language_region,
    attested: set[str],
    display,
    part: int = 0,
    page_title: str = "",
) -> dict:
    """One publication record, built only from its own source block.

    ``_regions`` maps the path of every value to the raw span of the page
    text its rule read it from, so its displayed position is mapped rather
    than searched; build_page_publications turns it into valueSpans.
    """
    header_line = edition["klawiter:headerLine"]
    body_at = start + len(header_line) if block.startswith(header_line) else start
    body = block[body_at - start :]
    masked_body = _mask(body)

    def at_body(span: tuple[int, int]) -> tuple[int, int]:
        return body_at + span[0], body_at + span[1]

    header = _header_regions(header_line)
    header = header[part] if part < len(header) else {}
    regions: dict = {}
    if "yearRaw" in header:
        year_span = (start + header["yearRaw"][0], start + header["yearRaw"][1])
        regions[("year",)] = regions[("yearRaw",)] = year_span

    imprint = _flat(fields.imprint or "")
    publisher, places, pairs, imprint_flag = _split_imprint(fields, attested)
    if imprint and "imprint" in header:
        imprint_span = (start + header["imprint"][0], start + header["imprint"][1])
    else:
        # The statement at the header: the header line and the first body line.
        imprint_span = (start, body_at + _first_line_end(masked_body))
    if not imprint:
        # A compound header shares one tail among its parts, so the tail names
        # the imprint of none of them in particular.
        tail = None if "compound-header" in fields.flags else fields.description
        publisher, places = _body_imprint(
            masked_body, edition.get("schema:datePublished"), tail
        )
    # The header of page 33 repeats the year after the place, that of page 5058
    # gives the run of the set in its position.
    places = [_PLACE_YEAR_RE.sub("", place) for place in places]
    places = [place for place in places if place]
    for key in ("imprint", "publisher", "places", "imprints"):
        regions[(key,)] = imprint_span
    if len(pairs) > 1 and imprint:
        raw_imp = block[imprint_span[0] - start : imprint_span[1] - start]
        seg_spans: list[tuple[int, int]] = []
        cursor = 0
        for sep in re.finditer(r"\s+/\s+", raw_imp):
            seg_spans.append((imprint_span[0] + cursor, imprint_span[0] + sep.start()))
            cursor = sep.end()
        seg_spans.append((imprint_span[0] + cursor, imprint_span[1]))
        if len(seg_spans) == len(pairs):
            for idx, seg_span in enumerate(seg_spans):
                regions[("imprints", idx)] = seg_span
            for p_idx, place_val in enumerate(places):
                for idx, pair in enumerate(pairs):
                    if pair.get("place") == place_val:
                        regions[("places", p_idx)] = seg_spans[idx]
                        break
    series = _series(masked_body)

    publication: dict = {
        "id": f"klawiter:publication/{edition['@id'].rsplit('/', 1)[1]}"
    }
    _put(publication, "year", edition.get("schema:datePublished"), int)
    _put(publication, "yearRaw", edition.get("klawiter:yearRaw"))
    title = _title(masked_body)
    # The run of an event stands before its publication's description (page 2070).
    if title and _EVENT_RUN_RE.match(title[0]):
        title = _flat(page_title), None
    # '"Maria Stuart" in Stefan Zweig. ''Maria Stuart * Marie Antoinette. Zwei
    # Romane'' (page 4098) opens with a part; the page describes the volume.
    host = _VOLUME_HOST_RE.search(masked_body)
    if title and host and _folded(host.group(1)) == _folded(page_title):
        title = _flat(host.group(1)), host.span(1)
    if title:
        _put(publication, "title", title[0])
        regions[("title",)] = at_body(title[1]) if title[1] else "page-title"
    elif (
        block.startswith(header_line)
        and "compound-header" not in fields.flags
        and (inline := _inline_header_title(header_line))
    ):
        _put(publication, "title", inline[0])
        regions[("title",)] = (start + inline[1][0], start + inline[1][1])
    elif "compound-header" not in fields.flags and (opening := _opening_title(body)):
        _put(publication, "title", opening[0])
        regions[("title",)] = at_body(opening[1])
    _put(publication, "imprint", imprint)
    _put(publication, "publisher", publisher)
    _put(publication, "places", places)
    _put(publication, "imprints", pairs)
    _put(publication, "language", language)
    _put(publication, "languageCode", language_to_iso(language) if language else None)
    if language_region is not None:
        regions[("language",)] = regions[("languageCode",)] = language_region
    own_text = masked_body
    if listed := _listed_statement(body):
        own_text = own_text[: listed[0]] + body[slice(*listed)] + own_text[listed[1] :]
    own_text = _own_block(publication_statement(own_text))
    statement = _edition_statement(own_text, edition.get("schema:datePublished"))
    if statement:
        _put(publication, "editionStatement", statement[0])
        regions[("editionStatement",)] = at_body(statement[1])
    _put(
        publication,
        "extent",
        _extent(
            edition.get("klawiter:pageCountRaw"), edition.get("schema:numberOfPages")
        ),
    )
    extent_span = _extent_region(block)
    if not extent_span and (bare := _BARE_EXTENT_RE.search(own_text)):
        _put(publication, "extent", _extent(bare[1], int(bare[2])))
        extent_span = (body_at - start + bare.start(1), body_at - start + bare.end(1))
    if extent_span:
        regions[("extent",)] = (start + extent_span[0], start + extent_span[1])
    set_reference = None if series else _set_reference(masked_body)
    if set_reference:
        _put(publication, "series", set_reference[0])
        _put(publication, "seriesVolume", set_reference[1])
        for key, span in set_reference[2].items():
            regions[(key,)] = at_body(span)
    elif series:
        _put(publication, "series", series["series"])
        _put(publication, "seriesVolume", series["volume"])
        _put(publication, "seriesGloss", series["gloss"])
        series_span = at_body((series["start"], series["end"]))
        for key in ("series", "seriesVolume", "seriesGloss"):
            regions[(key,)] = series_span
        note = _series_note(masked_body, series["end"])
        if note and (not statement or note[0] != statement[0]):
            _put(publication, "note", note[0])
            regions[("note",)] = at_body(note[1])
    readings = _credit_readings(own_text)
    _put(publication, "credits", [credit for credit, _ in readings])
    for index, (_, spans) in enumerate(readings):
        for key, span in spans.items():
            regions[("credits", index, key)] = at_body(span)
    container = _container(masked_body, attested)
    if container and title and title[1]:
        between = masked_body[title[1][1] : container[1]["title"][0]]
        if _OTHER_TEXT_RE.search(between):
            container = None
    for key, read in (
        ("container", container),
        ("online", _online(masked_body)),
    ):
        if read:
            _put(publication, key, read[0])
            for part_key, span in read[1].items():
                regions[(key, part_key)] = at_body(span)
    if "container" not in publication and title and title[1]:
        volume = _volume_of_text(
            display, at_body(title[1]), end, edition.get("schema:datePublished")
        )
        if volume:
            publication["container"] = volume[0]
            regions |= {("container", part): span for part, span in volume[1].items()}
    host = regions.get(("container", "title"))
    if host and not places and "place" not in publication["container"]:
        if town := _town_behind(display, host, attested):
            publication["container"]["place"] = town[0]
            regions[("container", "place")] = town[1]
    publication["sourceSlice"] = _source_slice(block, start, end, display)
    publication["_regions"] = regions

    flags = []
    if not places:
        flags.append(
            {
                "code": "missing-location",
                "detail": "The publication header names no place of publication.",
            }
        )
    if imprint_flag:
        flags.append(imprint_flag)
    publication["_flags"] = flags
    return publication


def _complete_volume(publication: dict, display, person: str | None) -> None:
    """Add what the source states behind the name of a publication's volume.

    ``person`` is the title of an author page. The page's person is linked with
    every text there, so only the other authors of a text are added.
    """
    regions = publication["_regions"]
    host = regions.get(("container", "title"))
    shown = displayed_span(display, *host) if host else None
    if shown:
        container = publication["container"]
        for part, span in _further_numbers(display.text, shown[1], container).items():
            container[part] = _flat(display.text[slice(*span)])
            regions[("container", part)] = raw_span(display, *span)
        if "columns" in container:
            # Pages behind the columns belong to another volume (page 3718).
            container.pop("pages", None)
        for span in volume_authors(display.text, shown[1]):
            authors = container.setdefault("authors", [])
            regions[("container", "authors", len(authors))] = raw_span(display, *span)
            authors.append(_flat(display.text[slice(*span)]))
    title = regions.get(("title",))
    title = displayed_span(display, *title) if isinstance(title, tuple) else None
    if not title or not person:
        return
    surnames = {_folded(name.split(",")[0]) for name in person.split(" / ")}
    for span in text_authors(display.text, title):
        name = _flat(display.text[slice(*span)])
        if surnames & {_folded(word) for word in re.split(r"[\s,]+", name)}:
            continue
        credits = publication.setdefault("credits", [])
        regions[("credits", len(credits), "name")] = raw_span(display, *span)
        credits.append({"role": "author", "name": name})


def _source_slice(block: str, start: int, end: int, display) -> dict:
    source_slice = {
        "start": start,
        "end": end,
        "sha256": hashlib.sha256(block.encode("utf-8")).hexdigest(),
    }
    if span := displayed_span(display, start, end):
        source_slice["textStart"], source_slice["textEnd"] = span
    return source_slice


# What follows an edition statement that dates it: ", 1945", " of 1936", a
# bracketed extent before the year ("5th edition [116p.], 2000", page 675), or
# an imprint closing the same clause ("23rd edition, Éditions Grasset, Paris,
# 2004", page 675). A sentence break or semicolon ends the clause. After a colon
# the statement introduces a whole description ("2nd edition: Computer File
# Online Resource. 438p. 1999", page 405).
_EDITION_DATE_RE = re.compile(
    r"\s*(?:,|:|\bof\b|\bin\b)?\s*(?:\[[^\[\]\n]*\]\s*,?\s*)?\(?(\d{4})\b"
    r"|,(?:[^;.\n]|\.(?=\S)){0,80}?\b(\d{4})\b"
    r"|:[^;\n]{0,80}?\b(\d{4})\b"
)


# Where a block turns from its publication to another one: the later editions
# after a double slash ("161p. // 2nd edition. 168p. 1960", page 474), the
# original of a translation ("Englsih original:", page 6423) and the book a
# review discusses (page 3547). The sections on reprints and translations follow
# under their own headings (page 317).
_TURN_RE = re.compile(
    r"(?<=[.\]])\s*//\s|\bThis is an? review of\b"
    r"|^[ \t':]*[A-Z][a-z]+ original\b[^\n:']{0,30}:"
    r"|^[ \t:]*'''[ \t]*(?:Translations?|Reprint(?:s|ed)?)\b",
    re.MULTILINE,
)
# A note on the work names editions of its own ("NB: … 1st edition. 248p.
# Paris", page 6369).
_WORK_NOTE_RE = re.compile(r"\bNB:[^\n]*")


def _own_block(text: str) -> str:
    """The part of a block that describes its own publication, at its offsets."""
    turn = _TURN_RE.search(text)
    text = text[: turn.start()] if turn else text
    return _WORK_NOTE_RE.sub(lambda note: " " * len(note.group(0)), text)


def _edition_statement(
    block_body: str, year: int | str | None = None
) -> tuple[str, tuple[int, int]] | None:
    """The edition statement of this publication with its span, or None.

    A statement dated with another year than the publication's records a later
    printing ("124/(1)p. … 2nd edition, 1945; 3rd edition, 1946" under the 1944
    header of page 675; "2nd edition of 1936 published online" under 1933 on
    page 4124), not the edition this block describes.
    """
    block_body = _own_block(block_body)
    # The volumes of a set have editions of their own ("Vol. 1. … 2nd edition
    # entitled …", page 92).
    if volume := _SUB_VOLUME_HEAD_RE.search(block_body):
        block_body = block_body[: volume.start()]
    # Blank bracket contents in place, so offsets still address block_body.
    without_brackets = _BRACKET_RE.sub(lambda m: " " * len(m.group(0)), block_body)
    for match in _EDITION_STATEMENT_RE.finditer(without_brackets):
        dated = _EDITION_DATE_RE.match(block_body, match.end())
        if dated and next(filter(None, dated.groups())) != str(year):
            # The reprint history starts here; what follows lists later
            # printings ("2nd edition 1936. … 3rd edition. 370p. 1938").
            return None
        # The source types the figure one as a small letter on some pages
        # ("*lst edition. 17,000 copies. 1952", page 33).
        statement = re.sub(r"^lst\b", "1st", _flat(match.group(1)))
        return statement, match.span(1)
    kind = _EDITION_KIND_RE.search(without_brackets)
    return (_flat(kind.group(1)), kind.span(1)) if kind else None


def imprint_publisher(text: str, attested_places: set[str]) -> str | None:
    """The publisher the flat compatibility field takes from the source.

    It is the publisher of the first publication whose header also names a
    place, split exactly as the publication layer splits it, so the flat field
    and the layer never disagree. A header without a place is left alone,
    because its single segment can equally be a publisher, a place or a country
    ("[1984]: Czechoslovakia" on a film page).

    Where the header marks the publisher as unknown ("[s.n.], Tiranë", page
    5126), the flat field keeps that mark: the flat layer has no state for an
    attested absence, and an empty field would be filled by the enrichment.
    """
    if not text:
        return None
    for line in text.splitlines():
        if not EDITION_HEADER_RE.match(line) or LOCATOR_HEADER_RE.match(line):
            continue
        for fields in parse_header_line(line):
            publisher, places, _, _ = _split_imprint(fields, attested_places)
            if places and not publisher:
                first = _flat((fields.imprint or "").split(",")[0])
                publisher = first if first in ABSENCE_MARKS else None
            if publisher and places:
                return publisher
    return None


def first_publication_fields(
    page_id: int,
    text: str,
    page_title: str,
    categories: list[str],
    attested_places: set[str],
) -> dict | None:
    """Flat year, extent and publisher of the page's first publication.

    Returns None for a page without a publication layer, whose flat fields
    keep coming from the body patterns. On a page with a layer the three flat
    fields describe one publication, the first in source order, so the flat
    record never joins one publication's year to another's extent (page 23:
    the 1936 imprint beside the 274 pages of the 1954 edition). A field the
    first publication lacks stays empty. The publisher is taken only where the
    publication also names a place, as before; an attested absence mark
    ("[s.n.], Tiranë", page 5126) is kept, because the flat layer has no other
    state for it and an empty field would be filled by the enrichment.
    """
    regions: list[dict] = []
    layer = build_page_publications(
        page_id=page_id,
        text=text,
        page_title=page_title,
        categories=categories,
        attested_places=attested_places,
        regions_out=regions,
    )
    if not layer:
        return None
    first = layer["publications"][0]
    publisher = None
    if first.get("places"):
        publisher = first.get("publisher")
        if not publisher:
            mark = _flat((first.get("imprint") or "").split(",")[0])
            publisher = mark if mark in ABSENCE_MARKS else None
    publisher_span = regions[0].get(("publisher",))
    # "London: Opus Publishers / Beirut: Dār al-Rāfidayn" (page 5029) pairs each
    # house with its place; the flat record keeps the first of both.
    if publisher_span and ("places", 1) in regions[0] and " / " in (publisher or ""):
        stated = text[slice(*publisher_span)]
        if publisher not in _flat(stated.replace("''", "")):
            publisher = publisher.split(" / ")[0]
            at = stated.find(publisher)
            publisher_span = (
                (publisher_span[0] + at, publisher_span[0] + at + len(publisher))
                if at >= 0
                else None
            )
    places = _places_of(first)
    location = places[0] if places else None
    location_span = (
        regions[0].get(("places",)) or regions[0].get(("places", 0))
        if first.get("places")
        else regions[0].get(("container", "place"))
    )
    translator = None
    translator_span = None
    for idx, credit in enumerate(first.get("credits", [])):
        if credit.get("role") == "translator" and credit.get("name"):
            translator = credit["name"]
            translator_span = regions[0].get(("credits", idx, "name"))
            break
    # The raw regions the values were read from, for the flat record's
    # field evidence (stage 03 field_spans).
    spans = {
        "year": regions[0].get(("year",)),
        "publisher": publisher_span,
        "page_count": regions[0].get(("extent",)),
        "location": location_span,
        "translator": translator_span,
    }
    result = {
        "year": first.get("year"),
        "page_count": (first.get("extent") or {}).get("numbered"),
        "publisher": publisher,
        "location": location,
        "translator": translator,
        "spans": {field: span for field, span in spans.items() if span},
    }
    # A thesis cites itself without an imprint, so the body patterns still read
    # its place; every other citation states or lacks its own.
    if _THESIS_CITATION_RE.match(text) and not EDITION_HEADER_RE.match(
        text, first["sourceSlice"]["start"]
    ):
        result["headerless"] = True
    return result


# The first statement of a page without a publication header: the lines the
# described publication stands in, read before any reprint list, translations
# section, review list, note or cross-reference that follows it.
_STATEMENT_SKIP_RE = re.compile(
    r"^\s*(?:\[{1,2}Category:|\{\{DEFAULTSORT|</?lst\b[^>\n]*>?\s*$|__[A-Z]+__\s*$"
    r"|<!--|$)",
    re.IGNORECASE,
)
# The list tag stands on the line of its first item on some pages (page 2352).
_LIST_TAG_RE = re.compile(r"^\s*<lst\b[^>\n]*>\s*", re.IGNORECASE)
# A line that only labels what follows: a bold label ("'''Volume:'''",
# "'''English'''", "'''Printed in'''"), a wiki heading ("===German===") or the
# bracket of an original title alone ("[Joseph Fouché. Bildnis eines
# politischen Menschen]", page 1838).
_STATEMENT_LABEL_RE = re.compile(
    r"^\s*(?:'''[^']{1,60}'''\s*:?|={2,}[^=\n]+={2,}|\[[^\[\]\n]+\]\.?)\s*$"
)
# A statement that names its container on the next line ('"Virata" in:').
_STATEMENT_CONTINUES_RE = re.compile(r"\bin\s*:?\s*$")
# A bold header of any bracket, including the year forms the edition grammar
# does not read ("'''[196-?]: Foreign Languages Publishing House, Moscow'''")
# and a numbered header that states its year after the number ("'''[1]. 1934:
# Herbert Reichner Verlag, Wien'''", page 53).
_ANY_HEADER_RE = re.compile(
    r"'''\s*\[[^\]\n]*\]\s*[:.]\s*(?:(?:ca\.\s*)?\d{4}\s*[:.]\s*)?(.+?)'''"
)
# The bracket directly after a container title names the container's place
# ("in ''Neue Freie Presse'' [Wien]", "in [[Yin xian ji]] [Beijing 2000]").
_CONTAINER_BRACKET_RE = re.compile(
    r"\bin\s*:?\s*(?:''[^\n]+?''|\[\[[^\]\n]+\]\])\s*\[([^\[\]\n]+)\]"
)
# "Place: Publisher, YEAR" with any publisher wording, also inside brackets or
# with a parenthesized place ("[München: Heller Verlag 1936]", "(Tallinn):
# Monokkel, 1999", "(La Tour d'Aigues): Éditions de l'Aube, (1998)").
_LOOSE_IMPRINT_RE = re.compile(
    r"(?:^|(?<=[.;\]]\s)|(?<=[.;\]]\s\s)|(?<=[\[(]))\(?([^\W\d_][^:;.\n\[\]()]{0,40})\)?:\s+"
    r"([^:\n\[\]]{2,80}?),?\s+\(?(?:1[789]|20)\d{2}\b",
    re.MULTILINE,
)
# Undated "Place: Publisher, No. N" imprint (page 2444: "94p. Marburg:
# Deutsche Blindenstudienanstalt, No. 1503 [Printed in braille]").
_UNDATED_NO_IMPRINT_RE = re.compile(
    r"(?:^|(?<=[.;\]]\s))([^\W\d_][^:;.\n\[\]()]{1,30}):\s+"
    r"([^\W\d_][^:\n\[\],]{2,80}?),\s+No\.\s*\d+\b",
    re.MULTILINE,
)


def _statement_lines(text: str) -> list[tuple[int, int, str]]:
    """Start, end and wording of each line of the first statement of a page.

    A label, heading or header joins the line after it, and a line ending in
    "in" joins the first item it introduces, one item and no more: the items
    after it are further printings, not the described publication.
    """
    lines: list[tuple[int, int, str]] = []
    offset = 0
    for line_with_end in text.splitlines(keepends=True):
        line = line_with_end.rstrip("\r\n")
        if not _STATEMENT_SKIP_RE.match(line):
            tag = _LIST_TAG_RE.match(line)
            lead = tag.end() if tag else 0
            lines.append((offset + lead, offset + len(line), line[lead:]))
        offset += len(line_with_end)
    count = min(1, len(lines))
    while 0 < count < len(lines) and (
        _STATEMENT_LABEL_RE.match(lines[count - 1][2])
        or _STATEMENT_CONTINUES_RE.search(lines[count - 1][2])
    ):
        count += 1
    return lines[:count]


def first_statement_span(text: str) -> tuple[int, int] | None:
    """Raw character span (start, end) of _first_statement(text) in text."""
    lines = _statement_lines(text)
    return (lines[0][0], lines[-1][1]) if lines else None


# The compiler's note above the statement ("Note: VIST = Volumes / Individual
# Stories / Translations", page 272).
_PAGE_NOTE_RE = re.compile(r"\A\s*'''Notes?:?'''[^\n]*")
_LINE_LEAD_RE = re.compile(
    r"[\s:*#]*(?:(?:''')?\[(?:\d+|[IVX]+)\](?:''')?\s*\.?(?:''')?\s*\.?\s*)?"
)


_REMARK_RE = re.compile(r"\bThis (?:is|was)\b")
# A title that closes before its gloss and the volume part it belongs to
# ('"Dickens" [Dickens] / Tri majstora', page 6025) or before a remark in
# parentheses that quotes a name itself (page 6938).
_TITLE_HEAD_RE = re.compile(r"([^\"\n]+?)\\?\" (?:\[[^\]\n]*\] / |\()")
_HOST_LEAD_RE = re.compile(r"(?:[^()\n]*\) )?in (?=''|\[\[|[A-Z])")


def page_citation(text: str, attested: set[str]) -> Citation | None:
    """The citation a page without a publication header opens with.

    '"Title" in:' continues with the first item of the list below it, so the
    line break and the list tag between them are read as blanks.
    """

    def blank(match: re.Match[str]) -> str:
        return " " * len(match.group(0))

    lines = _statement_lines(_PAGE_NOTE_RE.sub(blank, text))
    while lines and _STATEMENT_LABEL_RE.match(lines[0][2]):
        lines = lines[1:]
    if not lines or _ANY_HEADER_RE.match(lines[0][2]):
        return None
    start = lines[0][0]
    line = re.sub(r"\n|<lst\b[^>\n]*>", blank, text[start : lines[-1][1]])
    lead = _LINE_LEAD_RE.match(line).end()
    cite = read_citation(line[lead:], attested)
    # A remark between title and host leads to another text (page 3324).
    if not cite or (cite.host and _REMARK_RE.search(line[lead:][: cite.host[0]])):
        return None
    cite = cite.shifted(start + lead)
    if head := _TITLE_HEAD_RE.match(text, *cite.title):
        cite.title = head.span(1)
    if cite.host and (lead_in := _HOST_LEAD_RE.match(text, *cite.host)):
        cite.host = (lead_in.end(), cite.host[1])
    return cite


# The name of a volume before its bracket. In the displayed text no markup bounds
# it, so its colons and quotation marks would end the reading too early.
_PLAIN_HOST_RE = re.compile(
    r"(?<=[\"”\]])\s*in:?\s+(?=[\"“\w])([^\[\]\n]{2,160}?)(?=\s*\[)"
)
_HOST_MARKS = str.maketrans({":": ";", '"': "q", "“": "q", "”": "q"})


# '"Qianyan" [Stefan Zweig's foreword]:' above a list of its printings (page 6158).
_LISTED_PRINTINGS_RE = re.compile(
    r"\s*(?P<title>[\"“][^\n\"“”]+[\"”](?:\s*\[[^\n]*\])?)\s*(?:in\s*\"?)?\s*:?[ \t]*\n\s*"
    r"(?P<host>[^\[\]\n\"“]{3,160}\[[^\[\]\n]*\d{4}\][^\n]*?\bpp?\. ?[\d(][^\n]*)"
)


# A text named only by its original title, or a volume cited with its imprint:
# '[Morgenlicht] in Yin xian ji [Beijing 2000], No. 24, p. 31' (page 1259),
# '"Vignette" in Der klingende Garten. Edited by A. Martin. Leipzig: Verlag der
# Dichtergabe, 1912, p. 149' (page 7347).
_GLOSSES = r"(?:\s*(?:\[[^\n\]]*\]|\([^\n)]*\)))*"
_TEXT_IN_RE = re.compile(
    r"\s*(?:\[\d+\]\. [^\n\"“]{1,30}:\s+)?"
    rf"(?:[\"“](?:(?![\"”]\s*[\[(])[^\n])+?[\"”]{_GLOSSES}|[\"“][^\n\"“”]+|\[[^\n\]]{{5,}}\])"
    r"\s+in:?\s+(?:\[\d+\]\.\s+)?(?=[\"“']?[^\W\d_a-z])"
)
_PLACE_BEFORE_COLON = r"\(?[^.:\[\],\n]{2,45}: "
_VOLUME_END_RE = re.compile(
    r" ?[\[{]|\. (?=(?:Edited|Selected|Compiled|Translated|Translator|Introduction|"
    r"Foreword|Contributions|Frontispiece|Illustrated|Newly|Commemorative|By|Mitgeteilt)\b"
    r"|\d+(?:/\(\d+\))?p\.|\d+(?:st|nd|rd|th)\b|\d+ vols?\."
    rf"|{_PLACE_BEFORE_COLON})|(?<=[?!]) (?={_PLACE_BEFORE_COLON}|\d+p\.)"
)
_YEAR_AND_PAGES = (
    r"(?:(?P<number>(?:Vol\. \d+[,:] ?)?No\. \d[\d\-/]*|\d+:\d[\d\-/]*"
    r"|Vol\. (?:\d+|[IVXLC]+)|(?<=, )\d{1,3}(?:/\d{1,3})?) \[(?:[^\[\]\n]* )?"
    r"|(?<!\d))%s(?!\d)(?:(?:/| and )\d{4})?\]?,?"
    r"(?P<issue> (?:Vol\. \d+)?(?:,? ?Nos?\. \d[\d.\-/]*)?,)?"
    r" pp?\. ?(?P<pages>\(?[\divxlc][\d()ivxlc\-–]*)"
)


def _volume_before_year(text: str, year: object) -> dict[str, tuple[int, int]]:
    """The volume between the "in" of an opening line and the year of the record.

    The year has to stand right before the pages, and no other pages before it.
    """
    lead = _TEXT_IN_RE.match(text)
    if not lead or not year:
        return {}
    start = lead.end()
    line = text[start:].split("\n")[0]
    name = _VOLUME_END_RE.search(line)
    if not name:
        return {}
    pattern = re.compile(_YEAR_AND_PAGES % re.escape(str(year)[:4]))
    found = pattern.search(line, name.start())
    if not found or re.search(r"\bpp?\. ?[\d(]", line[name.start() : found.start()]):
        return {}
    title = (0, name.start())
    if re.fullmatch(r"[\"“][^\"“”]+[\"”]", line[slice(*title)]):
        title = (1, name.start() - 1)
    if line[slice(*title)].count('"') % 2:
        return {}
    spans = {"title": title, "pages": found.span("pages")}
    if found["issue"]:
        spans["issue"] = (found.start("issue") + 1, found.end("issue") - 1)
    elif found["number"]:
        spans["issue"] = found.span("number")
    return {part: (start + a, start + b) for part, (a, b) in spans.items()}


def cited_container(text: str, year: object) -> dict[str, tuple[int, int]]:
    """The volume or journal a page's text stands in, as spans of the displayed text.

    For a page without a publication layer that opens with '"Title" in Volume
    [Place, year], No. 4, pp. 1-9'. Empty where no such citation opens the page
    or where its year is not the year of the record, which then describes
    another publication (page 7007).
    """

    def mask(match: re.Match[str]) -> str:
        name = match[1]
        if "See" in name or _PAGES_WORD_RE.search(name):
            return match[0]
        return match[0][: -len(name)] + name.translate(_HOST_MARKS)

    cite = page_citation(_PLAIN_HOST_RE.sub(mask, text), set())
    if not (cite and cite.host) and (listed := _LISTED_PRINTINGS_RE.match(text)):
        # Read as if the first line of the list followed "in", then moved back.
        head = text[: listed.end("title")] + " in "
        joined = head + text[listed.start("host") : listed.end("host")]
        cite = page_citation(_PLAIN_HOST_RE.sub(mask, joined), set())
        if cite and cite.host and cite.host[0] >= len(head):
            by = listed.start("host") - len(head)
            for name in ("host", "year", "issue", "pages"):
                if span := getattr(cite, name):
                    setattr(cite, name, (span[0] + by, span[1] + by))
    if not cite or not cite.host:
        return _volume_before_year(text, year)
    if year and cite.year and text[slice(*cite.year)][:4] != str(year)[:4]:
        return _volume_before_year(text, year)
    start, end = cite.host
    # A number set before the bracket is the item's, not part of the name (page 7369).
    if number := re.search(r",\s*No\. \d+$", text[start:end]):
        end = start + number.start()
    if re.fullmatch(r"[\"“][^\"“”]+[\"”]", text[start:end]):
        start, end = start + 1, end - 1
    issue = cite.issue
    # Inside a bracket the number belongs to the series named there (page 7367).
    if issue and re.search(r"\[[^\[\]\d]+, $", text[end : issue[0]]):
        issue = None
    parts = {"title": (start, end), "issue": issue, "pages": cite.pages}
    parts = {name: span for name, span in parts.items() if span}
    parts |= _further_numbers(text, end, parts)
    if "columns" in parts:
        # Pages behind the columns belong to another volume (page 3718).
        parts.pop("pages", None)
    return parts


def _further_numbers(
    text: str, at: int, known: Mapping[str, object]
) -> dict[str, tuple[int, int]]:
    """Number and pages behind the name of a volume that the citation left open."""
    found = numbers_behind(text, at)
    return {part: span for part, span in found.items() if part not in known}


def container_town(
    text: str, container: Mapping[str, tuple[int, int]]
) -> tuple[int, int] | None:
    """The town in the bracket behind the volume cited_container found."""
    if "title" not in container:
        return None
    at = container["title"][1]
    at += text[at : at + 1] in ('"', "”")
    return bracket_town(text, at, _attested_places())


@functools.cache
def _attested_places() -> frozenset[str]:
    return frozenset(load_attested_places())


def _record_statement(text: str, year: object) -> tuple[int, int, int] | None:
    """Start and end of the opening line, and where the year of its imprint stands.

    The year behind a comma closes the imprint. Without one the first mention
    counts, so nothing behind a date in the title is read (page 1663).
    """
    if not year:
        return None
    start = len(text) - len(text.lstrip())
    end = text.find("\n", start)
    end = len(text) if end < 0 else end
    number = re.escape(str(year)[:4])
    found = re.compile(rf",\s*\(?({number})\b").search(text, start, end)
    if found:
        return start, end, found.start(1)
    at = text.find(str(year)[:4], start, end)
    return (start, end, at) if at >= 0 else None


# What the reader of names takes along on these pages and is no name: the
# container (page 5415), assistants (2687, 2703), a purpose (7326), a volume
# number (3979).
_NAME_OVERRUN_RE = re.compile(
    r"\s+(?:in\s+(?=[^\W\d_a-z])|with the assistance of\b|for the\b)"
    r"|\.\s+[IVXLC]+\.\s"
)


def record_credits(text: str, year: object) -> list[tuple[dict, dict]]:
    """The editors and contributors a page without a publication layer states.

    They stand in its opening line before the year of the imprint; a later one
    belongs to a source, a review or a reprint. The translator is a field of
    the record and is left out. A foreword to a series is none to the book
    (page 837).
    """
    line = _record_statement(text, year)
    if not line:
        return []
    start, _, stop = line
    found = []
    for credit, spans in _credit_readings(text[start:stop]):
        label = credit["creditLabel"]
        if credit["role"] == "translator" or re.search(r"\bseries\b", label):
            continue
        first, last = (start + at for at in spans["name"])
        if overrun := _NAME_OVERRUN_RE.search(text, first, last):
            last = overrun.start()
        # "Brasil, um país do futuro? Edited by" (page 2761).
        label = re.split(r"[?!]\s+", label)[-1]
        name = _flat(text[first:last])
        found.append(({**credit, "name": name, "creditLabel": label}, (first, last)))
    return found


# A quotation about the copy (page 166), a printer (1980) and a volume of the set (3299).
_RECORD_SERIES_NOTE_RE = re.compile(r"[“\"]|Printed\b|Vol\. [IVX\d]+$")
# Page 2179 spells the bracket of page 2177 out as "Reihe 1, Deutsche Sprache und
# Literatur, 1136", so the "1" there counts the subseries and no volume.
_SUBSERIES_NUMBER_RE = re.compile(r"Europäische Hochschulschriften\. [^,\d]+, 1$")
_RECORD_SERIES_END_RE = re.compile(
    r"\.\s+(?:Ph\.\s?D|Series edited by|General Editors?:)"
)


def record_series(text: str, year: object) -> dict[str, tuple[int, int]]:
    """Series and volume number of a page without a publication layer, as spans.

    The series stands in a labelled bracket of the opening line or in the
    bracket directly behind the year of the imprint. Behind the date of a
    newspaper the bracket names its edition or number (pages 2024 and 2069),
    and a printing or a copy count is a note.
    """
    line = _record_statement(text, year)
    if not line:
        return {}
    start, end, at = line
    opened = _SERIES_LABEL_RE.search(text, start, end)
    if opened:
        first = opened.end()
    elif re.search(r",\s*\(?$", text[start:at]):
        behind = re.compile(r"\d{4}\)?\s*\[(?=[^\[])").match(text, at, end)
        if not behind:
            return {}
        first = behind.end()
    else:
        return {}
    last = text.find("]", first, end)
    if last < 0 or "[" in text[first:last]:
        return {}
    if cut := _RECORD_SERIES_END_RE.search(text, first, last):
        last = cut.start()
    first += len(text[first:last]) - len(text[first:last].lstrip())
    value = text[first:last]
    if _SERIES_NOTE_RE.search(value) or _RECORD_SERIES_NOTE_RE.match(value):
        return {}
    volume = re.search(r",\s*(?:(?:Vol|No)\.\s*)?(\d{1,4})\s*$", value)
    if not volume or _SUBSERIES_NUMBER_RE.match(value):
        return {"title": (first, last)}
    return {
        "title": (first, first + volume.start()),
        "volume": (first + volume.start(1), first + volume.end(1)),
    }


_TWO_SERIES_RE = re.compile(r"([^;]+), (\d+); ([^;]+)")


def two_series(series: str) -> tuple[tuple[int, int], ...] | None:
    """Name, number and second name in 'Can Yayinlari, 1494; Yasam' (page 3160).

    The bracket names two series there, and a number behind it belongs to the second.
    """
    match = _TWO_SERIES_RE.fullmatch(series)
    return tuple(match.span(n) for n in (1, 2, 3)) if match else None


_MONTHS = (
    "January February March April May June July August September October November "
    "December"
).split()
_NUMBERING_RE = re.compile(
    r"(?P<volume>Vol\.\s*(?:\d+|[IVXLC]+\b))?(?:[\s,:]*(?P<entry>N(?:os?|r)(?:[.,]\s*|\s)"
    # "No. B 16" (page 510), "No. [3]" (page 548), "No. V" (page 6755), "No. 11,6" (page 1967)
    r"(?:\[\d+\]|(?:[A-Z] )?\d[\d.\-/]*(?:,\d)?|[IVXLC]+\b)))?"
)
# A text counted within one issue of a journal has both numbers ("No 531 [May 2013],
# No. 9, pp.", page 2209; "14: 3/4 [1981], No. 17, pp.", page 2208).
_ISSUE_BEFORE_RE = re.compile(
    r"(?P<issue>(?:Vol\. ?\d+[,:]? ?)?No\.? ?\d[\d/\-]*|\d+: ?\d[\d/\-]*) \[[^\[\]\n]*\d{4}\], $"
)
_ENTRY_IN_BOOK_RE = re.compile(
    r" \[[^\[\],\n]+, \d{4}\], (?P<entry>No\. \d+)(?=, (?:pp?|cols?)\.)"
)
_ENTRY_IN_ISSUE_RE = re.compile(r" \[[^\[\]\n]*\d{4}\], (?P<entry>No\. \d+)(?=, pp?\.)")
# The heading of a part may stand between ("2017], VII: Quatro anos depois, No. 4", page 6632),
# and the bracket may be left open ("[Paris, 1927, No. 4", page 722).
_YEAR_BRACKET_RE = re.compile(
    r"[\[{][^\[\]\n]*\d{4}[^\[\]\n]*[\[\]]?,?\s*(?:[IVX]+: [^\[\]\n]{1,80}, )?$"
)
_DATE_BEHIND_RE = re.compile(r"\s*\[[^\[\]\n]*\d{4}\]")
_IMPRINT_YEAR_RE = re.compile(
    r": [^\[\]\n:]{2,90}, \d{4}(?:[-–]\d{4})?(?: \[[^\[\]\n]*\])*,\s*(?:Vol\. \d+, )?$"
)
# The heading of a part ("[Würzburg, 2008], Dämonie der Geschichte, No. 9, pp.", page
# 7048) or the bare title of a volume ("in Brasil, um país do futuro?, No. 6, pp.", page
# 2764) may stand before the number. A periodical has a date there (page 1645).
_CITED_IN_RE = re.compile(r".*(?:[\"”\])] in |\bin: ?|\n)", re.DOTALL)
_PAGES_BEHIND_RE = re.compile(
    r"(?: \[[^\[\]\n\d]*\]|\. [^\W\d_][^\n,.:]{1,60})?[,.]{1,2} (?:pp?|cols?)\."
)
_ISSUE_DATE_RE = re.compile(
    rf"(?<!\d\. )\b(?:{'|'.join(_MONTHS)}|Spring|Summer|Autumn|Fall|Winter)\b"
    r"[^\n]{0,12}\d{4}|\d+:\d+|(?:\]|,|^) ?\[?\d{4}\]?[,:]"
)
_PLACE_AND_YEAR_RE = re.compile(r"\[[^\[\]\n]+, \d{4}\]")
# The volume of a set may carry its own title and year before the number of the text
# ("Vol. 4 [Tiempo y mundo] [1952], No. 61, pp.", page 5614; "Vol. 8: Novele, No. 6", 6128).
_ENTRY_BEHIND_RE = re.compile(
    r"(?:: [^\[\],\n]{1,60})?(?: ?\[[^\[\]\n]*\])*, (?P<entry>No\. \d+(?:\.\d+)*)(?=[,.] (?:pp?|cols?)\.)"
)


def numbering_units(
    text: str, start: int, end: int
) -> list[tuple[str, tuple[int, int]]]:
    """What the numbers between a volume or journal and the pages count.

    After a bracket that closes with the year of a book, 'Vol. 3, No. 11' is the
    eleventh text of the third volume. A journal has its year behind the number
    ('Vol. 9: No. 2477 [9 May 2012]'), which then names one issue.
    """
    found = _NUMBERING_RE.fullmatch(text, start, end)
    after_book = _YEAR_BRACKET_RE.search(text[max(0, start - 200) : start])
    in_book = after_book and not _DATE_BEHIND_RE.match(text, end)
    if not after_book:
        # A volume cited with its imprint ("Berlin: Knaur, 1981, No. 3").
        after_book = _IMPRINT_YEAR_RE.search(text[max(0, start - 200) : start])
        in_book = after_book and not _DATE_BEHIND_RE.match(text, end)
    if found and after_book and found["volume"] and not found["entry"]:
        if behind := _ENTRY_BEHIND_RE.match(text, end):
            return [("volume", found.span("volume")), ("entry", behind.span("entry"))]
    if found and found["volume"] and not found["entry"]:
        # "Vol. 1 [Zürich, 1965], No. 3, cols." (page 1996)
        if behind := _ENTRY_IN_BOOK_RE.match(text, end):
            return [("volume", found.span("volume")), ("entry", behind.span("entry"))]
    if found and found["entry"] and not after_book:
        lead = _CITED_IN_RE.sub("", text[max(0, start - 250) : start])
        dated = _ISSUE_DATE_RE.search(_PLACE_AND_YEAR_RE.sub("", lead))
        in_book = _PAGES_BEHIND_RE.match(text, end) and not dated
    if not found or (found["entry"] and not in_book):
        units = [("issue", (start, end))]
        if behind := _ENTRY_IN_ISSUE_RE.match(text, end):
            units.append(("entry", behind.span("entry")))
        return units
    if found["entry"] and not found["volume"]:
        at = max(0, start - 80)
        if before := _ISSUE_BEFORE_RE.search(text[at:start]):
            span = at + before.start("issue"), at + before.end("issue")
            return [("issue", span), ("entry", found.span("entry"))]
    return [(unit, found.span(unit)) for unit in ("volume", "entry") if found[unit]]


_PAGES_WORD_RE = re.compile(r"\bpp?\.")
# Two places in one bracket ("[Barcelona/Madrid, 2012]", page 5664).
_PLACE_PAIR_RE = re.compile(r"\s*/\s*")


_MONTH_NAME = "|".join(_MONTHS)
_DAY = r"(?:0?[1-9]|[12]\d|3[01])"
_DATE_LEAD_RE = re.compile(
    rf"(?<![\w.:/-])(?:(?P<first>{_DAY})(?P<more>\s*[-–/]\s*{_DAY})?\s+)?"
    rf"(?P<month>{_MONTH_NAME}),?\s+$"
)
# A period over several months or a season has no ISO form of its own.
_PERIOD_LEAD_RE = re.compile(
    rf"(?<![\w.:/-])(?:(?:{_DAY}\s+)?(?:{_MONTH_NAME})\s*[-–/]\s*(?:{_DAY}\s+)?"
    rf"(?:{_MONTH_NAME})|(?:Spring|Summer|Autumn|Fall|Winter)"
    r"(?:\s*[-–/]\s*(?:Spring|Summer|Autumn|Fall|Winter))?),?\s+$"
)


def stated_date(text: str, start: int, end: int) -> tuple[tuple[int, int], str] | None:
    """The day or month the source sets before a year, with its ISO form.

    '31 January 1925' gives 1925-01-31, 'May 1921' and '24-25 May 1921' give
    1921-05, 'June/July 1999' and 'Spring 1967' keep the year. The span covers
    the whole date. None where the year stands alone.
    """
    year = text[start:end]
    if not re.fullmatch(r"\d{4}", year):
        return None
    lead = text[max(0, start - 40) : start]
    # A doubtful span of years ("[Kiïv 1920-1929?]", page 5466).
    if span := re.compile(r"[-–]\d{4}\?").match(text, end):
        return (start, span.end()), year
    if found := _PERIOD_LEAD_RE.search(lead):
        return (start - len(lead) + found.start(), end), year
    if not (found := _DATE_LEAD_RE.search(lead)):
        return None
    iso = f"{year}-{_MONTHS.index(found['month']) + 1:02}"
    if found["first"] and not found["more"]:
        try:
            iso = date(int(year), int(iso[5:]), int(found["first"])).isoformat()
        except ValueError:  # a day the calendar does not have stays in the text
            pass
    return (start - len(lead) + found.start(), end), iso


# '"Augusto Rodin". See: Rodin, Auguste / Spanish' (page 5934), also with the original
# title in a bracket, '"Amok" [Der Amokläufer]. See: ...' (page 7260).
_ONLY_REFERENCE_RE = re.compile(
    r"\s*(?:[\"“][^\n]+?[\"”]|[^\n\"“\[\]]{1,120}(?=[.\s]))?"
    r"\s*(?:\[[^\n\]]*\])?\s*\.?\s*See:[^\n]+\s*"
)


def only_refers(text: str) -> bool:
    """Whether a page only leads to another one and names no printing itself."""
    head = text.split("See:")[0]
    return bool(_ONLY_REFERENCE_RE.fullmatch(text)) and not re.search(r"\d{4}", head)


def _after_pages(text: str, cite: Citation, span: tuple[int, int]) -> bool:
    """Whether a value stands after the page numbers, in a remark (page 7007)."""
    return bool(_PAGES_WORD_RE.search(text, cite.title[1], span[0]))


def cited_year(text: str, cite: Citation | None) -> tuple[int, tuple[int, int]] | None:
    """The year of the volume or issue the first citation of a page names.

    The set runs from 1952 to 1978, its first volume is of 1955 (page 5538).
    """
    if not cite or not cite.year:
        return None
    if _after_pages(text, cite, cite.year):
        return None
    return int(text[slice(*cite.year)]), cite.year


def cited_place(
    text: str, cite: Citation | None, found: str
) -> tuple[str, tuple[int, int]] | None:
    """The place the first citation of a page names, where it says more than the
    place the body patterns found."""
    if not cite or not cite.places or _after_pages(text, cite, cite.places[0]):
        return None
    start, end = cite.places[0]
    for left, right in cite.places[1:]:
        if not _PLACE_PAIR_RE.fullmatch(text, end, left):
            break
        end = right
    place = _flat(text[start:end])
    # "Calcutta (Kolkata)" is the known place with its other name (page 5392),
    # and a province set with a stray slash is cut short (page 988).
    if found and (place.startswith(f"{found} (") or place in found):
        return None
    return place, (start, end)


# A page title that labels the page and is not the title of the text: a person
# in index order ("Tolstoi, Lev Nikolaevich / Spanish", page 5816), or a title
# with an addition that tells pages apart ("Amok / Individual Story", page 7082,
# "La paura (IS)", page 7614).
_LABEL_SUFFIX_RE = re.compile(r"\s+(?:/\s.*|\((?!VIST)[A-Z]{2,4}\))$")
_PRINTED_IN_RE = re.compile(r"\A\s*'''Printed in\b")
_OPENING_QUOTE_RE = re.compile(r"[\s']*\\?\"([^\"\n]+?)\\?(?:\"|'')")


def labelled_title(
    text: str, page_title: str, cite: Citation | None
) -> tuple[str, tuple[int, int] | None] | None:
    """The title the text gives where the page title is a label."""
    label = page_title.replace('\\"', '"')
    base = _LABEL_SUFFIX_RE.sub("", label)
    if base == label and not INVERTED_NAME_RE.match(label):
        return None
    if _PRINTED_IN_RE.match(text):
        # "Verhaeren / Das neue Pathos" lists the printings only (page 2352).
        return (label.split(" / ", 1)[1], None) if " / " in label else None
    span = cite.title if cite else None
    if not span:
        opening = _OPENING_QUOTE_RE.match(text)
        if not opening or _folded(opening[1]) != _folded(base):
            return None
        span = opening.span(1)
    left, right = span
    while tail := _TITLE_TAIL_RE.search(text, left, right):
        right = tail.start()
    if text[left] == "(" and text.find(")", left) == right - 1:
        left, right = left + 1, right - 1
    title = _flat(text[left:right])
    return None if _folded(title) == _folded(label) else (title, (left, right))


# A bracket or a colon at the end of a stated title is not part of it
# ("Sytë e vëllait të përjetshëm. [Prozë]", page 5483).
_TITLE_TAIL_RE = re.compile(r"\s*(?:\[[^\[\]]*\]|:)\s*$")


# An article whose printings follow as a list ('"Das Genie einer Nacht, …" in:',
# page 2478).
_LISTED_ARTICLE_RE = re.compile(r'\s*\\?["“]([^\n]+?)\\?["”]\s+in:?[ \t]*(?:\n|\Z)')


def _folded(title: str) -> str:
    return " ".join(re.findall(r"\w+", title)).casefold()


def stated_title(text: str, page_title: str) -> tuple[str, tuple[int, int]] | None:
    """The title of the first statement where the page title cuts it short.

    The wiki titles a page "Zwischen den Völkern" whose text states "Zwischen
    den Völkern. Aufzeichnungen und Dokumente aus den Jahren 1914-1919" (page
    3299). Only a title that begins with the page title is read.
    """
    statement = first_statement_span(text)
    short = _folded(page_title)
    if statement is None or not short:
        return None
    start = statement[0]
    line = text[start : statement[1]]
    article = article_title(line)
    if article:
        spans = [article[0]]
    elif listed := _LISTED_ARTICLE_RE.match(line):
        spans = [listed.span(1)]
    else:
        spans = [
            match.span(match.lastindex) for match in _TITLE_ITALIC_RE.finditer(line)
        ]
    for left, right in spans:
        while tail := _TITLE_TAIL_RE.search(line, left, right):
            right = tail.start()
        # "(Was Sammler sagen. Ergebnisse einer Rundfrage …)", page 3979.
        if line[left] == "(" and line.find(")", left) == right - 1:
            left, right = left + 1, right - 1
        title = line[left:right]
        # A first inner quote that closes one ends the title before it.
        inner = re.search(r'\\?["”]', title)
        if (
            inner
            and inner[0] != "”"
            and re.search(r"(?:^|[\s(])$", title[: inner.start()])
        ):
            inner = None
        if (
            not inner
            and "\n" not in title
            and len(title) <= 300
            and _folded(title).startswith(short + " ")
        ):
            return _flat(title), (start + left, start + right)
    return None


_SOURCE_CITATION_SPLIT_RE = re.compile(r"(?<=\.)\s+Source:\s+")


def _first_statement(text: str) -> str:
    """The lines of the first statement of a page.

    A line after the statement is not read, because author and list pages set
    one item per line without a blank line between them (page 2542). A trailing
    "Source: ..." citation names the original work rather than this edition
    (page 1660).
    """
    joined = "\n".join(line for _, _, line in _statement_lines(text))
    source_cut = _SOURCE_CITATION_SPLIT_RE.search(joined)
    return joined[: source_cut.start()] if source_cut else joined


# What the first statement says about another publication starts here: a later
# printing (page 908), the book a review discusses (page 3545), a source or a
# cross-reference (pages 1497, 1345).
_OTHER_PUBLICATION_RE = re.compile(
    r"\b(?:Repri?nt(?:ed)?\b|[Rr]eviews? of\b|See\b|Published (?:format|as)\b|"
    r"Source:|Printed simultaneously|plagiari[sz]ed from|Later\b)"
    r"|\b\d+(?:st|nd|rd|th) (?:edition|printing)\b[:,]"
)
# An article stands in a periodical or a set whose bracket names its place and
# goes on with the issue ("in ''Free World'' [New York], 4 December 1942", page
# 7007). An imprint further on belongs to a book the text mentions.
_PERIODICAL_RE = re.compile(
    r"(?:^\s*|\bin\s*:?\s*)(?:''(?:(?!'')[^\n])+''|\[\[[^\]\n]+\]\])"
    r"\s*\[[^\[\]\n]+\]\s*,",
    re.MULTILINE,
)
_INNER_BRACKET_RE = re.compile(r"\[([^\[\]\n]*)\]")
# A date where the publisher would stand ("Premiere: Burgtheater, 6 November
# 1926") is none.
_MONTH_RE = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan(?:uar|vier)|Februar|März|Mai|Juni|Juli|Oktober|Dezember)$"
)
_PLACE_WORD_RE = re.compile(
    r"(?:[^\W\d_a-zà-ÿ][^\s]*|[^\W\d_][’'ʿʾ]\S+|a[mn]|der|de[ils]?|d[oa]s?|in|la|le|les|"
    r"im|ob|on|sur|und|upon|y|e|et|al\.|/)$"
)


def _bracketless(statement: str) -> str:
    """The statement with its brackets blanked in place, except a bracket that
    holds an imprint and nothing else ("[München: Heller Verlag 1936]", page
    4001)."""

    def blank(match: re.Match[str]) -> str:
        imprint = _LOOSE_IMPRINT_RE.match(match.group(0), 1)
        if (
            imprint
            and imprint.end() >= match.end() - match.start() - 2
            and LOCATION_RE.match(imprint.group(1))
        ):
            return match.group(0).replace("[", "\x01").replace("]", "\x02")
        return " " * len(match.group(0))

    previous = None
    while previous != statement:
        previous, statement = statement, _INNER_BRACKET_RE.sub(blank, statement)
    return statement.replace("\x01", "[").replace("\x02", "]")


def own_imprint(text: str) -> dict | None:
    """Publisher and places of the publication a headerless page describes.

    It is the first "Place: Publisher, YEAR" of the first statement that no
    bracket encloses and nothing about another publication precedes. Returned
    are the values and their raw spans in text.
    """
    lines = _statement_lines(text)
    if not lines:
        return None
    start = lines[0][0]
    statement = _bracketless(text[start : lines[-1][1]])
    other = _OTHER_PUBLICATION_RE.search(statement, 1)
    if other:
        statement = statement[: other.start()]
    periodical = _PERIODICAL_RE.search(text[start : lines[-1][1]])
    readings = []
    for match in _BODY_IMPRINT_RE.finditer(statement):
        publisher, places = _imprint_chain(match.group("chain"))
        at = match.start("chain") + match.group("chain").find(": ") + 1
        readings.append(
            (match.start("chain"), publisher, places, (at, match.end("chain")))
        )
    for pattern in (_LOOSE_IMPRINT_RE, _UNDATED_NO_IMPRINT_RE):
        for match in pattern.finditer(statement):
            readings.append(
                (
                    match.start(1),
                    _flat(match[2]).rstrip(" ,("),
                    [_flat(match[1])],
                    match.span(2),
                )
            )
    readings = [
        reading
        for reading in readings
        if reading[1]
        and not (periodical and periodical.start() < reading[0])
        and publisher_shape_ok(reading[1])
        and not _MONTH_RE.search(reading[1])
        and not _EXTENT_RE.search(reading[1])
        and all(_PLACE_WORD_RE.match(w) for p in reading[2] for w in p.split())
    ]
    if not readings:
        return None
    # The widest reading at the first position: "Kultura / Nova Makedonija"
    # before "Kultura" (page 1814).
    at, publisher, places, span = min(readings, key=lambda r: (r[0], -len(r[1])))
    # The period of "St. Gallen" is no sentence end (page 5051).
    saint = re.search(r"\bSt\. $", statement[:at])
    if saint:
        at, places = saint.start(), [f"St. {places[0]}", *places[1:]]
    return {
        "publisher": publisher,
        "places": places,
        "spans": {
            "publisher": (start + span[0], start + span[1]),
            "location": (start + at, start + span[0]),
        },
    }


# Legal forms a body imprint sets after the publisher's name.
_LEGAL_FORMS = CORPORATE_SUFFIXES | {"GmbH", "AG", "KG", "Inc", "Ltd"}
# The label words of the first publisher pattern in lib/patterns.py.
_PUBLISHER_LABEL_WORDS = frozenset(
    "Verlag Publisher Press Publishing Édition Éditions Editore Editorial Editora "
    "Wydawnictwo Издательство".split()
)


def _whole_word(value: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(value)}(?!\w)", text) is not None


# A remark in brackets behind the title is closed before the credit (page 5768).
_REVIEW_OF_RE = re.compile(r"(?<!\[)\bThis is an? review of\b")


def statement_bindings(text: str) -> dict:
    """The places, publishers and translator a rule reads from the first
    statement of a page without a publication header.

    A place is bound where it is the place of a header, of the page's own
    imprint (own_imprint) or of a place bracket, or stands as a word in the
    bracket after a container title; a publisher where it is the publisher of
    a header or the own imprint; a translator where a translation credit of the
    statement names it.
    """
    statement = _first_statement(text)
    places: list[str] = []
    publishers: list[str] = []
    for match in _ANY_HEADER_RE.finditer(statement):
        place = location_from_header(match.group(1))
        if place:
            places.append(place)
        for imprint in split_imprint(match.group(1)):
            if imprint.publisher:
                publishers.append(_flat(imprint.publisher))
            if imprint.place:
                places.append(_flat(imprint.place))
    places += [match.group(1) for match in BRACKET_KNOWN_RE.finditer(statement)]
    places += [
        clean_location(match.group(1)) for match in BRACKET_PLACE_RE.finditer(statement)
    ]
    own = own_imprint(text)
    if own:
        places += own["places"]
        publishers.append(own["publisher"])
    return {
        "statement": statement,
        "places": _unique(places),
        "containerBrackets": [
            match.group(1) for match in _CONTAINER_BRACKET_RE.finditer(statement)
        ],
        "publishers": _unique(publishers),
        # The translator of the book under review is not the reviewer's (page 6732).
        "translator": extract_translator(_REVIEW_OF_RE.split(statement)[0]),
    }


def unbound_flat_fields(text: str, values: dict[str, str]) -> list[str]:
    """The flat fields of a headerless page whose value no rule binds.

    A value the body patterns chose from anywhere in the text describes the
    page's publication only where its first statement carries it in one of
    the positions statement_bindings reads; elsewhere it can be a reprint, a
    translation, a lecturer's town or a person's name, and the field is a gap
    (knowledge/governance.md, a gap before a wrong value).

    Both sides are compared as values leave the dump (encoding.source_value),
    so a whitespace run or quote escape of the dump decides nothing.
    """
    raw = statement_bindings(text)
    bindings = {
        "places": {source_value(place) for place in raw["places"]},
        "containerBrackets": [source_value(b) for b in raw["containerBrackets"]],
        "publishers": [source_value(bound) for bound in raw["publishers"]],
        "translator": source_value(raw["translator"] or ""),
    }
    values = {
        field: source_value(value) if isinstance(value, str) else value
        for field, value in values.items()
    }
    checks = {
        "location": lambda value: (
            value in bindings["places"]
            or any(
                _whole_word(value, bracket) for bracket in bindings["containerBrackets"]
            )
        ),
        # A legal form the source sets after a comma stays with the bound
        # publisher ("München: GRIN Verlag, GmbH, 2004", page 2511).
        # The label pattern leaves the label word out ("Hervas" of "Paris:
        # Éditions Hervas, 1997", page 3439); the value still names the
        # publisher the imprint binds.
        "publisher": lambda value: any(
            bound == value
            or (
                bound.startswith(value + ", ")
                and bound[len(value) + 2 :] in _LEGAL_FORMS
            )
            or (
                bound.endswith(" " + value)
                and bound[: -len(value) - 1] in _PUBLISHER_LABEL_WORDS
            )
            for bound in bindings["publishers"]
        ),
        # Stage 03c drops a closing initial's period ("J. L." -> "J. L").
        "translator": lambda value: (
            bool(bindings["translator"])
            and value.rstrip(".") == bindings["translator"].rstrip(".")
        ),
    }
    return [
        field
        for field, bound in checks.items()
        if values.get(field) and not bound(values[field])
    ]


# An author's page can open with a self-contained dissertation citation
# instead of an edition header. The institution in that form is not an imprint.
_THESIS_CITATION_RE = re.compile(
    r"^\s*(?P<citation>''(?P<title>[^\n]+?)''\.\s+"
    r"(?P<note>[^.!?;\n]+ University\.\s+PhD thesis,\s+(?P<year>\d{4})\.)\s+"
    r"(?P<extent>(?P<pages>[1-9]\d*)\s*p\.)[^\n]*)"
)
_THESIS_ONLINE_RE = re.compile(
    r"(?:\n[ \t]*)+Published online:[ \t]*(?:\n[ \t]*)+https?://[^\s<>\]]+"
)


def _thesis_citation(
    page_id: int, text: str, display, language: str | None, language_region
) -> tuple[int, int, dict] | None:
    match = _THESIS_CITATION_RE.match(text)
    if not match:
        return None
    start, end = match.span("citation")
    year = match["year"]
    publication = {
        "id": f"klawiter:publication/{page_id}-{year}-a",
        "title": _flat(match["title"]),
        "year": int(year),
        "yearRaw": year,
        "note": _flat(match["note"]),
        "extent": _extent(match["extent"], int(match["pages"])),
        "_flags": [
            {
                "code": "missing-location",
                "detail": "The dissertation citation names no place of publication.",
            }
        ],
    }
    regions = {(key,): match.span(key) for key in ("title", "year", "note", "extent")}
    regions[("yearRaw",)] = regions[("year",)]
    if language:
        publication["language"] = language
        _put(publication, "languageCode", language_to_iso(language))
        regions[("language",)] = regions[("languageCode",)] = language_region
    if online_block := _THESIS_ONLINE_RE.match(text, end):
        online = _online(online_block[0])
        if online:
            end = online_block.end()
            publication["online"], online_regions = online
            for part, offsets in online_regions.items():
                regions[("online", part)] = tuple(
                    online_block.start() + offset for offset in offsets
                )
    publication["sourceSlice"] = _source_slice(text[start:end], start, end, display)
    publication["_regions"] = regions
    return start, end, publication


_HOUSE_RE = re.compile(r" & |[Vv]erein\b")


def _cited_publication(
    page_id: int,
    text: str,
    cite: Citation,
    occurrence: int,
    language: str | None,
    language_region,
    display,
    attested: set[str],
) -> tuple[int, int, dict]:
    """One publication an author page cites without a header.

    The statement ends with the citation, so a review's subject or a reprint
    below it gives no value. A year the source does not state stays a gap, and
    the identifier then counts the undated citations of the page.
    """

    def read(span: tuple[int, int]) -> str:
        return _flat(text[span[0] : span[1]].replace("''", ""))

    year = read(cite.year) if cite.year else None
    publication: dict = {
        "id": f"klawiter:publication/{page_id}-{year or 'undated'}-"
        f"{letter_suffix(occurrence)}"
    }
    regions: dict = {("title",): cite.title}
    _put(publication, "year", year, int)
    _put(publication, "yearRaw", year)
    _put(publication, "title", read(cite.title))
    if cite.year:
        regions[("year",)] = regions[("yearRaw",)] = cite.year
    houses = [span for span in (cite.publisher, cite.publisher2) if span]
    # A house in the place position ("Paris: A. Durand & Fils", page 3278).
    places_at = [span for span in cite.places if not _HOUSE_RE.search(read(span))]
    if houses:
        _put(publication, "publisher", " / ".join(map(read, houses)))
        regions[("publisher",)] = (houses[0][0], houses[-1][1])
    places: list[str] = []
    for span in places_at:
        if (place := read(span)) not in places:
            regions[("places", len(places))] = span
            places.append(place)
    if (
        cite.host
        and not places
        and (town := _town_behind(display, cite.host, attested))
    ):
        places.append(town[0])
        regions[("places", 0)] = town[1]
    _put(publication, "places", places)
    if language:
        _put(publication, "language", language)
        _put(publication, "languageCode", language_to_iso(language))
        regions[("language",)] = regions[("languageCode",)] = language_region

    # What stands after the title describes the text or the volume it is in.
    rest = _mask(text[cite.title[1] : cite.end])
    base = cite.title[1]
    if not cite.host and (statement := _edition_statement(rest, year)):
        _put(publication, "editionStatement", statement[0])
        regions[("editionStatement",)] = tuple(base + at for at in statement[1])
    numbered, _, raw, _ = page_count(rest)
    if raw and (span := _extent_region(rest)):
        _put(publication, "extent", _extent(raw, numbered))
        regions[("extent",)] = (base + span[0], base + span[1])
    readings = _credit_readings(rest)
    _put(publication, "credits", [credit for credit, _ in readings])
    for index, (_, spans) in enumerate(readings):
        for key, span in spans.items():
            regions[("credits", index, key)] = (base + span[0], base + span[1])
    if cite.host:
        container = {"title": read(cite.host)}
        regions[("container", "title")] = cite.host
        for key in ("issue", "pages"):
            if span := getattr(cite, key):
                container[key] = read(span)
                regions[("container", key)] = span
        publication["container"] = container
    elif volume := _volume_of_text(
        display,
        cite.title,
        cite.title[1] + _first_line_end(text[cite.title[1] :]),
        year,
    ):
        publication["container"] = volume[0]
        regions |= {("container", part): span for part, span in volume[1].items()}
    if cite.online:
        publication["online"] = {"url": read(cite.online).rstrip(".,;")}
        regions[("online", "url")] = cite.online
    publication["_flags"] = (
        []
        if places
        else [
            {
                "code": "missing-location",
                "detail": "The citation names no place of publication.",
            }
        ]
    )
    publication["sourceSlice"] = _source_slice(
        text[cite.start : cite.end], cite.start, cite.end, display
    )
    publication["_regions"] = regions
    return cite.start, cite.end, publication


def build_page_publications(
    page_id: int,
    text: str,
    page_title: str,
    categories: list[str],
    attested_places: set[str],
    delivered_text: str = "",
    regions_out: list | None = None,
) -> dict:
    """Structure one source page by publication and contribution.

    Reads publication headers and, on author pages without them, doctorate
    citations and plain citations (lib/citations.py). An unscoped source returns an empty dict. Every
    publication carries the displayed position of each of its values
    (valueSpans, lib/value_spans.py); ``delivered_text``, where given, must be
    the displayed text those positions address. ``regions_out`` receives the
    raw region of every value per publication, for stage 03.
    """
    if not text:
        return {}
    display = display_form(text)
    if delivered_text and delivered_text != display.text:
        raise ValueError(
            f"page {page_id}: the delivered text is not the displayed form"
        )
    segmented = segment_page(page_id, text, page_title)
    selectors = {
        annotation["oa:hasBody"]["@id"]: annotation["oa:hasTarget"]["oa:hasSelector"]
        for annotation in segmented["annotations"]
    }
    scopes = _language_scopes(text)
    category_languages = _category_languages(categories)
    links = category_links(text)
    category_language = category_languages[0] if len(category_languages) == 1 else None
    title_language = extract_language_from_title(page_title)
    category_region = [
        (link_start, link_end)
        for name, link_start, link_end in links
        if (found := CATEGORY_LANGUAGE_RE.search(name))
        and found.group(1) == category_language
    ]

    built: list[tuple[int, int, dict]] = []
    parts_seen: dict[int, int] = {}
    for edition in segmented["editions"]:
        selector = selectors[edition["@id"]]
        start, end = selector["oa:start"], selector["oa:end"]
        # A compound header yields one edition per part, in header order.
        part = parts_seen.get(start, 0)
        parts_seen[start] = part + 1
        header_line = edition["klawiter:headerLine"]
        fields = parse_header_line(header_line)[part]
        language, language_region = _language_at(scopes, start)
        if language is None and category_language is not None:
            # The language stands only in the category links that name it.
            language, language_region = category_language, category_region
        if language is None and any(
            category.startswith(("Films /", "Dramatic Readings /"))
            or category in ("Films", "Dramatic Readings")
            for category in categories
        ):
            explicit = find_explicit_language(text[start:end])
            if explicit:
                language, span = explicit
                language_region = (start + span[0], start + span[1])
        if language is None and title_language is not None:
            language, language_region = title_language, "page-title"
        built.append(
            (
                start,
                end,
                _build_publication(
                    edition,
                    fields,
                    text[start:end],
                    start,
                    end,
                    language,
                    language_region,
                    attested_places,
                    display,
                    part,
                    page_title,
                ),
            )
        )
    cited = not built and _page_kind(categories, 1) == "author-page"
    first_only = False
    if not built and not cited:
        kind = classify_wiki_page(page_title, text, categories)
        # Under the name of an author Zweig translated stand publications of
        # their own (page 794). A hub or a page no rule files names its work
        # first and then further printings of it (page 93).
        cited = kind["wikiPageKindRule"] == "translated-author"
        first_only = kind["wikiPageKind"] in ("work-hub", "undetermined")
    if first_only and (cite := page_citation(text, attested_places)):
        language, language_region = _language_at(scopes, cite.start)
        if language is None and category_language is not None:
            language, language_region = category_language, category_region
        built.append(
            _cited_publication(
                page_id,
                text,
                cite,
                1,
                language,
                language_region,
                display,
                attested_places,
            )
        )
        cited = True
    elif cited:
        thesis = _thesis_citation(
            page_id, text, display, category_language, category_region
        )
        if thesis:
            built.append(thesis)
        else:
            counts: dict[str | None, int] = {}
            for cite in read_citations(text, page_title, attested_places):
                year = text[slice(*cite.year)] if cite.year else None
                counts[year] = counts.get(year, 0) + 1
                language, language_region = _language_at(scopes, cite.start)
                if language is None and category_language is not None:
                    language, language_region = category_language, category_region
                built.append(
                    _cited_publication(
                        page_id,
                        text,
                        cite,
                        counts[year],
                        language,
                        language_region,
                        display,
                        attested_places,
                    )
                )
    if not built:
        return {}
    person = page_title if is_author_page(categories) else None
    for _, _, publication in built:
        _complete_volume(publication, display, person)

    _attach_contributions(built, segmented["unsegmentedSections"], text, cited=cited)

    publications = []
    for _, _, publication in built:
        regions = publication.pop("_regions")
        if regions_out is not None:
            regions_out.append(regions)
        _put(publication, "reviewFlags", publication.pop("_flags"))
        publication["provenance"] = {
            key: "regex" for key in publication if key not in _PROVENANCE_EXCLUDED
        }
        publication = _unescaped(publication)
        publication["valueSpans"] = _value_spans(publication, regions, display)
        publications.append(publication)

    return {
        "pageKind": _page_kind(categories, len(publications)),
        "publicationCount": len(publications),
        "publications": publications,
        "publicationYears": _unique([p["year"] for p in publications if "year" in p]),
        "publicationPlaces": _unique(
            [place for p in publications for place in _places_of(p)]
        ),
        "publicationLanguages": _unique(
            [p["language"] for p in publications if "language" in p]
        ),
        "nameVariants": _unescaped(_name_variants(text, _credited_names(publications))),
    }


def attach_edition_state(layer: dict, edition_states: dict[str, dict]) -> None:
    """Name the Gate-1 edition node and its review status per publication.

    A publication whose page lies outside the Gate-1 corpus has no edition
    node; it is rule-extracted and unreviewed, so it reports "proposed". An
    edition the agentic sample reviewed also names that review's disposition
    and its producer class, so the state never reads as a person's check.
    """
    for publication in layer.get("publications", []):
        edition_id = publication["id"].replace(
            "klawiter:publication/", "klawiter:edition/", 1
        )
        state = edition_states.get(edition_id)
        if state is not None:
            publication["editionId"] = edition_id
            if state.get("decision"):
                publication["reviewDecision"] = state["decision"]
                publication["reviewProducer"] = state["producer"]
        publication["reviewStatus"] = state["status"] if state else "proposed"


def review_flag_codes(layer: dict) -> list[str]:
    """The distinct review flag codes of a page's publications, sorted."""
    return sorted(
        {
            flag["code"]
            for publication in layer.get("publications", [])
            for flag in publication.get("reviewFlags", [])
        }
    )
