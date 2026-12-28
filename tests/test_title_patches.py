"""Exercise a trial decision on the displayed Wiki text, outside the release store."""

import json
from copy import deepcopy
from pathlib import Path

import acceptance
import export_tei
import pytest
from lib.title_patches import apply_title_patches, validate_title_patches

PAGE = 4376
TITLE = "Schack, Amok och andra noveller"


@pytest.fixture
def layers() -> dict:
    pubs = export_tei.load_layer(PAGE)
    # Recreate the pre-release state even after a title has been released.
    for obj in (pubs[0], pubs[0]["provenance"], pubs[0]["valueSpans"]):
        obj.pop("title", None)
    return {PAGE: {"sourcePageId": PAGE, "publications": pubs}}


@pytest.fixture
def patch(layers: dict) -> dict:
    return {
        "pageId": PAGE,
        "publicationId": "klawiter:publication/4376-1943-a",
        "teiId": "SZDKLA.4376.1",
        "field": "title",
        "action": "add",
        "oldValue": None,
        "newValue": TITLE,
        "sourceSha256": layers[PAGE]["publications"][0]["sourceSlice"]["sha256"],
        "source": "human",
        "edited_by": "Editor (SZD)",
        "edited_at": "2026-12-19T13:00:00.000Z",
    }


def _write(path: Path, patch: dict) -> None:
    path.write_text(
        json.dumps({"titlePatchVersion": 1, "patches": [patch]}), encoding="utf-8"
    )


def test_replay_and_export(
    tmp_path: Path, ns0_by_id: dict, layers: dict, patch: dict, frontend_data: dict
) -> None:
    records = [deepcopy(ns0_by_id[PAGE])]
    ids = export_tei.load_edition_ids()
    path = tmp_path / "trial.json"
    _write(path, patch)
    before = deepcopy(layers)
    assert validate_title_patches(path, records, layers, ids) == 1
    assert layers == before
    assert apply_title_patches(records, layers, tmp_path) == 1
    assert records == [ns0_by_id[PAGE]]
    pub = layers[PAGE]["publications"][0]
    assert pub["title"] == TITLE
    assert pub["provenance"]["title"] == "editor"
    assert pub["reviewStatus"] == "proposed"
    (span,) = pub["valueSpans"]["title"]
    assert (
        records[0]["fullBibliographicEntry"][span["textStart"] : span["textEnd"]]
        == TITLE
    )

    def publications(page: int) -> list[dict]:
        return layers[page]["publications"]

    doc = export_tei.render_records(
        records, frontend_data["_meta"], {}, publications, edition_ids=ids
    )
    title = doc.find(".//{*}biblStruct/{*}monogr/{*}title")
    assert title is not None and title.text == TITLE
    assert title.get("resp") == "#app-editor"
    assert title.get("ana") == "#confirmed"
    assert title.get("source")
    assert (
        doc.find(f".//{{*}}application[@{export_tei.XML_ID}='app-editor']") is not None
    )

    def failed(register: dict[str, str]) -> list[str]:
        checked = acceptance.check_export(
            export_tei.serialize(doc),
            {PAGE: records[0]},
            publication_layer=publications,
            edition_ids=register,
            profile=acceptance._profile(),
        )
        return [c["id"] for c in checked.checks if c["status"] == "fail"]

    assert failed(ids) == []
    # An identifier the page no longer delivers would be a dead link.
    assert failed(ids | {"lost": f"SZDKLA.{PAGE}.99"}) == ["edition-id-register"]
    with pytest.raises(ValueError, match="already"):
        apply_title_patches(records, layers, tmp_path)


@pytest.mark.parametrize(
    "change",
    [
        {"newValue": "Månskensgränden"},
        {"newValue": "Amok"},
        {"newValue": " "},
        {"pageId": 212},
        {"teiId": "SZDKLA.212.1"},
        {"sourceSha256": "0" * 64},
        {"edited_by": "main-instance"},
        {"source": "llm-agent"},
        {"edited_at": "2026-12-19"},
        {"action": "replace"},
        {"oldValue": TITLE},
        {"field": "publisher"},
        {},
    ],
)
def test_bad_second_file_keeps_batch_unapplied(
    tmp_path: Path, ns0_by_id: dict, layers: dict, patch: dict, change: dict
) -> None:
    before = deepcopy(layers)
    _write(tmp_path / "a.json", patch)
    _write(tmp_path / "b.json", patch | change)
    with pytest.raises(ValueError):
        apply_title_patches([ns0_by_id[PAGE]], layers, tmp_path)
    assert layers == before
    if change:
        with pytest.raises(ValueError):
            validate_title_patches(
                tmp_path / "b.json",
                [ns0_by_id[PAGE]],
                layers,
                export_tei.load_edition_ids(),
            )
