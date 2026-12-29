"""The delivery form of the Klawiter TEI, which GAMS ingests.

Data flow: the export of `export_tei.build()`, with every statement written out
at its value, and `data/reconciliation/szd-register-links.json`, to
`data/output/tei/SZDKLA.xml`. The delivery form says the same in less space.

- The responsibility and state that most values share stand once, as `respons`.
- Places, organisations, persons and works that values point to stand once in
  lists of the file, with their identifiers and the state of each link.
- Each record stands on one line.

`resolve` writes the statements out again and `differences` compares the result
with the export, so nothing of the export can be missing without a finding. The
checks of the project keep running on the export.
"""

from __future__ import annotations

import copy
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

import export_tei
from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
LINKS = ROOT / "data" / "reconciliation" / "szd-register-links.json"
OUT = export_tei.OUT_PUBLIC / "SZDKLA.xml"

T = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
WIKIDATA = export_tei.WIKIDATA_URI
SZD = {
    "SZDPER": "https://gams.uni-graz.at/o:szd.personen#",
    "SZDORG": "https://gams.uni-graz.at/o:szd.organisation#",
    "SZDWRK": "https://gams.uni-graz.at/o:szd.werkindex#",
}
RULE_APP = "#app-szd-register"
STATES = {"confirmed-by-rule": "#confirmed", "proposed": "#proposed"}

# The defaults hold where a value names its passage, and for the relations.
DEFAULTS = {"resp": "#app-rules", "ana": "#not-reviewed"}
DEFAULT_MATCH = "//*[@source or self::relation][not(@{})]"

# Element of a value: prefix of its entry, element of the entry, element of the name there.
KINDS = {
    "pubPlace": ("place", "place", "placeName"),
    "publisher": ("org", "org", "orgName"),
    "orgName": ("org", "org", "orgName"),
    "persName": ("person", "person", "persName"),
    "title": ("work", "bibl", "title"),
}
LISTS = {
    "place": ("listPlace", "mentioned"),
    "org": ("listOrg", "mentioned"),
    "person": ("listPerson", "mentioned"),
    "work": ("listBibl", "works"),
}
# First part of Klawiter's category on the pages that describe texts by Zweig.
WORK_CATEGORIES = {
    "Collected and Selected Works",
    "Collected and Selected Works in Translation",
    "Correspondence",
    "Dramas",
    "Essays",
    "Fiction",
    "Forewords and Afterwords",
    "Historical Studies",
    "Poetry",
}
RESPONS_RE = re.compile(
    r"^//(?P<tag>\w+)\[\. = (?P<q>['\"])(?P<text>.*)(?P=q)\]/@ref\[\. = '(?P<ref>[^']+)'\]$",
    re.S,
)

NOTE = (
    "Every value names the passage it was read from in @source. A value or relation without "
    "@resp was read by the rules of the Klawiter pipeline (app-rules). One without @ana has not "
    "been reviewed by a person (not-reviewed). The two respons elements with a match on @source "
    "state this for a program. Values without @source state their responsibility where they have one."
)
NOTE_LINKS = (
    "Places, organisations, persons and works that values point to stand in lists of this file. "
    "@resp and @ana of a name say who linked this spelling to Wikidata and in which state the "
    "link is. @resp and @ana of an identifier of Stefan Zweig Digital say the same for the link to "
    "its register. A link confirmed by rule has not been reviewed by a person."
)


def tag(el: etree._Element) -> str:
    return el.tag.removeprefix(T) if isinstance(el.tag, str) else ""


def value(el: etree._Element) -> str:
    return "".join(el.itertext())


def load_links(path: Path = LINKS) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sub(parent: etree._Element, name: str, content: str = "", **attrs: str):
    el = etree.SubElement(parent, T + name)
    for key, val in attrs.items():
        el.set(XML_ID if key == "xml_id" else key, val)
    if content:
        el.text = content
    return el


def szd_uri(ident: str) -> str:
    return SZD[ident.split(".")[0]] + ident


def link_statements(
    root: etree._Element,
) -> dict[tuple[str, str, str], tuple[str, str]]:
    """Who linked a spelling to an authority, and the state, from the export."""
    found = {}
    for el in root.iter(f"{T}respons"):
        if match := RESPONS_RE.match(el.get("match")):
            found[match["tag"], match["text"], match["ref"]] = (
                el.get("resp"),
                el.get("ana"),
            )
    return found


def _work_titles(root: etree._Element) -> list[etree._Element]:
    """Titles that name a text by Zweig: his own pages, never the container of a contribution."""
    own = set()
    for page in root.iter(f"{T}bibl"):
        if page.get("type") == "wikiPage":
            heads = {
                re.sub(r" \([^()]*\)$", "", value(seg).split(" / ")[0]).strip()
                for note in page.findall(f"{T}note")
                if note.get("type") == "categories"
                for seg in note
            }
            if heads & WORK_CATEGORIES and "Secondary Literature" not in heads:
                own.add(page.get(XML_ID))
    titles = []
    for rel in root.iter(f"{T}relation"):
        if rel.get("name") == "describes" and rel.get("active").lstrip("#") in own:
            titles.append(rel.get("passive").lstrip("#"))
    wanted = set(titles)
    found = []
    for pub in root.iter(f"{T}biblStruct"):
        if pub.get(XML_ID) not in wanted:
            continue
        head = pub.find(f"{T}analytic")
        head = pub.find(f"{T}monogr") if head is None else head
        found += head.findall(f"{T}title")
        for part in pub.iter(f"{T}relatedItem"):
            if part.get("type") == "constituent":
                found += part.findall(f"{T}bibl/{T}title")
    return found


def _linkable(root: etree._Element) -> list[etree._Element]:
    """The values that can point to an entry; the name of a person entry is none."""
    return [
        el
        for part in (root.find(f"{T}text"), root.find(f"{T}standOff"))
        for el in part.iter(*(T + k for k in KINDS))
        if tag(el.getparent()) != "person"
    ]


def deliver(export: etree._Element, links: dict) -> etree._Element:
    """The delivery form of an export; the export itself stays as it is."""
    root = copy.deepcopy(export)
    stand_off = root.find(f"{T}standOff")
    stated = link_statements(root)
    for el in list(stand_off.iter(f"{T}respons")):
        if RESPONS_RE.match(el.get("match")) is None:
            raise ValueError(f"unreadable respons: {el.get('match')}")
        el.getparent().remove(el)

    registers = {
        "persName": links["persons"],
        "publisher": links["organisations"],
        "orgName": links["organisations"],
        "title": links["works"],
    }
    entries: dict[str, dict] = {}
    works = set(_work_titles(root))
    for el in _linkable(root):
        name, spelling, ref = tag(el), value(el), el.get("ref")
        linked = registers.get(name, {}).get(" ".join(spelling.split()))
        if name == "title" and el not in works:
            linked = None
        if ref is None and linked is None:
            continue
        prefix = KINDS[name][0]
        wikidata = ref if ref and ref.startswith(WIKIDATA) else None
        register = None
        if ref and wikidata is None:
            register = ref.partition("#")[2], *stated[name, spelling, ref]
        if linked and (register is None or register[0] == linked["target"]):
            # What a person assigned precedes the rule that finds the same.
            register = register or (
                linked["target"],
                RULE_APP,
                STATES[linked["decision"]],
            )
        key = register[0] if register else wikidata.removeprefix(WIKIDATA)
        entry = entries.setdefault(
            f"{prefix}.{key}", {"kind": prefix, "names": {}, "ids": {}}
        )
        state = stated[name, spelling, ref] if wikidata else None
        # A value the operator assigned has no Wikidata link of its own, so it states none here.
        known = entry["names"].get((KINDS[name][2], spelling))
        if known and state and known != state:
            raise ValueError(f"two states for {name} {spelling!r}")
        entry["names"][KINDS[name][2], spelling] = known or state
        if wikidata:
            entry["ids"]["Wikidata", wikidata] = None
        if register:
            uri = szd_uri(register[0])
            before = entry["ids"].get((register[0].split(".")[0], uri))
            if before is None or register[1] != RULE_APP:
                entry["ids"][register[0].split(".")[0], uri] = register[1:]
        el.set("ref", f"#{prefix}.{key}")

    for (name, spelling), count in Counter(
        (e["kind"], n) for e in entries.values() for n in e["names"]
    ).items():
        if count > 1:
            raise ValueError(f"one spelling in {count} entries: {name} {spelling!r}")

    lists = {}
    first = stand_off.find(f"{T}listRelation")
    for prefix, (element, kind) in LISTS.items():
        chosen = sorted(
            (k for k, e in entries.items() if e["kind"] == prefix),
            key=lambda k: [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", k)],
        )
        if not chosen:
            continue
        lists[prefix] = etree.Element(T + element, type=kind)
        for key in chosen:
            entry = entries[key]
            node = _sub(lists[prefix], _entry_element(prefix), xml_id=key)
            for (element_name, spelling), state in sorted(entry["names"].items()):
                named = _sub(node, element_name, spelling)
                if state:
                    named.set("resp", state[0])
                    named.set("ana", state[1])
            for (id_type, uri), state in sorted(entry["ids"].items()):
                _idno(node, id_type, uri, state)
        if first is None:
            stand_off.append(lists[prefix])
        else:
            first.addprevious(lists[prefix])

    for person in root.iter(f"{T}person"):
        if linked := links["authorPages"].get(person.get(XML_ID)):
            if linked["name"] != " ".join(value(person.find(f"{T}persName")).split()):
                raise ValueError(f"stale register link of {person.get(XML_ID)}")
            _idno(
                person,
                linked["target"].split(".")[0],
                szd_uri(linked["target"]),
                (RULE_APP, STATES[linked["decision"]]),
            )

    for el in root.iter():
        if el.get("source") or tag(el) == "relation":
            for attr, default in DEFAULTS.items():
                if el.get(attr) is None:
                    raise ValueError(
                        f"{tag(el)} without @{attr} would take the default"
                    )
                if el.get(attr) == default:
                    del el.attrib[attr]
    for attr, default in DEFAULTS.items():
        _sub(
            stand_off,
            "respons",
            match=DEFAULT_MATCH.format(attr),
            locus="value",
            **{attr: default},
        )
    _header(root)
    _one_line_per_record(root)
    return root


def _entry_element(prefix: str) -> str:
    return next(k[1] for k in KINDS.values() if k[0] == prefix)


def _idno(parent: etree._Element, kind: str, uri: str, state: tuple | None) -> None:
    node = _sub(parent, "idno", uri, type=kind)
    if state:
        node.set("resp", state[0])
        node.set("ana", state[1])


def _header(root: etree._Element) -> None:
    encoding = root.find(f"{T}teiHeader/{T}encodingDesc")
    apps = encoding.find(f"{T}appInfo")
    app = _sub(
        apps,
        "application",
        ident="szd-register-links",
        version=apps[0].get("version"),
        xml_id=RULE_APP.lstrip("#"),
    )
    _sub(
        app,
        "desc",
        "Rules linking identical names and titles to the registers of Stefan Zweig Digital",
    )
    decl = etree.Element(f"{T}editorialDecl")
    interpretation = _sub(decl, "interpretation")
    _sub(interpretation, "p", NOTE)
    _sub(interpretation, "p", NOTE_LINKS)
    encoding.insert(0, decl)


def _clear(el: etree._Element) -> None:
    """Drop the indentation inside a record; the text of a source keeps its line breaks."""
    if tag(el) == "quote" or (el.text and el.text.strip()):
        return
    if len(el):
        el.text = None
    for child in el:
        child.tail = None
        _clear(child)


def _one_line_per_record(root: etree._Element) -> None:
    for holder in root.iter():
        if tag(holder) not in {
            "listBibl", "listPerson", "listPlace", "listOrg", "listRelation",
        }:  # fmt: skip
            continue
        holder.text = "\n"
        for record in holder:
            _clear(record)
            record.tail = "\n"
        holder.tail = "\n"
    root.find(f"{T}standOff").text = "\n"
    for el in root.iter(f"{T}respons"):
        el.tail = "\n"


def serialize(root: etree._Element) -> bytes:
    buf = io.BytesIO()
    etree.ElementTree(root).write(buf, encoding="UTF-8", xml_declaration=True)
    return buf.getvalue() + b"\n"


def resolve(delivered: etree._Element) -> etree._Element:
    """Write the defaults and the links out at the values again.

    @ref becomes the list of all targets of a value, and the links are stated
    in `respons` as in the export. Lists and register identifiers go.
    """
    root = copy.deepcopy(delivered)
    stand_off = root.find(f"{T}standOff")
    defaults = {}
    for el in list(stand_off.iter(f"{T}respons")):
        for attr in DEFAULTS:
            if el.get("match") == DEFAULT_MATCH.format(attr):
                defaults[attr] = el.get(attr)
                el.getparent().remove(el)
    for el in root.iter():
        if el.get("source") or tag(el) == "relation":
            for attr, default in defaults.items():
                if el.get(attr) is None:
                    el.set(attr, default)

    entries = {}
    for element, kind in LISTS.values():
        for holder in stand_off.findall(T + element):
            if holder.get("type") == kind:
                entries |= {entry.get(XML_ID): entry for entry in holder}
                stand_off.remove(holder)
    statements = set()
    for el in _linkable(root):
        ref = el.get("ref")
        if ref is None:
            continue
        entry = entries[ref.lstrip("#")]
        states = {value(n): n for n in entry if tag(n) == KINDS[tag(el)][2]}
        targets = []
        for idno in entry.findall(f"{T}idno"):
            holder = states[value(el)] if idno.get("type") == "Wikidata" else idno
            if holder.get("resp") is None:
                continue
            targets.append(idno.text)
            statements.add(
                (tag(el), value(el), idno.text, holder.get("resp"), holder.get("ana"))
            )
        el.set("ref", " ".join(targets))
    for person in root.iter(f"{T}person"):
        for idno in person.findall(f"{T}idno"):
            person.remove(idno)
    for name, spelling, ref, resp, ana in sorted(statements):
        mark = '"' if "'" in spelling else "'"
        _sub(
            stand_off,
            "respons",
            match=f"//{name}[. = {mark}{spelling}{mark}]/@ref[. = '{ref}']",
            locus="value",
            resp=resp,
            ana=ana,
        )
    encoding = root.find(f"{T}teiHeader/{T}encodingDesc")
    encoding.remove(encoding.find(f"{T}editorialDecl"))
    for app in list(encoding.iter(f"{T}application")):
        if app.get(XML_ID) == RULE_APP.lstrip("#"):
            app.getparent().remove(app)
    return root


def _mixed(el: etree._Element) -> bool:
    """Whether white space among the children of an element is text of the source."""
    return (
        tag(el) == "quote"
        or bool((el.text or "").strip())
        or any((child.tail or "").strip() for child in el)
    )


def differences(
    export: etree._Element, resolved: etree._Element
) -> tuple[list[str], Counter]:
    """What the resolved delivery form lacks or changes, and the links it adds.

    Added links are the ones the register rules made; every other difference is
    a finding.
    """
    findings: list[str] = []
    added: Counter = Counter()
    before, after = link_statements(export), link_statements(resolved)

    def walk(
        old: etree._Element, new: etree._Element, path: str, inside: bool = False
    ) -> None:
        here = f"{path}/{old.get(XML_ID) or tag(old)}"
        if old.tag != new.tag:
            findings.append(f"{here}: element {tag(new)}")
            return
        a, b = dict(old.attrib), dict(new.attrib)
        old_refs = set((a.pop("ref", None) or "").split())
        new_refs = set((b.pop("ref", None) or "").split())
        if missing := old_refs - new_refs:
            findings.append(f"{here}: @ref lacks {sorted(missing)}")
        for uri in new_refs - old_refs:
            if after.get((tag(old), value(old), uri), ("",))[0] == RULE_APP:
                added[tag(old)] += 1
            elif (tag(old), value(old), uri) in before:
                # The export links this spelling elsewhere; here it follows from the shared entry.
                added[f"{tag(old)} from its spelling"] += 1
            else:
                findings.append(f"{here}: @ref adds {uri}")
        if a != b:
            findings.append(f"{here}: attributes {a} became {b}")
        mixed = inside or _mixed(old) or _mixed(new)
        if (mixed or not len(old)) and (old.text or "") != (new.text or ""):
            findings.append(f"{here}: text {old.text!r} became {new.text!r}")
        if inside and (old.tail or "") != (new.tail or ""):
            findings.append(f"{here}: text after it {old.tail!r} became {new.tail!r}")
        olds = [c for c in old if tag(c) != "respons"]
        news = [c for c in new if tag(c) != "respons"]
        if len(olds) != len(news):
            findings.append(f"{here}: {len(olds)} children became {len(news)}")
        for x, y in zip(olds, news):
            walk(x, y, here, mixed)

    walk(export, resolved, "")
    for key, state in before.items():
        if after.get(key) != state:
            findings.append(f"link {key}: {state} became {after.get(key)}")
    for key in after.keys() - before.keys():
        if after[key][0] != RULE_APP:
            findings.append(f"link {key}: {after[key]} is new")
    return findings, added


def main() -> int:
    source = export_tei.OUT_PUBLIC / "klawiter-all.xml"
    if not source.is_file():
        sys.exit(f"missing {source}, run export_tei.py first")
    export = etree.parse(str(source)).getroot()
    raw = serialize(deliver(export, load_links()))
    findings, added = differences(export, resolve(etree.fromstring(raw)))
    if findings:
        print("\n".join(findings[:20]), file=sys.stderr)
        print(f"FEHLER {len(findings)} differences to the export", file=sys.stderr)
        return 1
    OUT.write_bytes(raw)
    print(
        f"wrote {OUT.relative_to(ROOT)}, {len(raw):,} of {source.stat().st_size:,} bytes; "
        f"links to registers {dict(added)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
