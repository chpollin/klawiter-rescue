"""Measure the extraction of the bibliography against independent readings.

`draw` freezes the samples before anyone reads them: a stratified random sample,
a sample of difficult pages and a sealed second random sample for the closing
measurement. `packets` writes the source text of a sample without any extracted
value, so that a reader cannot lean on the data under test. `compare` checks two
readings against the source, against each other and against the TEI export.

A reading by an LLM agent is a proposal. It measures and shows where to look, and
it confirms nothing (`knowledge/governance.md`).

Usage:
    python pipeline/gold_standard.py draw TEI OUT
    python pipeline/gold_standard.py packets TEI SAMPLE PACKET_DIR
        [--sealed] [--later-export]
    python pipeline/gold_standard.py compare TEI SAMPLE READING_A READING_B REPORT
        [--sealed] [--later-export]
    python pipeline/gold_standard.py rates SAMPLE REPORT ADJUDICATION OUT [--sealed]
    python pipeline/gold_standard.py probe TEI SAMPLE READING_A READING_B OUT
        [--later-export]
    python pipeline/gold_standard.py layer PAGES READING_A READING_B OUT

`--sealed` takes the second random sample instead of the first two samples. It
serves one closing measurement, and its pages are printed for no other purpose.
`--later-export` accepts another export than the one the sample was drawn from
and records its hash. `probe` puts errors into the export on purpose and counts
how many of them the comparison with the readings brings up.

`layer` measures a new rule on held-out pages. It reads the publication layer
instead of the export and also the fields of the volume a text stands in.
"""

import argparse
import hashlib
import json
import random
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path

NS = {"t": "http://www.tei-c.org/ns/1.0"}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
ROOT = Path(__file__).resolve().parent.parent
SEED = 20261228
# Longer pages cannot be read in one piece beside others and stay outside the frame.
MAX_CHARS = 20_000
RANDOM_SIZE = 150
MIN_PER_STRATUM = 12
HARD_PER_SIGNAL = 10
PACKET_SIZE = 20
VERDICTS = {"correct", "wrong", "label", "incomplete", "debatable", "missing", "empty"}
MULTI = ("place", "publisher", "translator", "editor")
SINGLE = ("title", "year", "edition", "pages", "language")
FIELDS = SINGLE[:2] + MULTI + SINGLE[2:]
OPEN_PARTS, SEALED_PARTS = ("random", "hard"), ("sealed",)
# Journal or volume of a text, named as in the reading guide of the author pages.
CONTAINER = {"in": "title", "issue": "issue", "range": "pages"}
LAYER = ROOT / "docs" / "data" / "publications"
# Pages whose defects were found by reading on the day of the draw.
SEEN = "56 33 793 844 882 884 895 915 1814 1836 1914 2791 2989 3178 3932 4135 4486"
SEEN += " 5058 6416 7454 811 843 922 1196 1530 1737 1846 1854 1918 3165 3230 3430"
SEEN += " 3438 4100 4251 4649 4806 5040 5078 5094 5115 5164 5244 6506 6556 2462"
PAGE_REFERENCE = re.compile(
    r"SZDKLA\.(\d+)|src-wiki-(\d+)|publication/(\d+)-|entry/(\d+)"
    r"|[\"']?(?:page_?id|wikiPageId|page|id)[\"']?\s*[:=]\s*[\"']?(\d{1,4})\b",
    re.IGNORECASE,
)


def _text(element: ET.Element | None) -> str:
    return "" if element is None else " ".join("".join(element.itertext()).split())


def load(tei: Path) -> dict[str, dict]:
    """Return every wiki page with its source text and its exported records."""
    root = ET.parse(tei).getroot()
    records = {e.get(XML_ID): e for e in root.iter(f"{{{NS['t']}}}biblStruct")}
    described = defaultdict(list)
    for relation in root.iter(f"{{{NS['t']}}}relation"):
        target = (relation.get("passive") or "")[1:]
        if relation.get("name") == "describes" and target in records:
            described[relation.get("active")[1:]].append(records[target])
    pages = {}
    for bibl in root.findall(".//t:standOff/t:listBibl[@type='sources']/t:bibl", NS):
        key = bibl.get(XML_ID)
        quote = bibl.find("t:quote", NS)
        segs = bibl.findall("t:note[@type='categories']/t:seg", NS)
        pages[key.removeprefix("src-wiki-")] = {
            "title": _text(bibl.find("t:title", NS)),
            "categories": [_text(seg) for seg in segs],
            "text": "" if quote is None else "".join(quote.itertext()).strip(),
            "records": [_record(e) for e in described[key]],
        }
    return pages


def _record(e: ET.Element) -> dict:
    def values(*paths: str) -> list[str]:
        found = [_text(x) for path in paths for x in e.findall(path, NS)]
        return [v for v in dict.fromkeys(found) if v]

    imprint = "t:monogr/t:imprint/"
    return {
        "id": e.get(XML_ID),
        # A contribution carries its title in <analytic>, a book in <monogr>.
        "title": values("t:analytic/t:title") or values("t:monogr/t:title"),
        "year": values(imprint + "t:date"),
        "place": values(imprint + "t:pubPlace"),
        "publisher": values(imprint + "t:publisher"),
        "translator": values(
            ".//t:respStmt/t:persName[@role='translator']",
            ".//t:respStmt/t:orgName[@role='translator']",
        ),
        "editor": values(".//t:respStmt/t:persName[@role='editor']"),
        "edition": values("t:monogr/t:edition"),
        "pages": values("t:monogr/t:extent/t:measure"),
        "language": values("t:analytic/t:textLang", "t:monogr/t:textLang"),
    }


def stratum(page: dict) -> str:
    category = (page["categories"] or ["none"])[0]
    if category.startswith("Secondary Literature / Authors"):
        return "secondary-authors"
    if re.search(r"/ (Individual|Extracts)", category):
        return "individual-works"
    if re.match(r"(Collected|Translations by Zweig|Forewords)", category):
        return "collected-and-other"
    if "/ Volumes" in category and not category.startswith("Secondary"):
        return "volumes"
    return "secondary-titles-and-events"


def signals(page: dict) -> list[str]:
    """Name the properties that made earlier reviews find errors."""
    text, count = page["text"], len(page["records"])
    head = text.split("\n", 1)[0]
    later = re.search(r"Subsequent edition|Reprinted|2nd.{0,20} edition", text)
    found = {
        "many-records": count >= 4,
        "later-editions-in-one-record": count == 1 and later is not None,
        "joint-imprint": re.match(r"\[\d{4}[^\]]*\]", head) and " / " in head,
        "reference-to-other-book": count > 0
        and re.search(r"This is a review|Source:|See:.{0,80} in ", text),
        "no-record": count == 0 and len(text) > 200,
    }
    return [name for name, hit in found.items() if hit]


def used_pages(root: Path) -> set[str]:
    """Collect pages that rules, tests or earlier reviews have already seen."""
    used = set(SEEN.split())
    for folder in ("tests", "snapshots", "pipeline"):
        for path in sorted((root / folder).rglob("*")):
            if "__pycache__" in path.parts:
                continue
            if path.suffix in {".py", ".json", ".md", ".js", ".cjs"}:
                for match in PAGE_REFERENCE.finditer(path.read_text("utf-8")):
                    used.add(next(group for group in match.groups() if group))
    return used


def _allocate(pools: dict[str, list[str]], size: int) -> dict[str, int]:
    total = sum(map(len, pools.values()))
    share = {
        k: max(MIN_PER_STRATUM, round(size * len(v) / total)) for k, v in pools.items()
    }
    share[max(share, key=share.get)] += size - sum(share.values())
    return share


def draw(pages: dict[str, dict], used: set[str]) -> dict:
    frame = [k for k, p in pages.items() if p["text"] and len(p["text"]) <= MAX_CHARS]
    fresh = sorted((k for k in frame if k not in used), key=int)
    rng = random.Random(SEED)
    pools = defaultdict(list)
    for key in fresh:
        pools[stratum(pages[key])].append(key)
    share = _allocate(pools, RANDOM_SIZE)
    first, sealed = [], []
    for name in sorted(pools):
        drawn = rng.sample(pools[name], 2 * share[name])
        first += [{"page": k, "stratum": name} for k in drawn[: share[name]]]
        sealed += [{"page": k, "stratum": name} for k in drawn[share[name] :]]
    taken = {row["page"] for row in first + sealed}
    hard = []
    by_signal = defaultdict(list)
    for key in fresh:
        for name in signals(pages[key]):
            by_signal[name].append(key)
    for name in sorted(by_signal):
        rest = [k for k in by_signal[name] if k not in taken]
        for key in rng.sample(rest, min(HARD_PER_SIGNAL, len(rest))):
            hard.append({"page": key, "signal": name})
            taken.add(key)
    in_frame = Counter(stratum(pages[k]) for k in frame)
    return {
        "seed": SEED,
        "frame": dict(sorted(in_frame.items())),
        "fresh": {k: len(v) for k, v in sorted(pools.items())},
        "outsideFrame": len(pages) - len(frame),
        "random": first,
        "hard": hard,
        "sealed": sealed,
    }


def write_packets(
    pages: dict[str, dict], sample: dict, folder: Path, parts: tuple = OPEN_PARTS
) -> list[Path]:
    """Write numbered source lines in random order, without extracted values."""
    keys = [row["page"] for part in parts for row in sample[part]]
    random.Random(SEED + 1).shuffle(keys)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for start in range(0, len(keys), PACKET_SIZE):
        blocks = []
        for key in keys[start : start + PACKET_SIZE]:
            page = pages[key]
            lines = [
                f"{n}: {t}"
                for n, t in enumerate(page["text"].split("\n"), 1)
                if t.strip()
            ]
            blocks.append(
                f"##### PAGE {key}\nT: {page['title']}\nC: {' | '.join(page['categories'])}\n"
                + "\n".join(lines)
            )
        path = folder / f"packet-{start // PACKET_SIZE + 1:02d}.txt"
        path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
        written.append(path)
    return written


def norm(value: str) -> str:
    """Fold spelling differences that change nothing about the statement."""
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", value).split())


def _parts(field: str, values: list[str]) -> set[str]:
    if field == "place":
        values = [p for v in values for p in re.split(r"\s*/\s*", v)]
    elif field in ("translator", "editor"):
        values = [p for v in values for p in re.split(r",? and |, |; | & ", v)]
    # A gloss in brackets repeats the value in another language or spelling.
    values = [re.sub(r"\s*\[[^\]]*\]", "", v) or v for v in values]
    return {norm(v) for v in values if norm(v)}


def judge(field: str, gold: list[str], ours: list[str]) -> str:
    """Rate one field of a record against a reading."""
    g, o = _parts(field, gold), _parts(field, ours)
    if not g and not o:
        return "both-empty"
    if not o:
        return "missing"
    if not g:
        return "extra"
    if g == o or norm(" ".join(gold)) == norm(" ".join(ours)):
        return "same"
    if field in MULTI and o < g:
        return "incomplete"
    joined_g, joined_o = " ".join(sorted(g)), " ".join(sorted(o))
    if all(any(a in b or b in a for b in g) for a in o) and joined_g and joined_o:
        return "wording"
    return "different"


def _values(item: dict, field: str) -> list[str]:
    raw = item.get(field) or []
    if raw and isinstance(raw[0], str):
        raw = [raw]
    return [pair[0] for pair in raw if pair and pair[0]]


def pair(left: list[dict], right: list[dict]) -> tuple[list[tuple], list, list]:
    """Match records of one page, the best agreeing pair first."""
    scored = []
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            points = 0.0
            for field, weight in (
                ("year", 3),
                ("publisher", 2),
                ("title", 2),
                ("place", 1),
            ):
                points += weight * (
                    judge(field, a[field], b[field]) in ("same", "wording")
                )
            scored.append((-points, abs(i - j), i, j))
    pairs, used_l, used_r = [], set(), set()
    for points, _, i, j in sorted(scored):
        single = len(left) == len(right) == 1
        if i not in used_l and j not in used_r and (points <= -3 or single):
            pairs.append((left[i], right[j]))
            used_l.add(i)
            used_r.add(j)
    rest_l = [x for i, x in enumerate(left) if i not in used_l]
    rest_r = [x for j, x in enumerate(right) if j not in used_r]
    return sorted(pairs, key=lambda p: left.index(p[0])), rest_l, rest_r


def read_reading(path: Path) -> dict[str, dict]:
    files = sorted(path.glob("*.json")) if path.is_dir() else [path]
    return {str(p["page"]): p for f in files for p in json.loads(f.read_text("utf-8"))}


def unsupported(page: dict, reading: dict) -> list[str]:
    """List values a reader gave that do not stand in the cited line."""
    lines = page["text"].split("\n")
    problems = []
    for number, item in enumerate(reading["items"], 1):
        for field in FIELDS:
            raw = item.get(field) or []
            for value, where in [raw] if raw and isinstance(raw[0], str) else raw:
                if where in ("T", "C"):
                    source = (
                        page["title"] if where == "T" else " ".join(page["categories"])
                    )
                else:
                    at = int(where)
                    source = " ".join(lines[max(0, at - 1) : at + 1])
                if norm(value) not in norm(source):
                    problems.append(f"{number}.{field}: {value!r} not in {where}")
    return problems


def wilson(hits: int, total: int) -> tuple[float, float]:
    if not total:
        return (0.0, 1.0)
    z, p = 1.96, hits / total
    middle = p + z * z / (2 * total)
    spread = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return tuple(
        max(0.0, min(1.0, (middle + s * spread) / (1 + z * z / total))) for s in (-1, 1)
    )


def _records(reading: dict) -> list[dict]:
    items = [i for i in reading["items"] if i.get("kind") == "record"]
    return [{f: _values(i, f) for f in FIELDS} for i in items]


def compare(
    pages: dict, sample: dict, a: dict, b: dict, parts: tuple = OPEN_PARTS
) -> dict:
    """Compare the readings with each other and the export with both."""
    out = {"pages": [], "unsupported": {}, "unread": []}
    for part in parts:
        for row in sample[part]:
            key = row["page"]
            if key not in a or key not in b:
                out["unread"].append(key)
                continue
            page = pages[key]
            for name, reading in (("A", a[key]), ("B", b[key])):
                if problems := unsupported(page, reading):
                    out["unsupported"][f"{key}/{name}"] = problems
            ra, rb = _records(a[key]), _records(b[key])
            both, only_a, only_b = pair(ra, rb)
            result = {**row, "part": part, "stratum": stratum(page)}
            result["counts"] = {
                "A": len(ra),
                "B": len(rb),
                "data": len(page["records"]),
            }
            result["readersDiffer"] = [
                {"field": f, "A": x[f], "B": y[f], "verdict": v}
                for x, y in both
                for f in FIELDS
                if (v := judge(f, x[f], y[f])) not in ("same", "both-empty", "wording")
            ]
            result["onlyA"], result["onlyB"] = only_a, only_b
            result["fields"] = []
            for name, records in (("A", ra), ("B", rb)):
                matched, absent, surplus = pair(records, page["records"])
                result[f"notInData{name}"] = absent
                result[f"surplus{name}"] = [r["id"] for r in surplus]
                for gold, ours in matched:
                    for field in FIELDS:
                        verdict = judge(field, gold[field], ours[field])
                        result["fields"].append(
                            {
                                "reader": name,
                                "id": ours["id"],
                                "field": field,
                                "verdict": verdict,
                                "gold": gold[field],
                                "data": ours[field],
                            }
                        )
            out["pages"].append(result)
    return out


def summarise(result: dict) -> dict:
    """Count a defect only where both readers find the same one."""
    table = defaultdict(Counter)
    for page in result["pages"]:
        by_key = defaultdict(dict)
        for row in page["fields"]:
            by_key[(row["id"], row["field"])][row["reader"]] = row["verdict"]
        for (_, field), verdicts in by_key.items():
            if len(verdicts) < 2:
                table[page["part"], field]["one-reader-only"] += 1
            elif len(set(verdicts.values())) == 1:
                table[page["part"], field][verdicts["A"]] += 1
            else:
                table[page["part"], field]["readers-disagree"] += 1
    return {f"{part}/{field}": dict(count) for (part, field), count in table.items()}


def statuses(result: dict, judged: dict) -> list[dict]:
    """Settle every value both readers saw, an adjudicated one by its verdict."""
    known = {"same": "correct", "wording": "correct", "missing": "missing"}
    known |= {"incomplete": "incomplete", "both-empty": "empty"}
    settled, open_cases = [], []
    for page in result["pages"]:
        found = defaultdict(dict)
        for row in page["fields"]:
            found[row["id"], row["field"]][row["reader"]] = row["verdict"]
        for (key, field), verdicts in found.items():
            if len(verdicts) < 2:
                continue
            read = {known.get(verdict) for verdict in verdicts.values()}
            status = judged.get((key, field)) or (
                read.pop() if len(read) == 1 else None
            )
            if status is None:
                open_cases.append(f"{key}/{field}: {verdicts}")
                continue
            settled.append({**{k: page[k] for k in ("page", "part", "stratum")}})
            settled[-1] |= {"id": key, "field": field, "status": status}
    if open_cases:
        raise SystemExit("not adjudicated:\n" + "\n".join(open_cases))
    return settled


def _estimate(rows: list, pages: dict, frame: dict, top: set, base: set) -> float:
    """Ratio of two stratified totals, one row counting for its page."""
    upper = lower = 0.0
    for name, keys in pages.items():
        weight = frame[name] / len(keys)
        for key in keys:
            upper += weight * sum(r["status"] in top for r in rows.get(key, ()))
            lower += weight * sum(r["status"] in base for r in rows.get(key, ()))
    return upper / lower if lower else 0.0


def rates(sample: dict, result: dict, judged: dict, parts: tuple = OPEN_PARTS) -> dict:
    if unknown := set(judged.values()) - VERDICTS:
        raise SystemExit(f"unknown verdicts: {sorted(unknown)}")
    # The first part is the random one, which stands for the whole bibliography.
    drawn = parts[0]
    rows = statuses(result, judged)
    filled = {"correct", "wrong", "label", "incomplete", "debatable"}
    questions = {
        "wrong": ({"wrong"}, filled),
        "pageLabelAsTitle": ({"label"}, filled),
        "debatable": ({"debatable"}, filled),
        "missingOrIncomplete": ({"missing", "incomplete"}, filled | {"missing"}),
    }
    by_page, pages = defaultdict(list), defaultdict(list)
    for row in rows:
        if row["part"] == drawn:
            by_page[row["page"]].append(row)
    for row in sample[drawn]:
        pages[row["stratum"]].append(row["page"])
    rng = random.Random(SEED)
    out = {"weighted": {}, "fields": {}, "unrecordedPages": {}}
    for name, (top, base) in questions.items():
        draws = sorted(
            _estimate(
                by_page,
                {s: rng.choices(keys, k=len(keys)) for s, keys in pages.items()},
                sample["frame"],
                top,
                base,
            )
            for _ in range(2000)
        )
        share = _estimate(by_page, pages, sample["frame"], top, base)
        out["weighted"][name] = [round(v, 4) for v in (share, draws[50], draws[1949])]
    for part in parts:
        for field in FIELDS:
            count = Counter(
                r["status"] for r in rows if r["part"] == part and r["field"] == field
            )
            n = sum(count[s] for s in filled)
            low, high = wilson(count["wrong"], n)
            out["fields"][f"{part}/{field}"] = {
                **dict(count),
                "filled": n,
                "wrongInterval": [round(low, 4), round(high, 4)],
            }
    for name in sorted(pages):
        some = [
            p for p in result["pages"] if p["part"] == drawn and p["stratum"] == name
        ]
        read = [p for p in some if p["counts"]["A"] and p["counts"]["B"]]
        lost = sum(not p["counts"]["data"] for p in read)
        out["unrecordedPages"][name] = {
            "pagesWithPublication": len(read),
            "withoutRecord": lost,
            "interval": [round(v, 3) for v in wilson(lost, len(read))],
        }
    return out


def _surfaced(page: dict, a: dict, b: dict) -> set[tuple]:
    """What the comparison of one page puts before a person."""
    found: dict = defaultdict(dict)
    shown = set()
    for name, reading in (("A", a), ("B", b)):
        matched, absent, surplus = pair(_records(reading), page["records"])
        shown |= {("absent", name, n) for n in range(len(absent))}
        shown |= {("surplus", name, r["id"]) for r in surplus}
        for gold, ours in matched:
            for field in FIELDS:
                found[ours["id"], field][name] = judge(field, gold[field], ours[field])
    settled = ({"same"}, {"wording"}, {"same", "wording"}, {"both-empty"})
    return shown | {
        key for key, v in found.items() if set(v.values()) not in settled or len(v) < 2
    }


def probe(pages: dict, sample: dict, a: dict, b: dict, size: int = 200) -> dict:
    """Put single errors into the export and count those the comparison shows.

    A foreign value comes from another record of the same page where one differs,
    which is the error a wrong rule makes, and else from another page. Errors go
    only where the comparison held the value or record as settled, because the
    rest is put before a person anyway.
    """
    rng = random.Random(SEED + 2)
    drawn_pages = [r["page"] for r in sample["random"] + sample.get("sealed", [])]
    keys = [key for key in drawn_pages if key in a and key in b]
    if not keys:
        raise SystemExit("no page of the sample has both readings")
    everything = [r for k in keys for r in pages[k]["records"]]
    cases: dict[str, list[tuple]] = defaultdict(list)
    for key in keys:
        shown = _surfaced(pages[key], a[key], b[key])
        for at, record in enumerate(pages[key]["records"]):
            if {("surplus", name, record["id"]) for name in "AB"} & shown:
                continue
            cases["record removed"].append((key, at, None, None))
            for field in FIELDS:
                if (record["id"], field) in shown:
                    continue
                pools = (pages[key]["records"], everything)
                foreign = next(
                    (
                        rng.choice(other)
                        for pool in pools
                        if (
                            other := [
                                r[field]
                                for r in pool
                                if r[field]
                                and not _parts(field, r[field])
                                & _parts(field, record[field])
                            ]
                        )
                    ),
                    None,
                )
                if foreign and record[field]:
                    cases["value replaced"].append((key, at, field, foreign))
                    cases["value removed"].append((key, at, field, []))
                elif foreign:
                    cases["value added"].append((key, at, field, foreign))
    out = {}
    for kind, everything_of_kind in sorted(cases.items()):
        drawn = rng.sample(everything_of_kind, min(size, len(everything_of_kind)))
        missed = []
        for key, at, field, value in drawn:
            records = list(pages[key]["records"])
            before = _surfaced(pages[key], a[key], b[key])
            if field is None:
                del records[at]
            else:
                records[at] = {**records[at], field: value}
            after = _surfaced({**pages[key], "records": records}, a[key], b[key])
            if not after - before:
                missed.append([pages[key]["records"][at]["id"], field, value])
        hits = len(drawn) - len(missed)
        interval = [round(v, 3) for v in wilson(hits, len(drawn))]
        out[kind] = {"put in": len(drawn), "shown": hits, "interval": interval}
        out[kind]["missed"] = missed
    return out


def _layer_record(publication: dict) -> dict[str, list[str]]:
    container = publication.get("container") or {}
    imprints = publication.get("imprints") or []
    credits = publication.get("credits") or []

    def some(*values: object) -> list[str]:
        return list(dict.fromkeys(str(v) for v in values if v))

    record = {
        "id": publication["id"],
        "title": some(publication.get("title")),
        "year": some(publication.get("yearRaw")),
        "place": some(*publication.get("places", []), container.get("place")),
        "publisher": some(
            *[i.get("publisher") for i in imprints] or [publication.get("publisher")]
        ),
        "edition": some(publication.get("editionStatement")),
        "pages": some((publication.get("extent") or {}).get("raw")),
        "language": some(publication.get("language")),
    }
    for role in ("translator", "editor"):
        record[role] = some(*[c.get("name") for c in credits if c.get("role") == role])
    return record | {k: some(container.get(v)) for k, v in CONTAINER.items()}


def _share(pages: list[Counter], top: str, base: str) -> list[float]:
    """A share with its 95 % interval from resampling whole pages."""

    def ratio(rows: list[Counter]) -> float:
        return sum(r[top] for r in rows) / max(1, sum(r[base] for r in rows))

    rng = random.Random(SEED)
    draws = sorted(ratio(rng.choices(pages, k=len(pages))) for _ in range(2000))
    return [round(v, 4) for v in (ratio(pages), draws[50], draws[1949])]


def compare_layer(keys: list[str], a: dict, b: dict, layer: Path = LAYER) -> dict:
    """Compare the publication layer of held-out pages with two readings.

    A value counts as settled where both readers judge it alike. Every other
    value and every publication only one side has goes to `cases`.
    """
    fields = (*FIELDS, *CONTAINER)
    table: dict[str, Counter] = {field: Counter() for field in fields}
    counts: Counter = Counter()
    cases, pages = [], []
    for key in keys:
        tally: Counter = Counter()
        pages.append(tally)
        path = layer / f"{key}.json"
        data = json.loads(path.read_text("utf-8")) if path.exists() else {}
        ours = [_layer_record(p) for p in data.get("publications", [])]
        verdicts: dict = defaultdict(dict)
        seen: dict = defaultdict(set)
        for name, reading in (("A", a[key]), ("B", b[key])):
            items = [i for i in reading["items"] if i.get("kind") == "record"]
            read = [{f: _values(i, f) for f in fields} for i in items]
            pairs, absent, surplus = pair(read, ours)
            counts[f"read{name}"] += len(read)
            counts[f"paired{name}"] += len(pairs)
            tally["read"] += len(read)
            tally["absent"] += len(absent)
            for record in absent:
                cases.append({"page": key, "reader": name, "notInData": record})
            for gold, mine in pairs:
                seen[mine["id"]].add(name)
                for field in fields:
                    verdict = judge(field, gold[field], mine[field])
                    verdicts[mine["id"], field][name] = (verdict, gold[field])
        counts["data"] += len(ours)
        for record in ours:
            if len(seen[record["id"]]) < 2:
                missing = sorted({"A", "B"} - seen[record["id"]])
                cases.append({"page": key, "notReadBy": missing, "data": record})
        for (record_id, field), found in verdicts.items():
            if len(found) < 2:
                continue
            kinds = {v for v, _ in found.values()}
            settled = kinds <= {"same", "wording"} or kinds == {"both-empty"}
            verdict = min(kinds) if len(kinds) == 1 or settled else "readers-disagree"
            table[field][verdict] += 1
            tally["empty" if verdict == "both-empty" else "stated"] += 1
            tally["filled"] += verdict not in ("both-empty", "missing")
            tally["wrong"] += verdict in ("different", "extra")
            tally["gap"] += verdict in ("missing", "incomplete")
            if not settled:
                mine = next(r for r in ours if r["id"] == record_id)
                cases.append(
                    {
                        "page": key,
                        "id": record_id,
                        "field": field,
                        "verdict": verdict,
                        "data": mine[field],
                        "A": found["A"][1],
                        "B": found["B"][1],
                    }
                )
    shares = {
        "wrongValues": _share(pages, "wrong", "filled"),
        "missingValues": _share(pages, "gap", "stated"),
        "missingPublications": _share(pages, "absent", "read"),
    }
    return {"shares": shares, "counts": counts, "fields": table, "cases": cases}


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _write(path: Path, data: object) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, arguments in (
        ("draw", ("tei", "out")),
        ("packets", ("tei", "sample", "out")),
        ("compare", ("tei", "sample", "reading_a", "reading_b", "out")),
        ("rates", ("sample", "result", "adjudication", "out")),
        ("probe", ("tei", "sample", "reading_a", "reading_b", "out")),
        ("layer", ("held_out", "reading_a", "reading_b", "out")),
    ):
        command = commands.add_parser(name)
        for argument in arguments:
            command.add_argument(argument, type=Path)
        if name in ("packets", "compare", "rates"):
            command.add_argument("--sealed", action="store_true")
        if name in ("packets", "compare", "probe"):
            command.add_argument("--later-export", action="store_true")
    args = parser.parse_args()
    parts = SEALED_PARTS if getattr(args, "sealed", False) else OPEN_PARTS
    if args.command == "rates":
        sample, result, cases = (
            json.loads(path.read_text("utf-8"))
            for path in (args.sample, args.result, args.adjudication)
        )
        judged = {(c["id"], c["field"]): c["verdict"] for c in cases}
        _write(args.out, rates(sample, result, judged, parts))
        return
    if args.command == "layer":
        keys = json.loads(args.held_out.read_text("utf-8"))["heldOut"]
        result = compare_layer(
            keys, read_reading(args.reading_a), read_reading(args.reading_b)
        )
        _write(args.out, result)
        print(result["shares"], dict(result["counts"]))
        return
    pages = load(args.tei)
    if args.command == "draw":
        if args.out.exists():
            raise SystemExit(f"{args.out} exists, a drawn sample is never replaced")
        _write(
            args.out, {"teiSha256": _digest(args.tei), **draw(pages, used_pages(ROOT))}
        )
        return
    sample = json.loads(args.sample.read_text("utf-8"))
    export = _digest(args.tei)
    if sample["teiSha256"] != export and not args.later_export:
        raise SystemExit("the TEI is not the export the sample was drawn from")
    if args.command == "packets":
        print(f"{len(write_packets(pages, sample, args.out, parts))} packets")
        return
    a, b = read_reading(args.reading_a), read_reading(args.reading_b)
    if args.command == "probe":
        found = probe(pages, sample, a, b)
        _write(args.out, {"teiSha256": export, **found})
        print({k: (v["shown"], v["put in"]) for k, v in found.items()})
        return
    result = compare(pages, sample, a, b, parts)
    _write(args.out, {"teiSha256": export, "summary": summarise(result), **result})
    print(f"compared {len(result['pages'])}, unread {len(result['unread'])}")


if __name__ == "__main__":
    main()
