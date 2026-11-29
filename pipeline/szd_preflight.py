"""Build a local Wiki-only SZD package and exercise the SZD renderers.

The ingest directory contains one TEI file. Validation, rendered HTML and
RDF are separate local evidence. Run uv run python pipeline/szd_preflight.py.
"""

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import mkdtemp

import export_tei
from acceptance import (
    SZD_SPLIT,
    XML_ID,
    T,
    _profile,
    _schema_check,
    _tei_all,
    check_export,
)
from lxml import etree, html

PID = "o:szd.klawiter"
MODE = "kla.essays.volumes.rumanian"
PAGE_ID = "SZDKLA.212.1"
HOLDING = "data/Klawiter/SZDKLA.xml"
DEFAULT_OUT = export_tei.ROOT / "data/cache/szd-preflight"
DEFAULT_WWW = export_tei.ROOT.parent / "ZIMLAB/szd"
RDF_ABOUT = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about"


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args], encoding="utf-8"
    ).strip()


def _ingest_ids(doc: etree._Element) -> set[str]:
    pid = doc.findall(f"{T}teiHeader/{T}fileDesc/{T}publicationStmt/{T}idno")
    if [node.text for node in pid if node.get("type") == "PID"] != [PID]:
        raise ValueError(f"Expected one publication PID {PID}")
    if doc.xpath(
        "//*[local-name()='bibl' and @type='printEntry']"
        " | //*[local-name()='relation' and @name='samePublicationAs']"
    ):
        raise ValueError("The staging TEI includes local print witnesses")
    paths = f"{T}text/{T}body/{T}listBibl/{T}biblStruct"
    ids = [el.get(XML_ID) for el in doc.findall(paths)]
    if not ids or None in ids or len(ids) != len(set(ids)):
        raise ValueError("Invalid publication identifier inventory")
    return set(ids)


def _rdf_ids(path: Path, *, probe_credit: bool = False) -> set[str]:
    root = etree.parse(str(path), parser=etree.XMLParser(no_network=True))
    resources = root.xpath("//*[local-name()='Manifestation']")
    ids = []
    for item in resources:
        uri = item.get(RDF_ABOUT, "")
        prefix, sep, suffix = uri.partition("#")
        if sep and prefix.endswith("/" + PID) and suffix:
            ids.append(suffix)
    if len(ids) != len(resources) or len(ids) != len(set(ids)):
        raise ValueError("RDF manifestations have missing or duplicate Klawiter IDs")
    if probe_credit:
        credits = root.xpath(
            "//*[local-name()='Manifestation' and "
            "substring-after(@rdf:about, '#')='SZDKLA.5746.1']"
            "/*[local-name()='translator']/*[local-name()='name']/text()",
            namespaces={"rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#"},
        )
        if credits != ["the Editorial Juventud"]:
            raise ValueError("RDF omits the organizational translator in entry 5746")
    return set(ids)


def _render_probe(path: Path, locale: str) -> dict:
    doc = html.parse(str(path))
    entries = doc.xpath(f"//*[@id='{PAGE_ID}']")
    if doc.xpath("/html/@lang") != [locale] or len(entries) != 1:
        raise ValueError(f"Rendered page failed the {locale} entry-212 probe")
    if "Studii" not in entries[0].text_content():
        raise ValueError(f"Rendered page omits the title in {locale}")
    return {"sha256": _digest(path.read_bytes()), "publication": PAGE_ID}


def _check_szd(szd: Path, raw: bytes, *, include_person_index: bool = False) -> dict:
    source = szd / "scripts/check_data.py"
    spec = importlib.util.spec_from_file_location("szd_preflight_check_data", source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    files = {HOLDING: raw}
    if include_person_index:
        index = "data/Index/Person/SZDPER.xml"
        files[index] = (szd / index).read_bytes()
    report = module.check(files)
    if findings := report.unexpected():
        summary = Counter(item.check for item in findings)
        raise ValueError(f"SZD data gate rejected the candidate: {dict(summary)}")
    return {
        "checkerSha256": _digest(source.read_bytes()),
        "findings": dict(Counter(item.check for item in report.findings)),
    }


def prepare(out: Path, szd: Path, www: Path) -> Path:
    for source in (
        szd / "scripts/check_data.py",
        szd / "local-test-build/build-full.mjs",
        szd / "local-test-build/build-rdf.mjs",
        www / "szd-klawiter.xsl",
        www / "szd-TORDF.xsl",
    ):
        if not source.is_file():
            raise FileNotFoundError(f"Required SZD input is missing: {source}")
    # The harness renders working files. Compare tracked inputs before and after.
    revisions = {}
    for root in (szd, www):
        if _git(root, "status", "--porcelain", "--untracked-files=no"):
            raise ValueError(f"SZD checkout has uncommitted tracked changes: {root}")
        revisions[root] = _git(root, "rev-parse", "HEAD")

    data = export_tei.load_dataset()
    records = {row["sourcePageId"]: row for row in export_tei.exported_pages(data)}
    raw = export_tei.serialize(export_tei.build())
    checked = check_export(
        raw,
        records,
        profile=_profile(),
        meta=data["_meta"],
    )
    failures = [c["id"] for c in checked.checks if c["status"] != "pass"]
    if failures or checked.doc is None:
        raise ValueError(f"TEI acceptance checks failed: {', '.join(failures)}")
    ids = _ingest_ids(checked.doc)
    checker = _check_szd(szd, raw)
    print(
        f"OK TEI profile, source checks, PID and SZD data gate ({len(ids)} publications)",
        flush=True,
    )
    tei_all = _schema_check(
        "tei-all",
        "Full TEI validation",
        "Pinned TEI P5 4.12.0",
        _tei_all(),
        checked.doc,
    )
    if tei_all["status"] != "pass":
        raise ValueError(f"Pinned TEI P5 schema rejected the candidate: {tei_all}")
    print("OK full TEI P5 schema", flush=True)

    out.mkdir(parents=True, exist_ok=True)
    run = Path(mkdtemp(prefix="szdkla-", dir=out))
    source = run / "SZDKLA.xml"
    source.write_bytes(raw)
    env = os.environ | {
        "SZD_WWW": str(www),
        "SZD_DATA_ROOT": str(szd),
        "SZD_TEST_BUILD_DIR": str(run / "html"),
        "SZD_RDF_BUILD_DIR": str(run / "rdf"),
    }
    results = {}
    for locale in ("de", "en"):
        subprocess.run(
            [
                "node",
                "local-test-build/build-full.mjs",
                "szd-klawiter",
                str(source),
                locale,
                MODE,
            ],
            cwd=szd,
            env=env,
            check=True,
        )
        suffix = ".en" if locale == "en" else ""
        page = run / "html" / f"szd-klawiter.{MODE}{suffix}.html"
        results[locale] = _render_probe(page, locale)
    subprocess.run(
        ["node", "local-test-build/build-rdf.mjs", "--label", "preflight", str(source)],
        cwd=szd,
        env=env,
        check=True,
    )
    rdf = run / "rdf/preflight/SZDKLA.rdf.xml"
    rdf_ids = _rdf_ids(rdf, probe_credit=True)
    if rdf_ids != ids:
        raise ValueError(
            f"RDF/TEI inventory differs: missing={len(ids - rdf_ids)}, extra={len(rdf_ids - ids)}"
        )

    for root, revision in revisions.items():
        if _git(root, "rev-parse", "HEAD") != revision or _git(
            root, "status", "--porcelain", "--untracked-files=no"
        ):
            raise ValueError(f"SZD checkout changed during the preflight: {root}")
    package = run / "ingest" / "SZDKLA.xml"
    package.parent.mkdir()
    source.replace(package)
    report = {
        "state": "local-preflight",
        "pid": PID,
        "package": {"path": "ingest/SZDKLA.xml", "sha256": _digest(raw)},
        "wikiPages": len(records),
        "publications": len(ids),
        "teiChecks": [c["id"] for c in checked.checks] + ["tei-all"],
        "szdCheck": checker,
        "renderMode": MODE,
        "rendered": results,
        "rdf": {"manifestations": len(rdf_ids), "sha256": _digest(rdf.read_bytes())},
        "presentationCommit": revisions[www],
        "szdDataCommit": revisions[szd],
    }
    result = run / "preflight.json"
    result.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("--out", type=Path, default=DEFAULT_OUT)
    cli.add_argument("--szd", type=Path, default=SZD_SPLIT)
    cli.add_argument("--www", type=Path, default=DEFAULT_WWW)
    args = cli.parse_args()
    try:
        result = prepare(args.out.resolve(), args.szd.resolve(), args.www.resolve())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"FEHLER {exc}", file=sys.stderr)
        return 1
    print(f"OK {result}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
