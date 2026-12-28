"""The comparison must find the defects known from reading, and only those."""

import json
import sys
from pathlib import Path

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
