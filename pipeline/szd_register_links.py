"""Links from the values of the Klawiter export to the registers of Stefan Zweig Digital.

Data flow: the full export `data/output/tei/klawiter-all.xml` and the registers
SZDPER, SZDORG and SZDWRK of the SZD repository, with its library SZDBIB as
evidence, to `data/reconciliation/szd-register-links.json`. `tei_delivery.py`
reads that file, so a build needs no copy of the SZD repository.

Usage: python pipeline/szd_register_links.py ../SZD

Every link starts from an identical name or title that occurs once in its
register. Identity of names alone gives a proposal. A person is confirmed by
rule in two cases. The library of Stefan Zweig names the register person in the
same function for a book by Zweig, or the name is that of Zweig himself.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
TEI = ROOT / "data" / "output" / "tei" / "klawiter-all.xml"
OUT = ROOT / "data" / "reconciliation" / "szd-register-links.json"

T = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
ZWEIG = "SZDPER.1560"
REGISTERS = {
    "persons": "data/Index/Person/SZDPER.xml",
    "organisations": "data/Index/Organisation/SZDORG.xml",
    "works": "data/Index/Werke/SZDWRK.xml",
    "library": "data/Library/SZDBIB.xml",
}
# The library names a function more finely than the export, which has one role for contributions.
LIBRARY_ROLES = {"preface": "contributor", "afterword": "contributor"}


def text(node: etree._Element | None) -> str:
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def _unique(index: dict[str, set[str]]) -> dict[str, str]:
    """The names that belong to one register entry only."""
    return {name: next(iter(ids)) for name, ids in index.items() if len(ids) == 1}


def work_titles(root: etree._Element) -> dict[str, str]:
    """Titles that name one work of the register and no other one with an addition.

    The register tells "Balzac", "Balzac (1908)" and "Balzac (1946)" apart, and
    a story from the volume named after it. The bare title decides none of them.
    """
    index = defaultdict(set)
    every = set()
    for work in root.iter(f"{T}bibl"):
        for title in work.findall(f"{T}title"):
            if work.get(XML_ID):
                every.add(text(title))
                if title.get("type") != "compilation":
                    index[text(title)].add(work.get(XML_ID))
    return {
        title: target
        for title, target in _unique(index).items()
        if not any(other.startswith((f"{title}. ", f"{title} (")) for other in every)
    }


def person_names(root: etree._Element) -> tuple[dict[str, str], dict[str, str]]:
    """Register persons by "Forename Surname" and by "Surname, Forename"."""
    direct, inverted = defaultdict(set), defaultdict(set)
    for person in root.iter(f"{T}person"):
        name = person.find(f"{T}persName")
        first, last = text(name.find(f"{T}forename")), text(name.find(f"{T}surname"))
        if first and last:
            direct[f"{first} {last}"].add(person.get(XML_ID))
            inverted[f"{last}, {first}"].add(person.get(XML_ID))
    return _unique(direct), _unique(inverted)


def library_roles(root: etree._Element) -> dict[tuple[str, str], str]:
    """Person and function in the books by Zweig, with one book as evidence."""
    found: dict[tuple[str, str], str] = {}
    for book in root.iter(f"{T}biblFull"):
        stmt = book.find(f"{T}fileDesc/{T}titleStmt")
        named = [
            (
                el.get("ref", "").lstrip("#"),
                el.get("role") or el.tag.removeprefix(T),
            )
            for el in stmt.iter(f"{T}author", f"{T}editor")
        ]
        if (ZWEIG, "author") not in named:
            continue
        for person, role in named:
            if role != "author":
                key = person, LIBRARY_ROLES.get(role, role)
                found.setdefault(key, book.get(XML_ID))
    return found


def link(export: etree._Element, registers: dict[str, etree._Element]) -> dict:
    direct, inverted = person_names(registers["persons"])
    library = library_roles(registers["library"])

    roles: dict[str, set[str]] = defaultdict(set)
    for el in export.iter(f"{T}persName"):
        if el.get("role"):
            roles[text(el)].add(el.get("role"))
    persons = {}
    for name in sorted(roles.keys() & direct.keys()):
        target = direct[name]
        books = {
            role: library[target, role]
            for role in sorted(roles[name])
            if (target, role) in library
        }
        entry = {"target": target, "decision": "proposed", "basis": "same-name"}
        if target == ZWEIG:
            entry |= {
                "decision": "confirmed-by-rule",
                "basis": "subject-of-bibliography",
            }
        elif books:
            entry |= {
                "decision": "confirmed-by-rule",
                "basis": "same-function-in-library",
                "evidence": books,
            }
        persons[name] = entry

    pages = {
        text(person.find(f"{T}persName")): person.get(XML_ID)
        for person in export.iter(f"{T}person")
    }
    authors = {
        pages[name]: {
            "name": name,
            "target": inverted[name],
            "decision": "proposed",
            "basis": "same-name",
        }
        for name in sorted(pages.keys() & inverted.keys())
    }

    org_index = defaultdict(set)
    for org in registers["organisations"].iter(f"{T}org"):
        for name in org.findall(f"{T}orgName"):
            org_index[text(name)].add(org.get(XML_ID))
    named = {text(el) for el in export.iter(f"{T}publisher", f"{T}orgName")}
    organisations = {
        name: {"target": target, "decision": "proposed", "basis": "same-name"}
        for name, target in sorted(_unique(org_index).items())
        if name in named and name != "Literaturarchiv Salzburg"
    }

    titles = {text(el) for el in export.iter(f"{T}title")}
    works = {
        title: {"target": target, "decision": "proposed", "basis": "same-title"}
        for title, target in sorted(work_titles(registers["works"]).items())
        if title in titles
    }
    return {
        "persons": persons,
        "authorPages": authors,
        "organisations": organisations,
        "works": works,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    szd = Path(argv[0])
    paths = {name: szd / rel for name, rel in REGISTERS.items()}
    missing = [str(p) for p in (TEI, *paths.values()) if not p.is_file()]
    if missing:
        sys.exit(
            f"missing input, run export_tei.py and name the SZD repository: {missing}"
        )
    links = link(
        etree.parse(str(TEI)).getroot(),
        {name: etree.parse(str(path)).getroot() for name, path in paths.items()},
    )
    doc = {
        "rule": "pipeline/szd_register_links.py",
        "registers": {
            # Line endings differ between checkouts and say nothing about the content.
            REGISTERS[name]: hashlib.sha256(
                path.read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            for name, path in paths.items()
        },
        **links,
    }
    OUT.write_text(
        json.dumps(doc, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for kind, found in links.items():
        print(kind, dict(Counter(d["decision"] for d in found.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
