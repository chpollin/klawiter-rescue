"""Check title boundaries on the source blocks of the Wiki title review."""

import json

from lib.publications import build_page_publications, load_attested_places

TITLES = {
    "54-1981-c": "Ungeduld des Herzens. Roman",
    "150-1917-a": "Erinnerungen an Emile Verhaeren",
    "783-1975-a": "Die Kette. Ein Novellenkreis",
    "999-1987-a": "Mingsang duantoutai de faguo wanghou",
    "1949-2012-b": "Stefan & Lotte Zweig. Cartas da América. Rio, Buenos Aires e Nova York, 1940-42",
    "2184-1965-a": "Kindlers Literatur-Lexikon",
    "2791-2001-a": "El mundo de ayer. Memorias de un Europeo",
    "2861-1930-b": "The Struggle with the Daimon: Hölderlin - Kleist - Nietzsche",
    "4129-2003-a": "Mārī Anṭuwānīt",
    "4163-1946-a": "Irmiyā. Riwāyah tārīkhiyyah sharqiyyah",
    "4174-1990-a": "Taimane pisimavok",
    "4376-1943-a": "Schack, Amok och andra noveller",
    "4456-1964-a": "The Royal Game",
    "4916-1942-b": "Schachnovelle",
    "7424-1981-a": "Schauplätze der Weltliteratur: Leere Felder, Stefan Zweig und die Schachnovelle",
}

# No borrowing across sections (35, 760), editions (75), or from lists of
# articles, original-title glosses, set labels, credits and ambiguous links.
OPEN = {
    "10-1984-a",
    "34-1937-a",
    "35-1981-b",
    "40-2017-a",
    "66-1983-a",
    "67-1987-a",
    "68-1990-a",
    "75-1960-a",
    "249-1988-b",
    "279-1993-a",
    "279-2009-c",
    "726-x-a",
    "760-1964-a",
    "843-1998-a",
    "888-2007-a",
    "1977-1960-a",
    "2083-1993-a",
    "2263-1944-a",
    "2294-2010-a",
    "2330-1981-a",
    "2521-2013-a",
    "3152-1989-a",
    "3152-1991-a",
    "3953-2017-a",
    "4058-1981-a",
    "4851-2008-a",
    "5306-2007-a",
    "5330-1947-a",
    "6728-1961-a",
}


def test_only_titles_within_their_own_publication(classified_rows: list[dict]) -> None:
    places = load_attested_places()
    pending = TITLES.keys() | OPEN
    pages = {key.split("-")[0] for key in pending}
    for row in classified_rows:
        if row["page_id"] not in pages:
            continue
        layer = build_page_publications(
            int(row["page_id"]),
            row["raw_content"],
            row["page_title"],
            json.loads(row["categories"]),
            places,
            row["clean_content"],
        )
        for pub in layer["publications"]:
            key = pub["id"].removeprefix("klawiter:publication/")
            if key not in TITLES and key not in OPEN:
                continue
            pending.remove(key)
            if key in OPEN:
                assert "title" not in pub, key
                continue
            assert pub["title"] == TITLES[key], key
            assert pub["provenance"]["title"] == "regex"
            (span,) = pub["valueSpans"]["title"]
            start, end = span["textStart"], span["textEnd"]
            cut = pub["sourceSlice"]
            assert cut["textStart"] <= start < end <= cut["textEnd"], key
            assert row["clean_content"][start:end] == TITLES[key], key
    assert not pending
