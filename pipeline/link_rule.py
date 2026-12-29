"""Decide by a rule which Wikidata links of the delivery are certain.

LLM agents proposed the links on places, publishers and persons. This rule
confirms a link when the evidence below leaves no other reading, and leaves
every other link a proposal. It was written down before Wikidata was queried.
"Confirmed by the rule" does not mean that a person has checked the link.

Two sentences were changed after the first results, and both are marked below.

Every kind of value
  1. The spelling of the source equals a label or an alias of the linked item,
     compared without case, accents and punctuation. Greek and Cyrillic labels
     are romanised first. An addition after a comma or in brackets must be
     another name of the item or the name of a region or country it lies in.

Place
  2. The item is a settlement or a municipality.
  3. A publication recorded for the place is in an official language of the
     place. Standard Chinese counts as Chinese and Bokmål and Nynorsk as
     Norwegian (changed after the first results, which had left every Chinese
     city undecided because Wikidata names the standard form).
  4. No other settlement of the same name stays plausible. A namesake drops out
     when the addition does not fit it, when no publication is in one of its
     official languages, when at least three publications are in a language
     that is official in the linked place and not there, or when the linked
     place has ten times its population (ten times its Wikipedia articles where
     a population is missing). A namesake that is ten times as large as the
     linked place in the same sense never drops out for the third reason (added
     after the first results, because three of the links a test moved to a
     namesake on purpose had been confirmed; it changed no decision).

Person
  2. The item is a human being. Its GND number stands in the person register of
     Stefan Zweig Digital under the same name, or conditions 3 to 5 hold.
  3. No other human being in Wikidata has the name.
  4. An occupation is one of writing, translating, editing or teaching.
  5. A publication is in a language of the person or of the person's country,
     and none is earlier than fifteen years after the birth.

Publisher
  2. The item is a publisher, and no other organisation has the name.
  3. Its seat is a linked place of publication of its books, or lies in the
     country of all of them.
  4. No publication is earlier than its foundation.

`fetch` freezes the evidence, `decide` applies the rule to it without network.

Usage
  python pipeline/link_rule.py fetch PERSONS   (PERSONS: SZDPER.xml of SZD)
  python pipeline/link_rule.py decide
"""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "data" / "provenance" / "wikidata-link-evidence.json"
DECISIONS = ROOT / "data" / "reconciliation" / "link-rule-decisions.json"
TEI = "{http://www.tei-c.org/ns/1.0}"
API = "https://www.wikidata.org/w/api.php"
# A public mirror of Wikidata at the University of Freiburg. The query service of
# Wikidata itself was out of order when the evidence was fetched.
SPARQL = "https://qlever.dev/api/wikidata"
PREFIXES = (
    "PREFIX wd: <http://www.wikidata.org/entity/> "
    "PREFIX wdt: <http://www.wikidata.org/prop/direct/> "
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
    "PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
    "PREFIX wikibase: <http://wikiba.se/ontology#> "
)
# Wikimedia asks for a descriptive client name; it carries no contact on purpose.
AGENT = "bibliography-link-check/1.0 (python-urllib)"
LABEL_LANGUAGES = ("en", "de", "fr", "es", "it", "pl", "mul")
MIN_PUBLICATIONS = 3
PROMINENCE = 10
# Wikidata names the standard form of a language where the bibliography names the language.
SAME_LANGUAGE = {"cmn": "zh", "nb": "no", "nn": "no"}

# Occupations of condition 4 for persons.
OCCUPATIONS = {
    "Q333634": "translator",
    "Q36180": "writer",
    "Q482980": "author",
    "Q1607826": "editor",
    "Q1930187": "journalist",
    "Q49757": "poet",
    "Q6625963": "novelist",
    "Q214917": "playwright",
    "Q11774202": "essayist",
    "Q4263842": "literary critic",
    "Q17167049": "literary scholar",
    "Q13418253": "philologist",
    "Q14467526": "linguist",
    "Q24262584": "Bible translator",
    "Q1622272": "university teacher",
    "Q2516866": "publisher",
    "Q4853732": "children's writer",
    "Q201788": "historian",
}

_CYRILLIC = dict(
    zip(
        "абвгдежзийклмнопрстуфхцчшщъыьэюяёіїєґј",
        "a b v g d e zh z i i k l m n o p r s t u f kh ts ch sh shch _ y _ e iu ia e "
        "i i ie g j".split(),
        strict=True,
    )
)
_GREEK = dict(
    zip(
        "αβγδεζηθικλμνξοπρσςτυφχψω",
        "a b g d e z e th i k l m n x o p r s s t y ph ch ps o".split(),
        strict=True,
    )
)
_ROMAN = {ord(k): v.replace("_", "") for k, v in {**_CYRILLIC, **_GREEK}.items()}


def fold(text: str) -> str:
    """Letters and digits only, without case and accents, Greek and Cyrillic romanised."""
    text = unicodedata.normalize("NFC", text).casefold()
    # й is one letter; only the accents of Greek and Latin letters are dropped.
    text = "".join(
        c if c in _CYRILLIC else unicodedata.normalize("NFKD", c) for c in text
    )
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.translate(_ROMAN).replace("ß", "ss").replace("ø", "o").replace("ł", "l")
    return " ".join(re.findall(r"\w+", re.sub(r"[ʹʺʻʼʾʿ'’`-]", "", text)))


def split_name(text: str) -> tuple[str, list[str]]:
    """'Cambridge, Mass.' and 'Calcutta (Kolkata)' as the name and its additions."""
    head, *rest = re.split(r"\s*[,(\[]\s*", text.strip())
    return head, [part.rstrip(")] ").strip() for part in rest if part.strip(")] ")]


def _names(item: dict) -> set[str]:
    return {fold(name) for name in item["names"]}


def _fits(item: dict, additions: list[str]) -> bool:
    known = _names(item) | {fold(name) for name in item.get("within", [])}
    return all(fold(part) in known for part in additions)


def _name_reason(text: str, item: dict) -> tuple[str, list[str]]:
    """Empty when the spelling is a name of the item, and the additions it has."""
    if fold(text) in _names(item):
        return "", []
    head, additions = split_name(text)
    if fold(head) not in _names(item):
        return "spelling is no label or alias of the item", additions
    if not _fits(item, additions):
        return "addition is no name of the item, its region or its country", additions
    return "", additions


def _official(item: dict) -> set[str]:
    return {SAME_LANGUAGE.get(code, code) for code in item["languages"]}


def _outweighs(item: dict, other: dict) -> bool:
    mine, theirs = item.get("population"), other.get("population")
    if mine and theirs:
        return mine >= PROMINENCE * theirs
    return item["sitelinks"] >= PROMINENCE * max(other["sitelinks"], 1)


def _place_reason(use: dict, item: dict, namesakes: dict[str, dict]) -> str:
    reason, additions = _name_reason(use["value"], item)
    if reason:
        return reason
    if not item["settlement"]:
        return "item is no settlement"
    spoken, own = use["languages"], _official(item)
    if not own & set(spoken):
        return "no publication in an official language of the place"
    for qid, other in namesakes.items():
        theirs = _official(other)
        only_here = sum(n for code, n in spoken.items() if code in own - theirs)
        if (
            not _fits(other, additions)
            or not theirs & set(spoken)
            or (only_here >= MIN_PUBLICATIONS and not _outweighs(other, item))
            or _outweighs(item, other)
        ):
            continue
        return f"namesake {qid} stays plausible"
    return ""


def _person_reason(use: dict, item: dict, namesakes: dict[str, dict]) -> str:
    reason, _ = _name_reason(use["value"], item)
    if reason:
        return reason
    if not item["human"]:
        return "item is no human being"
    if item["inRegister"]:
        return ""
    if namesakes:
        return f"namesake {min(namesakes)} in Wikidata"
    if not set(item["occupations"]) & OCCUPATIONS.keys():
        return "no occupation of writing, translating, editing or teaching"
    if not set(item["languages"]) & set(use["languages"]):
        return "no publication in a language of the person"
    if item["birth"] and use["firstYear"] and use["firstYear"] < item["birth"] + 15:
        return "a publication is too early for the life dates"
    return ""


def _publisher_reason(use: dict, item: dict, namesakes: dict[str, dict]) -> str:
    reason, _ = _name_reason(use["value"], item)
    if reason:
        return reason
    if not item["publisher"]:
        return "item is no publisher"
    if namesakes:
        return f"namesake {min(namesakes)} in Wikidata"
    in_country = use["countries"] and set(use["countries"]) <= set(item["countries"])
    if not set(item["seats"]) & set(use["places"]) and not in_country:
        return "seat does not match the places of publication"
    if item["founded"] and use["firstYear"] and use["firstYear"] < item["founded"]:
        return "a publication is earlier than the foundation"
    return ""


REASONS = {
    "pubPlace": _place_reason,
    "persName": _person_reason,
    "publisher": _publisher_reason,
}


def decide(evidence: dict) -> list[dict]:
    """The decision on every linked spelling, with the first condition it fails."""
    decisions = []
    for use in evidence["uses"]:
        item = evidence["items"][use["qid"]]
        # A namesake of a person or publisher counts by existing, only places have details.
        namesakes = {
            qid: evidence["items"].get(qid, {})
            for qid in evidence["namesakes"].get(f"{use['element']}|{use['value']}", [])
            if qid != use["qid"]
        }
        if use["element"] == "pubPlace":
            # A municipality and its town share a name and are one place here.
            namesakes = {
                qid: other
                for qid, other in namesakes.items()
                if qid not in item["withinIds"] and use["qid"] not in other["withinIds"]
            }
        reason = REASONS[use["element"]](use, item, namesakes)
        decisions.append(
            {
                "element": use["element"],
                "value": use["value"],
                "qid": use["qid"],
                "decision": "undecided" if reason else "confirmed-by-rule",
                **({"reason": reason} if reason else {}),
            }
        )
    return decisions


def _get(url: str, **params: str) -> dict:
    request = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={
            "User-Agent": AGENT,
            "Accept": "application/sparql-results+json, application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        result = json.load(response)
    time.sleep(1)
    return result


def _rows(query: str) -> list[dict[str, str]]:
    found = _get(SPARQL, query=PREFIXES + query)["results"]["bindings"]
    return [
        {
            k: v["value"].removeprefix("http://www.wikidata.org/entity/")
            for k, v in r.items()
        }
        for r in found
    ]


def _batches(values: list[str], size: int) -> list[list[str]]:
    return [values[i : i + size] for i in range(0, len(values), size)]


def _ids(qids: list[str]) -> str:
    return " ".join(f"wd:{qid}" for qid in qids)


def _uses(tei: Path) -> list[dict]:
    """Every linked spelling with the languages, years and places it occurs with."""
    prefix = "http://www.wikidata.org/entity/"
    found: dict[tuple[str, str, str], dict] = {}
    for bibl in ET.parse(tei).getroot().iter(f"{TEI}biblStruct"):
        codes = {
            el.get("mainLang", "").split("-")[0].replace("cmn", "zh")
            for el in bibl.iter(f"{TEI}textLang")
        } - {""}
        years = [
            int(el.get("when")[:4])
            for el in bibl.iter(f"{TEI}date")
            if re.match(r"\d{4}", el.get("when") or "")
        ]
        linked = [el for el in bibl.iter() if (el.get("ref") or "").startswith(prefix)]
        places = {
            el.get("ref").removeprefix(prefix)
            for el in linked
            if el.tag == f"{TEI}pubPlace"
        }
        for el in linked:
            key = (
                el.tag.removeprefix(TEI),
                "".join(el.itertext()).strip(),
                el.get("ref").removeprefix(prefix),
            )
            use = found.setdefault(
                key, {"n": 0, "years": [], "languages": Counter(), "places": set()}
            )
            use["n"] += 1
            use["years"] += years
            use["languages"].update(codes)
            use["places"] |= places
    return [
        {
            "element": "persName" if element == "orgName" else element,
            "value": value,
            "qid": qid,
            "occurrences": use["n"],
            "firstYear": min(use["years"], default=None),
            "languages": dict(sorted(use["languages"].items())),
            "places": sorted(use["places"]) if element == "publisher" else [],
        }
        for (element, value, qid), use in sorted(found.items())
    ]


def _namesakes(element: str, values: list[str]) -> dict[str, list[str]]:
    """Items of the same kind whose label or alias is the name, per spelling."""
    kinds = {
        "pubPlace": "?item wdt:P31/wdt:P279* ?k . VALUES ?k { wd:Q486972 wd:Q15284 }",
        "persName": "?item wdt:P31 wd:Q5 .",
        "publisher": "?item wdt:P31/wdt:P279* wd:Q43229 .",
    }
    heads: dict[str, list[str]] = defaultdict(list)
    for value in values:
        for name in {value, split_name(value)[0]}:
            heads[name].append(f"{element}|{value}")
    result: dict[str, set[str]] = defaultdict(set)
    codes = " ".join(f'"{code}"' for code in LABEL_LANGUAGES)
    for batch in _batches(sorted(heads), 80):
        names = " ".join(json.dumps(name, ensure_ascii=False) for name in batch)
        for row in _rows(
            f"SELECT DISTINCT ?n ?item WHERE {{ VALUES ?n {{ {names} }} "
            f"VALUES ?g {{ {codes} }} BIND(STRLANG(?n, ?g) AS ?l) "
            f"?item rdfs:label|skos:altLabel ?l . {kinds[element]} }}"
        ):
            for key in heads[row["n"]]:
                result[key].add(row["item"])
    return {key: sorted(qids) for key, qids in sorted(result.items())}


def _entities(qids: list[str]) -> dict[str, dict]:
    result = {}
    for batch in _batches(qids, 50):
        result |= _get(
            API,
            action="wbgetentities",
            ids="|".join(batch),
            props="labels|aliases|claims",
            format="json",
        )["entities"]
    return result


def _claims(entity: dict, prop: str) -> list:
    values = []
    for claim in entity.get("claims", {}).get(prop, []):
        value = claim["mainsnak"].get("datavalue", {}).get("value")
        if claim["rank"] != "deprecated" and value is not None:
            values.append(
                value["id"] if isinstance(value, dict) and "id" in value else value
            )
    return values


def _year(entity: dict, prop: str) -> int | None:
    years = [int(value["time"][1:5]) for value in _claims(entity, prop)]
    return min(years, default=None)


def _register(path: Path) -> dict[str, set[str]]:
    """GND number to the folded names of the person register of Stefan Zweig Digital."""
    result: dict[str, set[str]] = defaultdict(set)
    for person in ET.parse(path).getroot().iter(f"{TEI}person"):
        gnd = re.findall(r"d-nb\.info/gnd/([\dX-]+)", ET.tostring(person, "unicode"))
        for name in person.iter(f"{TEI}persName"):
            parts = [
                " ".join("".join(el.itertext()).split())
                for tag in ("forename", "surname")
                for el in name.iter(f"{TEI}{tag}")
            ]
            for number in gnd:
                result[number].add(fold(" ".join(parts)))
    return result


def fetch(tei: Path, persons: Path) -> dict:
    """Freeze what the rule reads: use in the export, items and namesakes."""
    uses = _uses(tei)
    values = defaultdict(list)
    for use in uses:
        values[use["element"]].append(use["value"])
    namesakes: dict[str, list[str]] = {}
    for element, names in values.items():
        namesakes |= _namesakes(element, sorted(set(names)))

    linked = {use["qid"] for use in uses}
    place_ids = {u["qid"] for u in uses if u["element"] == "pubPlace"}
    for key, qids in namesakes.items():
        if key.startswith("pubPlace|"):
            place_ids |= set(qids)
    entities = _entities(sorted(linked | place_ids))
    countries = {
        qid
        for q in linked - place_ids
        for prop in ("P27", "P17")
        for qid in _claims(entities[q], prop)
    }
    items: dict[str, dict] = {}
    for qid, entity in entities.items():
        labels = [x["value"] for x in entity.get("labels", {}).values()]
        aliases = [x["value"] for xs in entity.get("aliases", {}).values() for x in xs]
        items[qid] = {
            "label": entity.get("labels", {}).get("en", {}).get("value", ""),
            "names": sorted(set(labels + aliases))
            if qid in linked
            else sorted(set(labels)),
        }

    languages, within = defaultdict(set), defaultdict(dict)
    for batch in _batches(sorted(place_ids | countries), 250):
        for row in _rows(
            f"SELECT DISTINCT ?item ?code WHERE {{ VALUES ?item {{ {_ids(batch)} }} "
            "?item (wdt:P131*/wdt:P37)|(wdt:P17/wdt:P37)|wdt:P37 ?l . "
            "?l wdt:P218|wdt:P220|wdt:P424 ?code }"
        ):
            languages[row["item"]].add(row["code"])
    for batch in _batches(sorted(place_ids), 250):
        for row in _rows(
            f"SELECT ?item ?s (MAX(?p) AS ?pop) WHERE {{ VALUES ?item {{ {_ids(batch)} }} "
            "?item wikibase:sitelinks ?s . OPTIONAL { ?item wdt:P1082 ?p } } "
            "GROUP BY ?item ?s"
        ):
            items[row["item"]] |= {
                "sitelinks": int(row["s"]),
                "population": int(float(row["pop"])) if row.get("pop") else None,
            }
        for row in _rows(
            f"SELECT DISTINCT ?item ?u ?n WHERE {{ VALUES ?item {{ {_ids(batch)} }} "
            "?item (wdt:P131+)|wdt:P17 ?u . ?u rdfs:label ?n . "
            'FILTER(LANG(?n) IN ("en", "de")) }'
        ):
            within[row["item"]].setdefault(row["u"], set()).add(row["n"])
        settled = {
            row["item"]
            for row in _rows(
                f"SELECT DISTINCT ?item WHERE {{ VALUES ?item {{ {_ids(batch)} }} "
                "VALUES ?k { wd:Q486972 wd:Q15284 } ?item wdt:P31/wdt:P279* ?k }"
            )
        }
        for qid in batch:
            items[qid] |= {
                "settlement": qid in settled,
                "languages": sorted(languages[qid]),
                "within": sorted(set().union(*within[qid].values())),
                "withinIds": sorted(within[qid]),
                "countries": sorted(set(_claims(entities[qid], "P17"))),
            }

    register = _register(persons)
    others = sorted(linked - place_ids)
    publishers = {
        row["item"]
        for row in _rows(
            f"SELECT DISTINCT ?item WHERE {{ VALUES ?item {{ {_ids(others)} }} "
            "?item wdt:P31/wdt:P279* wd:Q2085381 }"
        )
    }
    codes = defaultdict(set)
    for row in _rows(
        f"SELECT DISTINCT ?item ?code WHERE {{ VALUES ?item {{ {_ids(others)} }} "
        "?item wdt:P1412|wdt:P103|wdt:P6886 ?l . ?l wdt:P218|wdt:P220|wdt:P424 ?code }"
    ):
        codes[row["item"]].add(row["code"])
    for qid in others:
        entity = entities[qid]
        homes = _claims(entity, "P27")
        items[qid] |= {
            "human": "Q5" in _claims(entity, "P31"),
            "publisher": qid in publishers,
            "occupations": sorted(_claims(entity, "P106")),
            "birth": _year(entity, "P569"),
            "founded": _year(entity, "P571"),
            "seats": sorted(set(_claims(entity, "P159") + _claims(entity, "P740"))),
            "countries": sorted(set(_claims(entity, "P17"))),
            "languages": sorted(codes[qid].union(*(languages[h] for h in homes))),
            "inRegister": bool(
                set().union(*(register.get(g, set()) for g in _claims(entity, "P227")))
                & _names(items[qid])
            ),
        }
    for use in uses:
        use["countries"] = sorted(
            {c for place in use["places"] for c in items[place]["countries"]}
        )
    return {
        "source": f"Wikidata through {API} and {SPARQL}",
        "retrieved": time.strftime("%Y-%m-%d"),
        "uses": uses,
        "namesakes": namesakes,
        "items": dict(sorted(items.items())),
    }


def _write(path: Path, value: object) -> None:
    text = json.dumps(value, ensure_ascii=False, indent=1, sort_keys=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str]) -> int:
    if argv[:1] == ["fetch"] and len(argv) == 2:
        tei = ROOT / "data" / "output" / "tei" / "klawiter-all.xml"
        _write(EVIDENCE, fetch(tei, Path(argv[1])))
        return 0
    if argv == ["decide"]:
        evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        decisions = decide(evidence)
        _write(
            DECISIONS,
            {
                "rule": "pipeline/link_rule.py",
                "evidence": EVIDENCE.relative_to(ROOT).as_posix(),
                "retrieved": evidence["retrieved"],
                "decisions": decisions,
            },
        )
        print(Counter((d["element"], d["decision"]) for d in decisions))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
