"""Search the pinned Wiki text independently of the print concordance.

Build the local index with --build. Search using one or more quoted terms, or
retrieve the full Wiki source with --page. The index contains no print data.
"""

import argparse
import csv
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from _common import PROJECT_ROOT
from blind_identity import PILOT, _hash

SOURCE = PROJECT_ROOT / "data" / "intermediate" / "02_encoding_fixed.csv"
INDEX = PILOT / "wiki-source.sqlite3"


def build() -> None:
    digest = _hash(SOURCE)
    if INDEX.exists():
        with closing(sqlite3.connect(INDEX)) as db:
            if db.execute("select sha256 from input").fetchone() != (digest,):
                raise ValueError("Blind Wiki search index belongs to another source")
        return
    csv.field_size_limit(2**31 - 1)
    with TemporaryDirectory(dir=INDEX.parent) as directory:
        tmp = Path(directory) / "wiki.sqlite3"
        _index(tmp, digest)
        tmp.replace(INDEX)


def _index(tmp: Path, digest: str) -> None:
    with (
        closing(sqlite3.connect(tmp)) as db,
        SOURCE.open(encoding="utf-8-sig") as source,
    ):
        db.execute("create table input (sha256 text)")
        db.execute("insert into input values (?)", (digest,))
        db.execute(
            "create virtual table wiki using fts5(title, text, "
            "tokenize='unicode61 remove_diacritics 2')"
        )
        db.executemany(
            "insert into wiki(rowid,title,text) values (?,?,?)",
            (
                (int(row["page_id"]), row["page_title"], row["content"])
                for row in csv.DictReader(source)
            ),
        )
        db.commit()


def _query(value: str) -> str:
    terms = re.findall(r"[^\W_]+", value)
    if not terms:
        raise ValueError("Supply at least one searchable term")
    return " AND ".join(f'"{term}"' for term in terms)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("terms", nargs="*")
    cli.add_argument("--build", action="store_true")
    cli.add_argument("--page", type=int)
    cli.add_argument("--limit", type=int, default=7)
    args = cli.parse_args()
    if args.build:
        build()
    if not args.terms and args.page is None:
        if args.build:
            return
        cli.error("Pass search terms, --page or --build")
    with closing(sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)) as db:
        if args.page is not None:
            row = db.execute(
                "select rowid, title, text from wiki where rowid = ?", (args.page,)
            ).fetchone()
            if row is None:
                cli.error(f"Wiki page not available: {args.page}")
            print(
                json.dumps(
                    dict(zip(("page", "title", "text"), row)), ensure_ascii=False
                )
            )
        for term in args.terms:
            hits = db.execute(
                """
                select rowid, title, snippet(wiki, -1, '[', ']', ' … ', 24)
                from wiki where wiki match ? order by bm25(wiki, 6, 1), rowid limit ?
                """,
                (_query(term), args.limit),
            ).fetchall()
            print(json.dumps({"query": term, "hits": hits}, ensure_ascii=False))


if __name__ == "__main__":
    main()
