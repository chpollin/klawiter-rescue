"""Build the proposal network of the local explorer.

Script-pipeline module, called by rdf_explorer.build through PAGE_MODULES. It reads the
samePublicationAs proposals that merge_inventory() returns, joins print objects and Wiki
targets into connected components with a union-find, and classifies every component
twice: by its shape (how many print objects meet how many targets) and by what it holds
on the Wiki side (one publication, a whole page, a page beside one of its publications,
several publications of one page, or several pages). Both classifications partition
the components, and each print object and each target lies in exactly one component, so
the counts per class add up in each of the three units separately. Each print object
also gets one primary Wiki page, the page among its targets that most print objects of
its component are proposed for, so the large component splits by page into parts that
add up to its print objects. network.json goes into the snapshot folder under
data/print/, which Git ignores.

Every proposal is `proposed`. The network shows where proposals could hold together and
where they contradict each other; it decides nothing.
"""

import json
from collections import defaultdict
from pathlib import Path

import curation_case_529 as case

SHAPES = ("one-one", "many-one", "one-many", "many-many")
STATES = ("publication", "page", "page-and-publication", "competing", "pages")
UNITS = ("components", "print", "targets")
VOLUMES = ("I", "A1", "A2")
PAGE_PREFIX = "klawiter:entry/"


def _find(parent: dict[str, str], node: str) -> str:
    parent.setdefault(node, node)
    while parent[node] != node:
        parent[node] = parent[parent[node]]
        node = parent[node]
    return node


def _publication_labels(page_ids: set[int]) -> dict[int, list[list[str]]]:
    """Return every publication of a page in layer order as [iri, label]."""
    labels = {}
    for page_id in page_ids:
        path = case.ROOT / f"docs/data/publications/{page_id}.json"
        if not path.exists():
            labels[page_id] = []
            continue
        labels[page_id] = [
            [
                pub["id"],
                ", ".join(
                    str(part)
                    for part in (
                        pub.get("year"),
                        pub.get("editionStatement") or pub.get("publisher"),
                    )
                    if part
                ),
            ]
            for pub in json.loads(path.read_bytes())["publications"]
        ]
    return labels


def _shape(prints: int, targets: int) -> str:
    if targets == 1:
        return "one-one" if prints == 1 else "many-one"
    return "one-many" if prints == 1 else "many-many"


def _state(targets: list[str], page_of: dict[str, int]) -> tuple[str, bool, bool]:
    """Classify the Wiki side; also return the two marks that cut across classes."""
    pages = {page_of[t] for t in targets}
    whole = [t for t in targets if t.startswith(PAGE_PREFIX)]
    per_page = defaultdict(int)
    for target in targets:
        if not target.startswith(PAGE_PREFIX):
            per_page[page_of[target]] += 1
    competing = any(n > 1 for n in per_page.values())
    if len(pages) > 1:
        state = "pages"
    elif competing:
        state = "competing"
    elif whole and len(targets) > 1:
        state = "page-and-publication"
    elif whole:
        state = "page"
    else:
        state = "publication"
    return state, bool(whole), competing


def _primary_pages(
    pairs: dict[tuple[str, str], set], page_of: dict[str, int], root: dict[str, str]
) -> dict[str, int]:
    """Assign each print object to the page of its targets with most print objects.

    The count runs inside the print object's component; a tie goes to the lower page
    id, so the assignment is deterministic.
    """
    pages_of: dict[str, set[int]] = defaultdict(set)
    for print_id, target in pairs:
        pages_of[print_id].add(page_of[target])
    size: dict[tuple[str, int], int] = defaultdict(int)
    for print_id, pages in pages_of.items():
        for page in pages:
            size[root[print_id], page] += 1
    return {
        print_id: min(pages, key=lambda page: (-size[root[print_id], page], page))
        for print_id, pages in pages_of.items()
    }


def network_data(model: dict, concordance: dict) -> dict:
    """Return the components, their classes and the counts per unit."""
    page_of: dict[str, int] = {}
    pairs: dict[tuple[str, str], set[tuple[tuple[str, ...], str]]] = defaultdict(set)
    parent: dict[str, str] = {}
    for group in concordance["groups"]:
        for claim in group["claims"]:
            target = claim["target"]
            if page_of.setdefault(target, claim["page"]) != claim["page"]:
                raise ValueError(f"Target on two Wiki pages: {target}")
            pairs[group["id"], target].add((tuple(claim["fields"]), claim["rule"]))
            parent[_find(parent, "p" + group["id"])] = _find(parent, "t" + target)

    members: dict[str, tuple[list[str], list[str]]] = defaultdict(lambda: ([], []))
    for node in sorted(parent):
        members[_find(parent, node)][node[0] == "t"].append(node[1:])

    prints = sorted(n[1:] for n in parent if n[0] == "p")
    targets = sorted(n[1:] for n in parent if n[0] == "t")
    print_index = {key: i for i, key in enumerate(prints)}
    target_index = {key: i for i, key in enumerate(targets)}
    titles = {g["id"]: g["title"] for g in concordance["groups"]}
    page_titles = {p["id"]: p["title"] for p in model["pages"]}
    page_ids = set(page_of.values())
    primary = _primary_pages(
        pairs, page_of, {p: _find(parent, "p" + p) for p in prints}
    )

    counts = {
        unit: {state: dict.fromkeys(SHAPES, 0) for state in STATES} for unit in UNITS
    }
    components = []
    for component_prints, component_targets in members.values():
        shape = _shape(len(component_prints), len(component_targets))
        state, whole, competing = _state(component_targets, page_of)
        for unit, n in zip(
            UNITS, (1, len(component_prints), len(component_targets)), strict=True
        ):
            counts[unit][state][shape] += n
        components.append(
            dict(
                id=component_prints[0],
                shape=shape,
                state=state,
                pageTarget=whole,
                competing=competing,
                print=[print_index[p] for p in component_prints],
                targets=[target_index[t] for t in component_targets],
                pages=sorted({page_of[t] for t in component_targets}),
            )
        )
    components.sort(key=lambda c: (-len(c["print"]), -len(c["targets"]), c["id"]))

    field_sets: dict[tuple[str, ...], int] = {}
    rules: dict[str, int] = {}
    edges = []
    for (print_id, target), evidence in sorted(pairs.items()):
        edges.append(
            [
                print_index[print_id],
                target_index[target],
                [
                    [
                        field_sets.setdefault(f, len(field_sets)),
                        rules.setdefault(r, len(rules)),
                    ]
                    for f, r in sorted(evidence)
                ],
            ]
        )

    return dict(
        hash=concordance["hash"],
        shapes=list(SHAPES),
        states=list(STATES),
        units=list(UNITS),
        volumes=list(VOLUMES),
        inventory=len(concordance["groups"]),
        print=dict(
            id=prints,
            title=[titles[p] for p in prints],
            page=[primary[p] for p in prints],
        ),
        targets=dict(iri=targets, page=[page_of[t] for t in targets]),
        pages={
            str(page_id): dict(
                title=page_titles.get(page_id, f"Wiki-Seite {page_id}"),
                publications=labels,
            )
            for page_id, labels in sorted(_publication_labels(page_ids).items())
        },
        fieldSets=[list(f) for f in field_sets],
        rules=list(rules),
        edges=edges,
        components=components,
        counts=counts,
    )


def build(model: dict, concordance: dict, projection: dict, output: Path) -> dict:
    """Write network.json into the snapshot folder and return the data for checks."""
    data = network_data(model, concordance)
    (output / "network.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    return data
