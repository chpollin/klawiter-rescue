"""
Regex patterns for extracting bibliographic metadata from Klawiter entries.
"""

import re

from lib.config import MAX_VALID_YEAR, MIN_VALID_YEAR
from lib.vocabulary import LANGUAGE_MAP, LANGUAGES_WITHOUT_CODE

# Year patterns (also recover month-glued typos like "[25 August1980]", page 1151)
_MONTH_NAMES = (
    "January|February|March|April|May|June|July|August|"
    "September|October|November|December"
)
YEAR_RE = re.compile(rf"(?:\b|(?:{_MONTH_NAMES}))(1[789]\d{{2}}|20[0-3]\d)\b")

# re has no \p{Lu}; Latin Extended capitals such as Ž, Ł, Ő must open a name.
_UPPER_LETTER = "[" + "".join(c for c in map(chr, range(0x3000)) if c.isupper()) + "]"

# A capitalized word of a publisher name ("Insel-", "S.", "Reclam's").
_PUBLISHER_WORD = rf"{_UPPER_LETTER}(?:[\w&’-]|'(?!')|(?<=\b[A-Z])\.)*"
# Lowercase particles inside a name ("Verlag Mensch und Arbeit", "Éditions de
# l'Aube"); a preposition such as "im" is none ("Auswahl von Goethes Gedichten
# im Verlag", page 119).
_NAME_PARTICLE = (
    r"(?:&|and|of|the|de|der|des|du|di|da|do|dos|la|le|les|et|y|e|und|van|von)"
)
# A publisher name after a label: capitalized words with particles between
# them, ending in a word. Prose after the name ("Éditions Stock is responsible
# for the French translation", page 2083; "published by Pushkin Press in 2000",
# page 486), a quote and wiki italics ("Verlag Wremja” in ''Neue Deutsche
# Literatur''", page 2060) end it.
_PUBLISHER_NAME = rf"{_PUBLISHER_WORD}(?:[ ](?:{_NAME_PARTICLE}[ ])*{_PUBLISHER_WORD})*"

# Publisher patterns (expanded beyond the original 3)
PUBLISHER_PATTERNS = [
    # Explicit labels; case-sensitive, since lowercase prose ("publishing
    # venture", "editorial staff") is no label.
    re.compile(
        r"\b(?:Verlag|Publisher|Press|Publishing|Éditions?|Editore|Editorial|Editora|Wydawnictwo|Издательство)[ \t:]+"
        rf"({_PUBLISHER_NAME})"
    ),
    # "published by" variants. "herausgegeben von" and "édité par" are left
    # out: they credit an editor ("Herausgegeben von Eva von Seckendorff und
    # Angelika Mundorff", page 166; "Bulletin … édité par Martin Bircher",
    # page 2094), never a publishing house.
    re.compile(
        rf"(?i:published by|verlegt bei|publicado por)[ \t]+({_PUBLISHER_NAME})"
    ),
    # A name ending in Verlag, Press, etc., made of capitalized words and the
    # particles names use. Case-sensitive and on one line, so prose ending in
    # "books" or "house" (page 4512 "community contribute short reviews and
    # critiques of the books") or running into the name ("Memoiren repeatedly
    # published by the Brockhaus Verlag", page 3981) is no name; a period
    # stands only after an initial ("S. Fischer Verlag"), and wiki italics end
    # a word, so a match crosses neither a sentence break nor markup.
    re.compile(
        rf"\b({_PUBLISHER_WORD}(?:[ ](?:{_PUBLISHER_WORD}|{_NAME_PARTICLE})){{0,7}}"
        r"[ -]?(?:Verlag|Press|Publishers?|Books|Edition|Éditions?|Editore|House))\b"
    ),
]

# Location patterns — cities commonly found in the bibliography
KNOWN_LOCATIONS = [
    "Wien",
    "Vienna",
    "Berlin",
    "Frankfurt",
    "Frankfurt am Main",
    "Leipzig",
    "London",
    "New York",
    "Paris",
    "Zurich",
    "Zürich",
    "Hamburg",
    "Munich",
    "München",
    "Salzburg",
    "Stockholm",
    "Amsterdam",
    "Bern",
    "Basel",
    "Prague",
    "Prag",
    "Praha",
    "Budapest",
    "Warsaw",
    "Warszawa",
    "Moscow",
    "Moskau",
    "Москва",
    "St. Petersburg",
    "Rome",
    "Roma",
    "Milan",
    "Milano",
    "Madrid",
    "Barcelona",
    "Lisbon",
    "Lisboa",
    "Buenos Aires",
    "Rio de Janeiro",
    "São Paulo",
    "Tokyo",
    "Tōkyō",
    "Beijing",
    "Shanghai",
    "Taipei",
    "Delhi",
    "New Delhi",
    "Mumbai",
    "Bombay",
    "Calcutta",
    "Kolkata",
    "Cairo",
    "Beirut",
    "Istanbul",
    "Tel Aviv",
    "Jerusalem",
    "Bucharest",
    "București",
    "Sofia",
    "Belgrade",
    "Beograd",
    "Zagreb",
    "Ljubljana",
    "Bratislava",
    "Vilnius",
    "Riga",
    "Tallinn",
    "Helsinki",
    "Oslo",
    "Copenhagen",
    "København",
    "Mexico City",
    "México",
    "Bogotá",
    "Santiago",
    "Lima",
    "Havana",
    "Sydney",
    "Melbourne",
    "Toronto",
    "Montreal",
    "Montréal",
    "Krems",
    "Krems an der Donau",
    "Graz",
    "Innsbruck",
    "Linz",
    "Wiesbaden",
    "Stuttgart",
    "Köln",
    "Cologne",
    "Düsseldorf",
    "Dresden",
    "Weimar",
    "Jena",
    "Göttingen",
    "Heidelberg",
    "Tübingen",
    "Chalfont St Giles",
    "Freiburg im Breisgau",
    "Freiburg",
    "Darmstadt",
    "Bonn",
    "Marburg",
    "Mainz",
    "Braunschweig",
]

# Build a regex for location detection (sorted by length descending to match longer names first)
_loc_sorted = sorted(KNOWN_LOCATIONS, key=len, reverse=True)
_loc_pattern = "|".join(re.escape(loc) for loc in _loc_sorted)
# A city joined by a hyphen to a word is an affiliation, not a place of
# publication ("a Delhi-based writer", page 6819).
LOCATION_RE = re.compile(rf"\[?\b({_loc_pattern})\b(?!-\w)\]?")

# Edition-header year grammar, the single origin shared with lib/editions.py:
# a header year is '1943' or 'ca. 1943' (any case). Both layers build their
# header regexes from this fragment so '[ca. YEAR]' parses identically in the
# flat extraction and in the edition segmentation.
EDITION_YEAR_PREFIX = r"(?:ca\.\s*)?\d{4}"
# Bold year headers the wiki writes beyond '[YEAR]' and '[ca. YEAR]'
# (operator decision 2026-11-29): ranges '[1965-1966]', lists
# '[1920/1925/1928]', '[1948/49]', '[1965 and 1974]', '[1923, 1926 and 1928]',
# '[1913 & 1923]', uncertain '[1927?]' or '[2000-2001?]', '[c. YEAR]',
# reprints '[2000. Reprinted 2009]', copyright years '[1944, c. 1943]',
# '[2004 edition]', full dates '[28 November 1931]' or '[2015, 21 October]',
# decades '[1900s]', bounds '[pre1969]', '[post 2000]',
# '[No date indicated. After 1960]', and the closing-brace typo '[1982}'.
HEADER_YEAR = (
    r"\s*(?:"
    r"(?:pre|post)\s*\d{4}"
    r"|No date indicated\.\s*After\s+\d{4}"
    r"|\d{4}s"
    r"|(?:(?:ca?\.)\s*|\d{1,2}\s+[A-Za-z]+\s+)?\d{4}\??"
    r"(?:(?:\s*[-–/&]\s*|\s*,\s*(?:and\s+)?|\s+and\s+)\d{1,4}\??)*"
    r"(?:\.\s*Reprinted\s+\d{4}|,\s*c\.?\s*\d{4}|,\s*\d{1,2}\s+[A-Za-z]+)?"
    r"(?:\s+edition)?"
    r")\s*"
)

# Publication line: the bold citation that opens an edition block,
# '''[YEAR]: Publisher, Location'''. The separator after the year bracket is a
# colon in most entries but a period in some ('''[1983]. Verlag, Stadt'''), so
# both are accepted; this is a superset of the colon-only form and cannot change
# the colon entries. Constraining location extraction to this header keeps a city
# inside a chapter title (e.g. "Karlsbad und Weimar") from being taken as the
# place of publication. IGNORECASE only affects the 'ca.' literal.
PUBLICATION_LINE_RE = re.compile(
    rf"'''\s*\[(?:{EDITION_YEAR_PREFIX}[^\]]*\]|{HEADER_YEAR}[\]}}])\s*[:.]\s*(.+?)'''",
    re.IGNORECASE,
)
# Headerless excerpt/review entries carry the place in a [City, year] reference.
# The bracket closes after the year (or a run of years), so a gloss that merely
# opens with a name and a year ("[Stefan Zweig, 1881, died 1942, Austria]",
# page 4512) is no place reference.
# A place name holds no digit ("[Reprinted 1938, 1941, 1943, 1948]", page 6346).
BRACKET_PLACE_RE = re.compile(
    r"\[([A-ZÀ-Ý][^\[\];\d]{1,38}?),\s*\d{4}(?:\s*[-–/]\s*\d{2,4})*\]"
)
# A known city standing alone at the start of a bracket, e.g. "[London]",
# "[Wien],", "[Berlin/Leipzig, 1982]", "[London: Pushkin Press, 2004]"; a
# bracket that continues in prose describes something ("[Moscow during the
# 1928 centennial …", page 103).
BRACKET_KNOWN_RE = re.compile(rf"\[({_loc_pattern})(?=\s*[\],/;:(])")
# Two-letter uppercase token, e.g. a US state code trailing "City, ST".
_US_STATE_RE = re.compile(r"^[A-Z]{2}$")

# Imprint place qualifiers. A header such as "Inko, Tyresö, Sweden" or "Ariadne
# Press, Riverside, CA" ends in a segment that qualifies the place before it;
# lib/editions.split_imprint reads such a trailing segment as part of the place,
# never as the place itself. Only the fixed lists below qualify, so an unknown
# trailing segment keeps its old reading and its review flag.
#
# United States Postal Service, Publication 28, Appendix B: the two-letter state,
# district and territory abbreviations, and the state names. "New York" and
# "Washington" are left out of the names because the corpus uses both as the
# city of publication ("Longmans, Green & Company, New York").
US_POSTAL_CODES = frozenset(
    """AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN
    MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI
    WY AS GU MP PR VI""".split()
)
US_STATE_NAMES = frozenset(
    {
        "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado",
        "Connecticut", "Delaware", "Florida", "Georgia", "Hawaii", "Idaho",
        "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine",
        "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi",
        "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey",
        "New Mexico", "North Carolina", "North Dakota", "Ohio", "Oklahoma",
        "Oregon", "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
        "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "West Virginia",
        "Wisconsin", "Wyoming",
    }
)  # fmt: skip
# Canada Post: the two-letter province and territory symbols.
CA_POSTAL_CODES = frozenset("AB BC MB NB NL NS NT NU ON PE QC SK YT".split())
# ISO 3166-2:BR: the two-letter codes of the Brazilian federative units
# ("L&PM, Porto Alegre, RS" on page 3556).
BR_STATE_CODES = frozenset(
    """AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC
    SP SE TO""".split()
)
# Country names of the Natural Earth 1:110m country layer, exactly as vendored in
# docs/vendor/countries-110m.json (world-atlas 2); tests/test_publications.py
# asserts this list equals the names in that file.
NATURAL_EARTH_COUNTRY_NAMES = frozenset(
    {
        'Afghanistan', 'Albania', 'Algeria', 'Angola', 'Antarctica', 'Argentina',
        'Armenia', 'Australia', 'Austria', 'Azerbaijan', 'Bahamas', 'Bangladesh',
        'Belarus', 'Belgium', 'Belize', 'Benin', 'Bhutan', 'Bolivia',
        'Bosnia and Herz.', 'Botswana', 'Brazil', 'Brunei', 'Bulgaria',
        'Burkina Faso', 'Burundi', 'Cambodia', 'Cameroon', 'Canada',
        'Central African Rep.', 'Chad', 'Chile', 'China', 'Colombia', 'Congo',
        'Costa Rica', 'Croatia', 'Cuba', 'Cyprus', 'Czechia', "Côte d'Ivoire",
        'Dem. Rep. Congo', 'Denmark', 'Djibouti', 'Dominican Rep.', 'Ecuador',
        'Egypt', 'El Salvador', 'Eq. Guinea', 'Eritrea', 'Estonia', 'Ethiopia',
        'Falkland Is.', 'Fiji', 'Finland', 'Fr. S. Antarctic Lands', 'France',
        'Gabon', 'Gambia', 'Georgia', 'Germany', 'Ghana', 'Greece', 'Greenland',
        'Guatemala', 'Guinea', 'Guinea-Bissau', 'Guyana', 'Haiti', 'Honduras',
        'Hungary', 'Iceland', 'India', 'Indonesia', 'Iran', 'Iraq', 'Ireland',
        'Israel', 'Italy', 'Jamaica', 'Japan', 'Jordan', 'Kazakhstan', 'Kenya',
        'Kosovo', 'Kuwait', 'Kyrgyzstan', 'Laos', 'Latvia', 'Lebanon', 'Lesotho',
        'Liberia', 'Libya', 'Lithuania', 'Luxembourg', 'Macedonia', 'Madagascar',
        'Malawi', 'Malaysia', 'Mali', 'Mauritania', 'Mexico', 'Moldova',
        'Mongolia', 'Montenegro', 'Morocco', 'Mozambique', 'Myanmar', 'N. Cyprus',
        'Namibia', 'Nepal', 'Netherlands', 'New Caledonia', 'New Zealand',
        'Nicaragua', 'Niger', 'Nigeria', 'North Korea', 'Norway', 'Oman',
        'Pakistan', 'Palestine', 'Panama', 'Papua New Guinea', 'Paraguay', 'Peru',
        'Philippines', 'Poland', 'Portugal', 'Puerto Rico', 'Qatar', 'Romania',
        'Russia', 'Rwanda', 'S. Sudan', 'Saudi Arabia', 'Senegal', 'Serbia',
        'Sierra Leone', 'Slovakia', 'Slovenia', 'Solomon Is.', 'Somalia',
        'Somaliland', 'South Africa', 'South Korea', 'Spain', 'Sri Lanka', 'Sudan',
        'Suriname', 'Sweden', 'Switzerland', 'Syria', 'Taiwan', 'Tajikistan',
        'Tanzania', 'Thailand', 'Timor-Leste', 'Togo', 'Trinidad and Tobago',
        'Tunisia', 'Turkey', 'Turkmenistan', 'Uganda', 'Ukraine',
        'United Arab Emirates', 'United Kingdom', 'United States of America',
        'Uruguay', 'Uzbekistan', 'Vanuatu', 'Venezuela', 'Vietnam', 'W. Sahara',
        'Yemen', 'Zambia', 'Zimbabwe', 'eSwatini',
    }
)  # fmt: skip
# State and region names the source headers use as a trailing qualifier that the
# lists above lack, each with the page whose header attests it.
SOURCE_REGION_NAMES = {
    "Bayern": 34,
    "Bosnia": 1855,
    "Brasil": 4429,
    "Czech Republic": 34,
    "Czechoslovakia": 4477,
    "England": 886,
    "Faeroe Islands": 374,
    "Kerala": 5829,
    "New South Wales": 4689,
    "República Argentina": 2087,
    "USA": 2294,
}
# "D.F." is the Mexican Distrito Federal ("Editorial Diana, México, D.F.", page
# 2524); the source writes it with and without the inner space.
_FEDERAL_DISTRICT = frozenset({"D.F.", "D. F."})
PLACE_QUALIFIERS = (
    US_POSTAL_CODES
    | US_STATE_NAMES
    | CA_POSTAL_CODES
    | BR_STATE_CODES
    | NATURAL_EARTH_COUNTRY_NAMES
    | frozenset(SOURCE_REGION_NAMES)
    | _FEDERAL_DISTRICT
)
# Country and region names can stand alone as a film's country of production
# ("'''[1991]: Germany'''", page 4630); postal codes never do.
PLACE_NAMES_STANDING_ALONE = NATURAL_EARTH_COUNTRY_NAMES | frozenset(
    SOURCE_REGION_NAMES
)
# Legal-form and designation segments that belong to the publisher name before
# them ("Pocket Books, Inc., New York", page 890), each attested in a header.
CORPORATE_SUFFIXES = frozenset(
    {
        "Inc.",  # 890
        "Ltd.",  # 502
        "Ltda.",  # 3058
        "S. A.",  # 217
        "S. A. U.",  # 2873
        "S. L.",  # 3668
        "s.l.u.",  # 2893
        "S. R. L.",  # 5008
        "S. r. o.",  # 3612
        "SIA",  # 854
        "Éditeurs",  # 672
        "Editeur",  # 6667
    }
)
# Sine loco / sine nomine and unknown-value placeholders: cataloguing marks
# for a place or publisher the item does not state ("[s.n.], [s.l.]", page
# 4269; "??", page 4871). They record an absence.
ABSENCE_MARKS = frozenset({"[s.l.]", "s.l.", "[s.n.]", "s.n.", "??", "[??]"})

# Undated bold publication headers not covered by HEADER_YEAR ("[195-]:",
# "[196-?]:", "[No date]:", "[No date indicated]:", "[s.a.]:", "[s.d.]:").
# Flat extraction reads their imprint without changing Gate-1 edition IDs.
_UNDATED_HEADER_RE = re.compile(
    r"'''\s*\[(?:(?:1[789]|20)\d-\??|No date(?: indicated)?|s\.[ad]\.)\]\s*[:.]\s*(.+?)'''",
    re.IGNORECASE,
)
# Undated "Place: Publisher, No. N" imprint (page 2444).
_UNDATED_NO_IMPRINT_PUB_RE = re.compile(
    rf"(?:^|(?<=[.;\]]\s))({_UPPER_LETTER}[^:;.\n\[\]()\d]{{1,30}}):\s+"
    rf"(?P<name>{_UPPER_LETTER}[^:\n\[\],]{{2,80}}?),\s+No\.\s*\d+\b",
    re.MULTILINE,
)
# Multi-section Arabic pagination ("8/343/9p.", "(1)/627/37/(1)p.", page 2525).
_SLASH_PAGE_COUNT_RE = re.compile(
    r"(?<!\()\b(\d+(?:/\d+)+)(?:/\(\d+\))*p(?:\.|(?=[,;/\s]|$))"
)

# Page count patterns: numbered extents only ("500p.", "253/(2)p.", "38p").
# Citation locators ("p. N", "pp. N", "pp. N-M") are deliberately excluded,
# because they name a page position in a container rather than an extent
# (2026-11-29 data review, wiki.md Finding 1).
PAGE_COUNT_PATTERNS = [
    re.compile(
        r"(?<!\()\b(\d{1,5})\s*(?:pp?\.|pages?|Seiten|S\.)", re.IGNORECASE
    ),  # 500p. (standard)
    re.compile(
        r"(?<!\()\b(\d{1,5})(?:/\(\d+\))+\s*p(?:\.|(?=[,;/\s]|$))", re.IGNORECASE
    ),  # 253/(2)p.
    re.compile(r"(?<!\()\b(\d{1,5})\s*p\b"),  # 38p
    re.compile(r"\b(\d{1,5})/\d+\)p\."),  # 531/2)p., page 811
    re.compile(r"(?<![\w/(.-])(\d{2,4})/\(\d+\)\.(?!\S)"),  # 192/(3)., page 924
]

# Translator patterns — only match explicit "Translated by Name" patterns.
# Unicode letters preserve names; initials and abbreviated name parts keep periods.
_NAME_LETTER = r"[^\W\d_]"
_NAME_WORD_BASE = rf"[’‘']?{_NAME_LETTER}(?:{_NAME_LETTER}|[\u0300-\u036f’-]|'(?!'))*"
# Mid-word bracketed expansions ("Reinier P[ieter] Sterkenburg", page 5054;
# "Halbo C[hristiaan] Kool", page 5073) stay part of the name token.
_NAME_WORD = (
    rf"{_NAME_WORD_BASE}(?:(?:\[{_NAME_LETTER}+\]|\({_NAME_LETTER}+\)){_NAME_LETTER}*)?"
)
_NAME_INITIALS = (
    rf"(?:(?:{_NAME_LETTER}[’']?\.)+|"
    rf"(?:St|Ep|An|Ch|Th|Ce)\.(?=[ \t]+{_NAME_LETTER}))"
)
_NAME_TOKEN = rf"(?:{_NAME_INITIALS}|{_NAME_WORD})"
# Inline bracketed expansions between name tokens ("Ton [Antonius Bernardus
# Maria] Naaijkens", page 5032; "Friedrike [sic] Marie [sic] Winternitz-Zweig",
# page 3268), requiring a capitalized name token after the bracket so
# bibliographic brackets like "[1980]" or "[Wien] in ..." still end the name.
_NAME_BRACKET_EXPANSION = (
    rf"(?:\[sic\]|\[{_UPPER_LETTER}{_NAME_LETTER}*"
    rf"(?:[ \t]+{_UPPER_LETTER}{_NAME_LETTER}*)*\]"
    # A short form inside the name ("Vladislav (Vlatko) Šarić", page 1815).
    rf"|\({_UPPER_LETTER}{_NAME_LETTER}+\))"
)
_TRANSLATOR_NAME = (
    rf"({_NAME_TOKEN}(?:[ \t]+(?:{_NAME_BRACKET_EXPANSION}[ \t]+"
    rf"(?={_UPPER_LETTER}))?{_NAME_TOKEN})*)"
)
_TRANSLATOR_NAME_RE = re.compile(_TRANSLATOR_NAME)
# The permissive form the credit selection has always used; it overruns into
# the following sentence, so credited_name repairs it with the name grammar.
# A name can open with the letter ayn or hamza ("ʿĀrif Ḥudhayfah", page 4135) or
# with an initial the source completes ("F[rederik] W[ilhelm] van
# Heerikhuizen", page 884).
_LOOSE_CREDIT_NAME = (
    rf"([ʿʾ‘’']?{_UPPER_LETTER}(?:\[{_NAME_LETTER}+\])?"
    rf"(?:{_NAME_LETTER}|[ \t.'-]){{2,60}})"
)
_LOOSE_CREDIT_NAME_RE = re.compile(_LOOSE_CREDIT_NAME)
# Keep the existing credit selection; repair only the name at that same anchor.
TRANSLATOR_PATTERNS = [
    re.compile(prefix + _LOOSE_CREDIT_NAME)
    for prefix in (
        r"[Tt]ranslated\s+by\s+",
        # The target language or what the translator added stands before the
        # name (pages 1836 and 1914).
        r"[Tt]ranslated\s+(?:into\s+[\w-]+|with\s+(?:an?\s+)?[^.\[\]\n;:]{3,60}?)"
        r"\s+by\s+",
        r"[Tt]ranslated with a foreword and preface by\s+",
        r"[Tt]ranslated and edited(?:\s+with\s+(?:a|an)\s+[a-z]+)?\s+by\s+",
        r"[Tt]ranslation\s+by\s+",
        r"[Üü]bersetzt\s+von\s+",
        r"[Üü]bertragen\s+von\s+",
        r"[Tt]raduit\s+par\s+",
        r"[Tt]raducción\s+(?:de|por)\s+",
        r"[Tt]raduzione\s+di\s+",
        r"[Tt]rans\.\s+",
    )
]
_TRANSLATOR_NOTE_RE = re.compile(
    r"\s+(?:from|into)\s+|\s+in$|"
    r"(?<=\.)\s+(?=Cover\b|Edited\b|Illustrated\b|Foreword\b|Preface\b|Afterword\b)"
)

# Page range patterns (shared by verify.py and 03b_llm_enrich.py)
# N/(M)p. — numbered + unnumbered pages (e.g. 285/(3)p. → 288 total)
PARENS_PAGE_RE = re.compile(r"(\d+)/\((\d+)\)\s*p", re.IGNORECASE)
# pp. (X)-Y or pp. X-Y — page range
PAGE_RANGE_RE = re.compile(r"pp?\.\s*\(?(\d+)\)?[-–](\d+)")

# Language detection from category names
CATEGORY_LANGUAGE_RE = re.compile(r"\(([\w-]+)\)\s*$")


# Spans whose years are no publication years. A quoted or linked title carries
# the dates of its subject ("[Die Weltminute von Waterloo: Napoleon, 18. Juni
# 1815]", page 1092; "[[Stefan Zweig 1881/1981. Aufsätze und Dokumente]]", page
# 2217), and the bracket directly after a title glosses that title ("[Stefan
# Zweig, 1881, died 1942, Austria]", page 4512). A range of more than ten years
# is a life or period span ("Stefan Zweig, 1881-1942", page 972; "1848-1938",
# page 2193), a number after "No." an issue (page 4840), a year glued to a
# preceding number an accession number ("Zugangsnummer 64.1893", page 3659),
# and a year inside a URL a path segment ("?p=2028", page 4779).
# A quoted title holds no italic markup; a quote the source left open
# ("'Tagebuch\" in ''Neues Wiener Journal'' … \"Die Augen", page 7396)
# therefore does not swallow the citation up to the next quote.
_QUOTED_TITLE_RE = re.compile(r'\\?["“„](?:[^"“”„\n\']|\'(?!\')){1,300}?\\?["”“]')
_ITALIC_TITLE_RE = re.compile(r"(?<!')''(?!')(?:(?!'').){1,300}?(?<!')''(?!')")
_LINK_TITLE_RE = re.compile(r"\[\[[^\[\]\n]{1,300}\]\]")
_TITLE_GLOSS_RE = re.compile(r"\s*\[[^\[\]\n]{1,300}\]")
# A "[Place, YEAR]" reference after a title states where and when it appeared.
_PLACE_YEAR_BRACKET_RE = re.compile(r",\s*\d{4}(?:/\d{2,4})?\]$")
# A span closed by a bracket ("'''[1949-1966]: Cassell", page 94; "[Barcelona,
# 1952-1978]") is the publication period of a set and stays readable; a slash
# joins the years of several printings ("[Leipzig, 1906/1920]", page 7339).
_YEAR_SPAN_RE = re.compile(
    r"\b(1[789]\d{2}|20[0-3]\d)\.?\s*[-–]\s*(1[789]\d{2}|20[0-3]\d)\b(?!\.?\s*\])"
)
_NON_PUBLICATION_YEAR_RE = re.compile(
    r"\bNo\.\s*\d{4}\b|\d[.,]\d{4}\b|https?://\S+|www\.\S+"
    # A decade ("1920s", Russian "1920-X", page 4042).
    r"|\b\d{4}(?:s|-[^\W\d_]{1,3})\b"
    # Page numbers after "p."/"pp." ("pp. 1201, 1335, … 2024", page 2225) and
    # the thousands of a print run ("[2029.-2058. Tsd.]", page 279).
    r"|\bpp?\.\s*\(?\d[\d()\s,;–-]*"
    r"|\b\d{1,6}\.\s*-\s*\d{1,6}\.\s*Tsd\b"
)


# The title statement of a contribution: a quoted title or a bracketed gloss
# opening the page and running to "in" before its container ("[Die Weltminute
# von Waterloo. Napoleon, 18. Juni 1815] in [[Zvezdni trenutki …]]", page 1504;
# "\"Der Märtyrer. Dostojewski, 22. Dezember 1849 in ''Insel-Almanach …''",
# page 3150, whose quote the source never closes).
_CONTRIBUTION_TITLE_RE = re.compile(
    r"\s*(?:\\?[\"“„]|\[)(?:(?![\]\"”]\.\s)[^\n])*?[\s\]\"”]in\b\s*:?\s*(?=''|\[\[|\n|\Z)"
)


def _blank(text, spans):
    chars = list(text)
    for start, end in spans:
        chars[start:end] = " " * (end - start)
    return "".join(chars)


def _publication_year_text(text, mask_italics=True):
    """The text with every span blanked whose years are no publication years.

    Blanking keeps offsets, so the first remaining year is still the earliest
    statement of the text. Italics are blanked only in the first pass: a
    container title such as ''Insel-Almanach auf das Jahr 1913'' can be the
    only dated statement of an entry.
    """
    spans = [m.span() for m in _NON_PUBLICATION_YEAR_RE.finditer(text)]
    statement = _CONTRIBUTION_TITLE_RE.match(text)
    if statement:
        spans.append(statement.span())
    spans += [
        m.span()
        for m in _YEAR_SPAN_RE.finditer(text)
        if int(m.group(2)) - int(m.group(1)) > 10
    ]
    spans += [m.span() for m in _LINK_TITLE_RE.finditer(text)]
    title_res = (
        [_QUOTED_TITLE_RE, _ITALIC_TITLE_RE] if mask_italics else [_QUOTED_TITLE_RE]
    )
    for title_re in title_res:
        for m in title_re.finditer(text):
            spans.append(m.span())
            gloss = _TITLE_GLOSS_RE.match(text, m.end())
            if gloss and not _PLACE_YEAR_BRACKET_RE.search(gloss.group(0)):
                spans.append(gloss.span())
    return _blank(text, spans)


def _valid_years(text):
    return [
        int(y)
        for y in YEAR_RE.findall(text)
        if MIN_VALID_YEAR <= int(y) <= MAX_VALID_YEAR
    ]


def _valid_year_matches(text):
    return [
        match
        for match in YEAR_RE.finditer(text)
        if MIN_VALID_YEAR <= int(match.group(1)) <= MAX_VALID_YEAR
    ]


def find_year(text):
    """The first publication year the text states with its span, or None.

    Years inside titles, title glosses, life and period spans, issue numbers
    and URLs are skipped. Where nothing else is dated, an italic container
    title may carry the year; otherwise the field stays empty, because a
    subject's date is no publication year. Blanking keeps offsets, so the
    span addresses the text itself.
    """
    if not text:
        return None
    for mask_italics in (True, False):
        matches = _valid_year_matches(_publication_year_text(text, mask_italics))
        if matches:
            return int(matches[0].group(1)), matches[0].span(1)
    return None


def extract_year(text):
    """The first publication year the text states, or None (find_year)."""
    found = find_year(text)
    return found[0] if found else None


def year_occurrences(text):
    """Every publication year the text states, by the rules of extract_year,
    with the spans of all its occurrences."""
    occurrences = {}
    for match in _valid_year_matches(_publication_year_text(text or "", False)):
        occurrences.setdefault(int(match.group(1)), []).append(match.span(1))
    return occurrences


def extract_all_years(text):
    """Every publication year the text states, by the rules of extract_year."""
    if not text:
        return []
    return sorted(set(_valid_years(_publication_year_text(text, mask_italics=False))))


# Phrases that are metadata, not publisher names
_PUBLISHER_REJECT = [
    "comments concerning",
    "staff of the",
    "see also",
    "contents",
]

# A contribution credit is never an imprint. The third publisher pattern ends
# on words such as "Edition", which matches the word inside a credit sentence
# ("Translated by X. 1st edition"); this predicate refuses that reading.
_CONTRIBUTION_CREDIT_RE = re.compile(
    r"\b(?:translat\w+|edited|editing|illustrated|compiled|selected|adapted"
    r"|revised|arranged)\b.{0,40}?\bby\b",
    re.IGNORECASE | re.DOTALL,
)


def names_a_contribution_credit(value):
    """Whether a candidate value states who translated, edited or illustrated."""
    return bool(value and _CONTRIBUTION_CREDIT_RE.search(value))


# An editor credit in the languages of the corpus; it names a person, so it is
# never a publisher ("herausgegeben von", "Hrsg. von", "edited by").
_EDITOR_CREDIT_RE = re.compile(
    r"\b(?:herausgegeben|hrsg\.|edited|ed\.|compiled)\s+(?:von|by)\b", re.IGNORECASE
)
# Lowercase openings a publisher name has in the source: the Arabic article
# ("al-Dār al-Qawmiyyah", page 4194) and the French elided article
# ("l'Université Charles-de-Gaulle - Lille 3", page 2401).
_LOWERCASE_NAME_OPENING_RE = re.compile(r"^(?:a[lnrstdz]|ash|el)-|^[ld]['’]\S")
# A pronoun, a determiner other than "The", a conjunction or a preposition opens
# a sentence, not a publisher name (page 103 "I wish to express").
# The articles "A" and "An" stay allowed: they open names in Portuguese and
# Breton ("A Esfera dos Livros", page 1794; "An Alarc'h embannadurioù", page
# 4212). German prepositions open a phrase ("Im Verlag der …", page 153).
_SENTENCE_OPENINGS = frozenset(
    "I We He She It They You My Our His Her Its Their Your This These That Those "
    "There Here When While After Before Although Because Since If In On At By "
    "For From With Of And But Or As Im Am Beim Bei Zum Zur Vom".split()
)


def publisher_shape_ok(value):
    """Whether a candidate has the shape of a publisher name.

    A name opens with a capital (after quotes), or with one of the lowercase
    articles the source writes; it stays on one line and is no editor
    credit and no sentence. A candidate failing this is prose the patterns
    caught, and the field stays empty rather than holding it.
    """
    if not value or "\n" in value:
        return False
    if _EDITOR_CREDIT_RE.search(value) or names_a_contribution_credit(value):
        return False
    # Quotes, and the ʿayn and hamza of a transliteration ("ʿAṭāʾī", page
    # 3656), stand before the first letter of a name.
    name = value.lstrip("\"'“”„«‘’ \\ʿʾ")
    if not name:
        return False
    if not (name[0].isupper() or _LOWERCASE_NAME_OPENING_RE.match(name)):
        return False
    return name.split()[0] not in _SENTENCE_OPENINGS


_EDITORIAL_TRANSLATOR_RE = re.compile(
    rf"\b[Tt]ranslated by (?P<name>the Editorial {_PUBLISHER_NAME})(?=\s*\])"
)
_CONTENTS_CREDITS_RE = re.compile(
    r"^'''Contents:?'''\s*<lst\b",
    re.MULTILINE | re.IGNORECASE,
)
_VERLAGSANSTALT_IMPRINT_RE = re.compile(
    rf"(?:^|(?<=\. )){_UPPER_LETTER}[^:\n.]{{1,38}}: "
    rf"(?P<name>{_PUBLISHER_NAME} Verlagsanstalt), (?=(?:1[789]|20)\d{{2}}\b)"
)


def find_publisher(text):
    """The publisher name the text states, with the span it was read from.

    Every match of a pattern is tried in source order, so prose the pattern
    catches first does not hide a name that follows it; a gap is the result
    where no candidate has the shape of a name.
    """
    if not text:
        return None
    imprint = _VERLAGSANSTALT_IMPRINT_RE.search(text)
    if imprint:
        return imprint.group("name"), imprint.span("name")
    undated_hdr = _UNDATED_HEADER_RE.search(text)
    if undated_hdr:
        parts = [p.strip() for p in undated_hdr.group(1).split(",") if p.strip()]
        if len(parts) >= 2:
            candidate = re.sub(r"'{2,3}", "", parts[0]).strip()
            if (
                len(candidate) >= 3
                and candidate not in ABSENCE_MARKS
                and publisher_shape_ok(candidate)
            ):
                start = undated_hdr.start(1) + undated_hdr.group(1).find(parts[0])
                return candidate, (start, start + len(parts[0]))
    undated_no = _UNDATED_NO_IMPRINT_PUB_RE.search(text)
    if undated_no and publisher_shape_ok(undated_no.group("name").strip()):
        return undated_no.group("name").strip(), undated_no.span("name")
    credit_spans = [
        match.span("name") for match in _EDITORIAL_TRANSLATOR_RE.finditer(text)
    ]
    for pattern in PUBLISHER_PATTERNS:
        for m in pattern.finditer(text):
            if any(start <= m.start(1) < end for start, end in credit_spans):
                continue
            pub = m.group(1).strip().rstrip(".,;:")
            # Clean wiki markup from publisher
            pub = re.sub(r"'{2,3}", "", pub).strip()
            if len(pub) < 3:
                continue
            # Reject metadata phrases
            if any(p in pub.lower() for p in _PUBLISHER_REJECT):
                continue
            if not publisher_shape_ok(pub):
                continue
            return pub, m.span(1)
    return None


def extract_publisher(text):
    """Extract publisher name from text (find_publisher)."""
    found = find_publisher(text)
    return found[0] if found else None


def clean_location(value):
    """Strip bold markup, reduce a 'Primary [Alternate]' form to the primary
    name, and trim brackets and trailing punctuation from a location token."""
    value = re.sub(r"'{2,3}", "", value).strip()
    value = re.split(r"\s*\[", value, maxsplit=1)[0]
    return value.strip().strip("[]").strip().rstrip(".,;:").strip()


def location_from_header(header):
    """Pick the location out of a publication-line header body (the text after
    '[YEAR]:'). The location is the segment after the last comma; a trailing US
    state code falls back to the city segment before it. A known city is
    preferred where the tail contains one, otherwise the literal source token is
    kept so non-Western places absent from the known list are still recovered."""
    parts = [p.strip() for p in header.split(",") if p.strip()]
    if len(parts) >= 2:
        tail = clean_location(parts[-1])
        if _US_STATE_RE.match(tail) and len(parts) >= 3:
            tail = clean_location(parts[-2])
        m = LOCATION_RE.search(tail)
        if m:
            return m.group(1).strip("[]")
        if tail and 2 <= len(tail) <= 40 and not re.search(r"\d", tail):
            return tail
    m = LOCATION_RE.search(header)
    if m:
        return m.group(1).strip("[]")
    return None


def extract_location(text):
    """Extract the publication location, preferring the publication line.

    Reads the bold '''[YEAR]: Publisher, Location''' header first, so a city in a
    chapter title cannot be taken as the place of publication. Headerless entries
    (excerpts, reviews, secondary literature) prefer a bracketed place, a
    [City, year] or [KnownCity] reference, and only fall back to a whole-text
    known-city search when no bracketed place is present, which keeps the
    location of entries that never had a publication header."""
    found = find_location(text)
    return found[0] if found else None


_SOURCE_CITATION_RE = re.compile(r"(?<=\.)\s+Source:\s+")
_IMPRINT_PLACE_BEFORE_YEAR_RE = re.compile(
    rf"(?:^|(?<=[.;\]]\s))({_UPPER_LETTER}[^:;.\n\[\]()\d]{{1,30}}):\s+"
    r"[^:\n\[\]]{2,80}?,\s*(?:1[789]|20)\d{2}\b",
    re.MULTILINE,
)


def find_location(text):
    """The publication location of extract_location with the span of the
    statement it was read from: the header's imprint, or the matched place."""
    if not text:
        return None
    m = PUBLICATION_LINE_RE.search(text)
    if m:
        loc = location_from_header(m.group(1))
        if loc:
            return loc, m.span(1)
        # Header present but carries no location: fall through to body heuristics.
    um = _UNDATED_HEADER_RE.search(text)
    if um:
        loc = location_from_header(um.group(1))
        if loc:
            return loc, um.span(1)
    source_cut = _SOURCE_CITATION_RE.search(text)
    body = text[: source_cut.start()] if source_cut else text
    # A bracketed known city (the original journal's place, e.g. "[Berlin]") is
    # preferred over a [City, year] reprint reference, so an article keeps its
    # first place of publication rather than the city of a later anthology.
    bk = BRACKET_KNOWN_RE.search(body)
    if bk:
        return bk.group(1), bk.span(1)
    bm = BRACKET_PLACE_RE.search(body)
    if bm:
        cleaned = clean_location(bm.group(1))
        if cleaned:
            return cleaned, bm.span(1)
    if not m and not um:
        im = _IMPRINT_PLACE_BEFORE_YEAR_RE.search(body)
        if im:
            cleaned = clean_location(im.group(1))
            if cleaned:
                return cleaned, im.span(1)
    m2 = LOCATION_RE.search(body)
    if m2:
        return m2.group(1).strip("[]"), m2.span(1)
    return None


def location_occurrences(text):
    """Every location of extract_all_locations with the spans of all its
    occurrences."""
    occurrences = {}
    for m in LOCATION_RE.finditer(text or ""):
        occurrences.setdefault(m.group(1).strip("[]"), []).append(m.span(1))
    return occurrences


def extract_all_locations(text):
    """Extract all locations mentioned in text."""
    if not text:
        return []
    return list(
        dict.fromkeys(m.group(1).strip("[]") for m in LOCATION_RE.finditer(text))
    )


def extract_page_count(text):
    """Extract page count from text (find_page_count)."""
    found = find_page_count(text)
    return found[0] if found else None


def find_page_count(text):
    """The numbered extent of the text with the span of its number.

    URLs are blanked so path/query fragments (e.g. '?p=1p') never read as an
    extent, and citation locators ('p. N', 'pp. N') are never matched.
    """
    if not text:
        return None
    cleaned = _blank(
        text, [m.span() for m in re.finditer(r"https?://\S+|www\.\S+", text)]
    )
    slash = _SLASH_PAGE_COUNT_RE.search(cleaned)
    if slash:
        main_body = max(int(part) for part in slash.group(1).split("/"))
        if 1 <= main_body <= 10000:
            return main_body, slash.span(1)
    found = [m for m in (p.search(cleaned) for p in PAGE_COUNT_PATTERNS) if m]
    for m in sorted(found, key=lambda m: m.start()):
        count = int(m.group(1))
        if 1 <= count <= 10000:
            return count, m.span(1)
    return None


# What follows the people of a credit without a sentence break: a second
# credit ("Eden and Cedar Paul with a new Introduction by Leon
# Botstein", page 495), the body the work was done for (page 1435), a topic
# (page 358), or the next sentence after an initial or a doubled blank (pages
# 877, 1925).
_CREDIT_TAIL_RE = re.compile(
    r"\s+(?:with|and)\s+an?\s.*|\s+(?:for the|of earlier)\s.*|\s+about\s.*"
    r"|\.\s+(?:Cover|Art editor|Artistic|Illustrated|Edited|Foreword|Afterword|Preface)\b.*",
    re.DOTALL,
)


def credited_name(text, start):
    """The people credited at ``start`` without what the clause adds to them."""
    name = _credited_wording(text, start)
    if name is None:
        return None
    name = _CREDIT_TAIL_RE.sub("", name).strip()
    return name if len(name) >= 3 else None


def _credited_wording(text, start):
    """Read the person name credited at ``start``, the position after a 'by'.

    Shared by the flat translator scalar and the publication-scoped credit
    layer, so both read one name grammar. Returns None where no name stands at
    that anchor.
    """
    loose = _LOOSE_CREDIT_NAME_RE.match(text, start)
    if not loose:
        return None
    legacy_name = loose.group(1).strip().rstrip(".,;:")
    legacy_name = re.sub(r"\s*'''.*$", "", legacy_name)
    legacy_name = legacy_name.strip().rstrip(".,;:")
    if len(legacy_name) < 3:
        return None
    name_match = _TRANSLATOR_NAME_RE.match(text, start)
    if name_match:
        # A stray period before an initial can be internal name punctuation
        # ("Anna. S. Kulisher. Afterword by …", page 2485): the name continues
        # after it and ends where the name grammar ends.
        stray = re.match(r"\.([ \t]+)(?=[A-Z]\.)", text[name_match.end() :])
        if stray:
            rest = _TRANSLATOR_NAME_RE.match(text, name_match.end() + stray.end())
            if rest:
                tail = _TRANSLATOR_NOTE_RE.split(rest.group(1), maxsplit=1)[0]
                return f"{name_match.group(1)}.{stray.group(1)}{tail}".strip()
            return legacy_name
        name = _TRANSLATOR_NOTE_RE.split(name_match.group(1), maxsplit=1)[0]
        name = name.strip()
        if len(name) >= 3:
            return name
    return legacy_name


# The source's misspellings of the credit word (pages 844, 3462, 4406, 5186).
_MISSPELT_TRANSLATED_RE = re.compile(
    r"\bTra(?:nslaetd|nsalted|mslated|nlsated)(?= (?:into \S+ )?by )"
)


def read_credit_words(text):
    """The text with a misspelt "Translated" spelt out, at the same length."""
    return _MISSPELT_TRANSLATED_RE.sub("Translated", text)


def extract_translator(text):
    """Extract a credit's name; this compatibility scalar does not resolve scope."""
    found = find_translator(text)
    return found[0] if found else None


def find_translator(text):
    """The credited name of extract_translator with the span it was read
    from: the name itself where it stands verbatim at its anchor, else the
    rest of its line."""
    if not text:
        return None
    text = read_credit_words(text)
    contents = _CONTENTS_CREDITS_RE.search(text)
    if contents:
        text = text[: contents.start()]
    editorial = _EDITORIAL_TRANSLATOR_RE.search(text)
    for pattern in TRANSLATOR_PATTERNS:
        m = pattern.search(text)
        if m:
            if editorial and editorial.start() < m.start():
                return editorial.group("name"), editorial.span("name")
            start = m.start(1)
            name = credited_name(text, start)
            if name:
                if text.startswith(name, start):
                    return name, (start, start + len(name))
                line_end = text.find("\n", start)
                return name, (start, len(text) if line_end < 0 else line_end)
    if editorial:
        return editorial.group("name"), editorial.span("name")
    return None


def find_explicit_language(text: str) -> tuple[str, tuple[int, int]] | None:
    """Read one unambiguous language statement, with its source range.

    Repeated lines naming the same language agree on that language, and a
    trailing editorial bracket ('Bulgarian [Also available in ...]') keeps its
    leading language name.
    """
    statements = list(re.finditer(r"^Language:[ \t]*(.+?)[ \t]*$", text, re.MULTILINE))
    if not statements:
        return None
    parsed: list[tuple[str, tuple[int, int]]] = []
    for match in statements:
        raw = match.group(1)
        base = re.sub(r"\s*\[[^\[\]\n]*\]\s*$", "", raw).strip()
        if base not in LANGUAGE_MAP:
            return None
        start = match.start(1)
        parsed.append((base, (start, start + len(base))))
    if len({lang for lang, _ in parsed}) == 1:
        return parsed[0]
    return None


def extract_language_from_title(page_title: str) -> str | None:
    """Infer language from a page title ending in ' / <Language>'."""
    if not page_title or " / " not in page_title:
        return None
    suffix = page_title.rsplit(" / ", 1)[1].strip()
    if suffix in LANGUAGE_MAP or suffix in LANGUAGES_WITHOUT_CODE:
        return suffix
    return None


def extract_language_from_category(categories):
    """Infer language from category names like 'Poetry / Individual Poems (German)'."""
    found = find_language_category(categories)
    return found[0] if found else None


def find_language_category(categories):
    """The language of extract_language_from_category with the index of the
    category it was read from, or None."""
    if not categories:
        return None
    missing_language = None
    for index, cat in enumerate(categories):
        m = CATEGORY_LANGUAGE_RE.search(cat)
        if m:
            lang = m.group(1)
            # Any other language the vocabulary knows fills a gap without
            # changing an existing multilingual scalar choice (page 5657,
            # "Azerbaijani").
            if lang in LANGUAGE_MAP or lang in LANGUAGES_WITHOUT_CODE:
                missing_language = missing_language or (lang, index)
            # Common language names in categories
            if lang in (
                "German",
                "English",
                "French",
                "Spanish",
                "Italian",
                "Portuguese",
                "Russian",
                "Chinese",
                "Japanese",
                "Arabic",
                "Hebrew",
                "Hindi",
                "Turkish",
                "Polish",
                "Czech",
                "Dutch",
                "Swedish",
                "Danish",
                "Norwegian",
                "Finnish",
                "Hungarian",
                "Romanian",
                "Greek",
                "Korean",
                "Serbian",
                "Croatian",
                "Bulgarian",
                "Slovak",
                "Slovenian",
                "Albanian",
                "Georgian",
                "Armenian",
                "Catalan",
                "Persian",
                "Urdu",
                "Bengali",
                "Thai",
                "Vietnamese",
                "Indonesian",
                "Ukrainian",
                "Yiddish",
                "Esperanto",
                "Latin",
            ):
                return lang, index
    return missing_language
