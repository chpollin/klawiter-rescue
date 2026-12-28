"""The comparison must find the defects known from reading, and only those."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import gold_standard as gs


def _data(**fields):
    return {"id": "SZDKLA.0.1", **{f: [] for f in gs.FIELDS}, **fields}


def test_known_defects_of_the_1943_translation():
    # SZDKLA.4486.1 takes its edition statement from a later American reprint.
    assert gs.judge("edition", [], ["3rd edition"]) == "extra"
    # SZDKLA.884.1 lacks the translator, SZDKLA.844.1 all but the first.
    assert (
        gs.judge("translator", ["F[rederik] W[ilhelm] van Heerikhuizen"], [])
        == "missing"
    )
    assert gs.judge(
        "translator", ["Changshan Shu", "Longsheng Sun"], ["Changshan Shu"]
    ) == ("incomplete")


def test_spelling_and_splitting_are_no_defects():
    names = ["Benjamin W. Huebsch", "Helmut Ripperger"]
    assert (
        gs.judge("translator", names, ["Benjamin W. Huebsch and Helmut Ripperger"])
        == "same"
    )
    assert gs.judge("place", ["Wien", "Leipzig"], ["Wien/Leipzig"]) == "same"
    assert gs.judge("place", ["Tiranë [Tirana]"], ["Tiranë"]) == "same"
    assert gs.judge("pages", ["394/(7)p."], ["394/(7)p"]) == "same"
    assert gs.judge("year", ["1942"], ["1943"]) == "different"


def test_records_pair_by_year_before_position():
    left = [
        _data(year=["1948"], publisher=["A"]),
        _data(year=["1990"], publisher=["B"]),
    ]
    right = [_data(year=["1990"], publisher=["B"])]
    pairs, rest, surplus = gs.pair(left, right)
    assert pairs == [(left[1], right[0])] and rest == [left[0]] and surplus == []


def test_a_value_must_stand_in_the_cited_line():
    page = {"title": "T", "categories": [], "text": "[1942]: Verlag, Wien\n\n493p."}
    item = {
        "kind": "record",
        "year": ["1942", 1],
        "place": [["Graz", 1]],
        "pages": ["493p.", 3],
    }
    assert gs.unsupported(page, {"items": [item]}) == ["1.place: 'Graz' not in 1"]


def test_wilson_interval_stays_open_at_zero_errors():
    low, high = gs.wilson(0, 150)
    assert low == 0.0 and 0.02 < high < 0.03


def test_the_layer_comparison_reports_what_only_one_side_has(tmp_path):
    publication = {
        "id": "klawiter:publication/7-1960-a",
        "title": "Souvenirs",
        "yearRaw": "1960",
        "places": ["Paris"],
        "container": {"title": "Revue", "issue": "13:3", "pages": "141-148"},
    }
    (tmp_path / "7.json").write_text(json.dumps({"publications": [publication]}))
    item = {"kind": "record", "title": ["Souvenirs", 1], "year": ["1960", 1]}
    item |= {"in": ["Revue", 1], "issue": ["13:3", 1], "range": ["141-149", 1]}
    other = {"kind": "record", "title": ["Freud", 2], "year": ["1961", 2]}
    a, b = ({"7": {"items": items}} for items in ([item, other], [item, other]))
    found = gs.compare_layer(["7"], a, b, tmp_path)
    assert found["counts"] == {"readA": 2, "readB": 2, "pairedA": 1, "pairedB": 1} | {
        "data": 1
    }
    assert found["fields"]["issue"] == {"same": 1}
    assert found["fields"]["range"] == {"different": 1}
    assert [c["reader"] for c in found["cases"] if "notInData" in c] == ["A", "B"]


def _invented(tmp_path):
    """A TEI with two pages, a sample that seals the second, and its readings."""
    names = {"1": ("Offen", "1950"), "2": ("Versiegelt", "1960")}
    records = "".join(
        f'<biblStruct xml:id="SZDKLA.{k}.1"><monogr><title>{t}</title><imprint>'
        f"<date>{y}</date></imprint></monogr></biblStruct>"
        for k, (t, y) in names.items()
    )
    sources = "".join(
        f'<bibl xml:id="src-wiki-{k}"><title>{t}</title><quote>{t}, {y}</quote></bibl>'
        for k, (t, y) in names.items()
    )
    links = "".join(
        f'<relation name="describes" active="#src-wiki-{k}" passive="#SZDKLA.{k}.1"/>'
        for k in names
    )
    tei = tmp_path / "later.xml"
    tei.write_text(
        '<TEI xmlns="http://www.tei-c.org/ns/1.0"><standOff>'
        f'<listBibl type="sources">{sources}</listBibl>'
        f"<listBibl>{records}</listBibl><listRelation>{links}</listRelation>"
        "</standOff></TEI>",
        encoding="utf-8",
    )
    sample = {
        "teiSha256": "an earlier export",
        "frame": {"secondary-titles-and-events": 2},
        "random": [{"page": "1", "stratum": "secondary-titles-and-events"}],
        "hard": [],
        "sealed": [{"page": "2", "stratum": "secondary-titles-and-events"}],
    }
    (tmp_path / "sample.json").write_text(json.dumps(sample), encoding="utf-8")
    items = [
        {"page": k, "items": [{"kind": "record", "title": [t, 1], "year": [y, 1]}]}
        for k, (t, y) in names.items()
    ]
    (tmp_path / "reading.json").write_text(json.dumps(items), encoding="utf-8")
    return tei


def _run(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["gold_standard.py", *map(str, arguments)])
    gs.main()


def test_the_sealed_part_is_measured_on_a_later_export(tmp_path, monkeypatch):
    tei, sample = _invented(tmp_path), tmp_path / "sample.json"
    reading, report = tmp_path / "reading.json", tmp_path / "report.json"
    with pytest.raises(SystemExit, match="not the export"):
        _run(monkeypatch, "packets", tei, sample, tmp_path / "p", "--sealed")
    _run(
        monkeypatch,
        *("packets", tei, sample, tmp_path / "p", "--sealed", "--later-export"),
    )
    packet = (tmp_path / "p" / "packet-01.txt").read_text("utf-8")
    assert "PAGE 2" in packet and "PAGE 1" not in packet
    _run(
        monkeypatch,
        *("compare", tei, sample, reading, reading, report),
        *("--sealed", "--later-export"),
    )
    found = json.loads(report.read_text("utf-8"))
    assert [p["page"] for p in found["pages"]] == ["2"]
    assert found["teiSha256"] == gs._digest(tei)
    assert found["summary"]["sealed/year"] == {"same": 1}
    (tmp_path / "none.json").write_text("[]")
    _run(
        monkeypatch,
        *("rates", sample, report, tmp_path / "none.json", tmp_path / "r.json"),
        "--sealed",
    )
    rated = json.loads((tmp_path / "r.json").read_text("utf-8"))
    assert rated["fields"]["sealed/title"]["correct"] == 1
    assert "random/title" not in rated["fields"]


def test_the_open_parts_never_print_a_sealed_page(tmp_path, monkeypatch):
    tei = _invented(tmp_path)
    _run(
        monkeypatch,
        *("packets", tei, tmp_path / "sample.json", tmp_path / "p", "--later-export"),
    )
    assert "PAGE 2" not in (tmp_path / "p" / "packet-01.txt").read_text("utf-8")


def test_an_error_put_in_on_purpose_comes_up(tmp_path):
    pages = gs.load(_invented(tmp_path))
    reading = gs.read_reading(tmp_path / "reading.json")
    assert gs._surfaced(pages["1"], reading["1"], reading["1"]) == set()
    wrong = {**pages["1"]["records"][0], "year": ["1960"]}
    page = {**pages["1"], "records": [wrong]}
    assert gs._surfaced(page, reading["1"], reading["1"]) == {("SZDKLA.1.1", "year")}
    empty = {**pages["1"], "records": []}
    assert gs._surfaced(empty, reading["1"], reading["1"])


def test_a_new_draw_leaves_out_every_page_of_an_earlier_sample():
    used = gs.used_pages(gs.ROOT)
    samples = sorted((gs.ROOT / "snapshots").glob("*/sample.json"))
    assert samples
    for path in samples:
        sample = json.loads(path.read_text("utf-8"))
        drawn = {
            row["page"] for part in ("random", "hard", "sealed") for row in sample[part]
        }
        assert drawn and drawn <= used


def test_an_unknown_verdict_stops_the_rates():
    with pytest.raises(SystemExit, match="unknown verdicts"):
        gs.rates({}, {}, {("SZDKLA.1.1", "title"): "right"})
