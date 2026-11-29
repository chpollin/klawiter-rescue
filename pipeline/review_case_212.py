"""Serve the local entry-212 review and project its SQLite decision journal.

This pilot leaves the production print log alone. Each transaction binds a
decision to the base graph and its current journal revision before generating
and validating JSON-LD and TEI. Run with the optional print dependency group.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from curation_case_212 import (
    EDITORIAL_PLAN,
    METHODS,
    OUT,
    PDF,
    REVIEW_CODES,
    REVIEW_STATES,
    ROOT,
    _sha,
    _text_sha,
    project_tei,
    validate_graph,
)
from lxml import etree
from pydantic import BaseModel, ConfigDict, Field, ValidationError

ASSETS = Path(__file__).with_name("curation_viewer")
BASE_GRAPH = OUT / "entry-212.jsonld"
PAGE_IMAGES = (147, 564)
ACTIONS = {
    "field": {"confirm": "confirmed", "correct": "confirmed", "open": "contested"},
    "identity": {"confirm": "confirmed", "reject": "rejected", "open": "contested"},
}


class Conflict(ValueError):
    """The client needs the current base or journal revision."""


class DecisionIn(BaseModel):
    """The browser submits a decision, with no authority over its timestamp or state."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    base: str = Field(pattern=r"^[a-f0-9]{64}$")
    revision: int = Field(ge=0)
    target: str = Field(min_length=1, max_length=100)
    reviewer: str = Field(min_length=1, max_length=100)
    action: str = Field(min_length=1, max_length=20)
    value: str = Field(default="", max_length=500)
    reason: str = Field(default="", max_length=1000)


def _reviewable(graph: dict) -> dict[str, dict]:
    return {
        node["@id"]: node
        for node in graph["@graph"]
        if node.get("@type") == "case:IdentityClaim"
        or "rdf:Statement" in node.get("@type", [])
    }


def _project_graph(base: bytes, decisions: list[dict]) -> dict:
    graph = json.loads(base)
    targets = _reviewable(graph)
    originals, reviewers = set(), set()
    for decision in decisions:
        target = targets[decision["target"]]
        ref = f"case:review-{decision['revision']}"
        reviewer = "case:editor-" + _text_sha(decision["reviewer"])[:16]
        if reviewer not in reviewers:
            graph["@graph"].append(
                {
                    "@id": reviewer,
                    "@type": "prov:Person",
                    "name": decision["reviewer"],
                }
            )
            reviewers.add(reviewer)
        graph["@graph"].append(
            {
                "@id": ref,
                "@type": ["case:ReviewDecision", "prov:Activity"],
                "prov:wasAssociatedWith": {"@id": reviewer},
                "prov:endedAtTime": {"@value": decision["at"], "@type": "xsd:dateTime"},
                "reviewTarget": {"@id": decision["target"]},
                "snapshot": decision,
            }
        )
        if decision["action"] == "correct":
            original = target["@id"] + "-original"
            if original not in originals:
                graph["@graph"].append(
                    target | {"@id": original, "@type": "case:OriginalReading"}
                )
                originals.add(original)
            target["rdf:object"] = decision["value"]
            target["extractionMethod"] = METHODS["editor"]
            target["plan"] = {"@id": EDITORIAL_PLAN}
            target["prov:wasRevisionOf"] = {"@id": original}
            target["prov:wasGeneratedBy"] = {"@id": ref}
        target["reviewStatus"] = REVIEW_STATES[decision["status"]]
        target["editorialReview"] = {"@id": ref}
    return graph


def _decision(body: DecisionIn, current: dict, revision: int) -> dict:
    target = _reviewable(current).get(body.target)
    if target is None:
        raise ValueError("Dieses Feld ist in diesem Eintrag nicht vorhanden.")
    kind = "identity" if target.get("@type") == "case:IdentityClaim" else "field"
    states = ACTIONS[kind]
    if body.action not in states:
        raise ValueError("Diese Entscheidung passt nicht zum ausgewählten Feld.")
    previous = (
        REVIEW_CODES[target["reviewStatus"]]
        if kind == "identity"
        else target["rdf:object"]
    )
    status = states[body.action]
    value = status if kind == "identity" else previous
    if body.action == "correct":
        if not body.value or not body.reason:
            raise ValueError("Für eine Korrektur sind Wert und Begründung nötig.")
        value = body.value
        if isinstance(previous, int):
            if not re.fullmatch(r"[0-9]{1,6}", body.value) or int(body.value) < 1:
                raise ValueError("Gib eine positive ganze Zahl ein.")
            value = int(body.value)
    if any(
        ord(char) < 32 and char not in "\n\t\r"
        for char in f"{value}{body.reason}{body.reviewer}"
    ):
        raise ValueError("Die Eingabe enthält ein unzulässiges Steuerzeichen.")
    return {
        "revision": revision,
        "target": body.target,
        "reviewer": body.reviewer,
        "action": body.action,
        "status": status,
        "at": datetime.now(timezone.utc).isoformat(),
        "previous": previous,
        "value": value,
        "reason": body.reason,
    }


class Review:
    """One immutable case and an ordered, transactionally stored decision history."""

    def __init__(self, path: Path, *, read_only: bool = False) -> None:
        self.base = BASE_GRAPH.read_bytes()
        self.digest = _sha(BASE_GRAPH)
        self.path = path
        self.read_only = read_only
        if not read_only:
            with closing(self.connect()) as db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS decisions (seq INTEGER PRIMARY KEY, base TEXT NOT NULL, payload TEXT NOT NULL)"
                )
                db.commit()
        if next(
            n["sha256"]
            for n in json.loads(self.base)["@graph"]
            if n["@id"] == "case:addendum-ii-pdf"
        ) != _sha(PDF):
            raise ValueError("The local PDF no longer matches the case graph")
        self.state()

    def connect(self) -> sqlite3.Connection:
        if self.read_only:
            return sqlite3.connect(
                self.path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5
            )
        return sqlite3.connect(self.path, timeout=5)

    def history(self, db: sqlite3.Connection) -> list[dict]:
        result = []
        for base, payload in db.execute(
            "SELECT base, payload FROM decisions ORDER BY seq"
        ):
            if base != self.digest:
                raise Conflict(
                    "Der Ausgangsgraph hat sich geändert. Das Prüfprotokoll gehört zur früheren Fassung."
                )
            result.append(json.loads(payload))
        return result

    def state(self) -> dict:
        with closing(self.connect()) as db:
            decisions = self.history(db)
        return {
            "base": self.digest,
            "revision": len(decisions),
            "graph": _project_graph(self.base, decisions),
        }

    def save(self, body: DecisionIn) -> dict:
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            decisions = self.history(db)
            if body.base != self.digest or body.revision != len(decisions):
                raise Conflict("Der Prüfstand hat sich geändert. Lade die Seite neu.")
            current = _project_graph(self.base, decisions)
            decision = _decision(body, current, len(decisions) + 1)
            updated = _project_graph(self.base, [*decisions, decision])
            _validate(updated)
            db.execute(
                "INSERT INTO decisions (seq, base, payload) VALUES (?, ?, ?)",
                (
                    decision["revision"],
                    self.digest,
                    json.dumps(decision, ensure_ascii=False),
                ),
            )
            db.commit()
        return {"base": self.digest, "revision": decision["revision"], "graph": updated}


def _validate(graph: dict) -> None:
    validate_graph(graph)
    doc = etree.fromstring(project_tei(graph))
    for path in (
        ROOT / "docs/schema/klawiter-tei.rng",
        ROOT / "data/cache/tei_all-4.12.0.rng",
    ):
        etree.RelaxNG(etree.parse(str(path))).assertValid(doc)


def _viewer_state(state: dict) -> dict:
    """Keep UI labels independent of the RDF fields served by the export."""
    graph = state["graph"]
    nodes = [
        node | {"status": REVIEW_CODES[node["reviewStatus"]]}
        if node.get("reviewStatus") in REVIEW_CODES
        else node
        for node in graph["@graph"]
    ]
    return state | {"graph": graph | {"@graph": nodes}}


def _pdf_images() -> dict[str, bytes]:
    import pypdfium2

    output = {}
    with pypdfium2.PdfDocument(PDF) as doc:
        for number in PAGE_IMAGES:
            page = doc[number - 1]
            bitmap = page.render(scale=1.5)
            with bitmap.to_pil() as image, io.BytesIO() as data:
                image.save(data, format="PNG")
                output[f"/pdf/{number}.png"] = data.getvalue()
            bitmap.close()
            page.close()
    return output


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, review: Review, images: dict[str, bytes], **kwargs):
        self.review, self.images = review, images
        super().__init__(*args, **kwargs)

    def _local(self, write: bool = False) -> bool:
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (
            origin in {f"http://{host}" for host in hosts}
            or (origin is None and not write)
        )

    def _send(self, status: int, kind: str, body: bytes, download: str = "") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        )
        if download:
            self.send_header(
                "Content-Disposition", f'attachment; filename="{download}"'
            )
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: dict) -> None:
        self._send(
            status,
            "application/json; charset=utf-8",
            json.dumps(value, ensure_ascii=False).encode(),
        )

    def do_GET(self) -> None:
        if not self._local():
            self._json(403, {"error": "Nur lokale Aufrufe sind zugelassen."})
            return
        files = {
            "/": (ASSETS / "index.html", "text/html"),
            "/app.js": (ASSETS / "app.js", "text/javascript"),
            "/styles.css": (ASSETS / "styles.css", "text/css"),
            "/tokens.css": (ROOT / "docs/css/tokens.css", "text/css"),
        }
        try:
            if self.path in files:
                path, kind = files[self.path]
                self._send(200, kind + "; charset=utf-8", path.read_bytes())
            elif self.path in self.images:
                self._send(200, "image/png", self.images[self.path])
            elif self.path == "/wiki/212.txt":
                revision = next(
                    node
                    for node in json.loads(self.review.base)["@graph"]
                    if node["@id"] == "case:wiki-revision-4392"
                )
                self._send(200, "text/plain; charset=utf-8", revision["text"].encode())
            elif self.path == "/api/state":
                self._json(200, _viewer_state(self.review.state()))
            elif urlsplit(self.path).path in {
                "/export/entry-212.jsonld",
                "/export/entry-212.xml",
            }:
                url = urlsplit(self.path)
                state = self.review.state()
                exact = {"revision": [str(state["revision"])]}
                if parse_qs(url.query) != exact:
                    self._json(
                        409,
                        {
                            "error": "Der Prüfstand hat sich geändert. Lade die Seite neu."
                        },
                    )
                    return
                if url.path.endswith(".xml"):
                    self._send(
                        200,
                        "application/tei+xml",
                        project_tei(state["graph"]),
                        "entry-212.xml",
                    )
                else:
                    content = json.dumps(
                        state["graph"], ensure_ascii=False, indent=2
                    ).encode()
                    self._send(200, "application/ld+json", content, "entry-212.jsonld")
            else:
                self._json(404, {"error": "Diese Ansicht gibt es nicht."})
        except (OSError, ValueError, sqlite3.Error):
            self._json(
                503, {"error": "Der lokale Prüfstand konnte nicht gelesen werden."}
            )

    def do_POST(self) -> None:
        if self.path != "/api/decisions":
            self._json(404, {"error": "Diese Aktion gibt es nicht."})
            return
        if not self._local(write=True):
            self._json(403, {"error": "Nur lokale Entscheidungen sind zugelassen."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if (
                not 0 < length <= 16384
                or self.headers.get_content_type() != "application/json"
            ):
                raise ValueError("Ein gültiger JSON-Entscheid fehlt.")
            body = DecisionIn.model_validate_json(self.rfile.read(length))
            self._json(201, _viewer_state(self.review.save(body)))
        except Conflict as error:
            self._json(409, {"error": str(error)})
        except ValidationError:
            self._json(400, {"error": "Die Entscheidung ist unvollständig."})
        except ValueError as error:
            self._json(400, {"error": str(error)})
        except (sqlite3.Error, etree.LxmlError):
            self._json(
                422,
                {
                    "error": "Die Entscheidung konnte nicht validiert und gespeichert werden."
                },
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", default=8794, type=int)
    parser.add_argument("--decisions", type=Path, default=OUT / "review.sqlite3")
    args = parser.parse_args()
    review = Review(args.decisions)
    handler = partial(Handler, review=review, images=_pdf_images())
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
