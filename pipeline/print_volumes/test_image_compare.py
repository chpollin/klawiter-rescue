"""Checks for the local print boundary comparison."""

from image_compare import compare


def _mark(y: int, prefix: str) -> dict:
    return {"y": y, "prefix": prefix, "uncertain": False}


def test_printed_prefix_matches_with_optional_catalogue_number() -> None:
    image = _mark(97, "Einstein, Albert")
    pipeline = _mark(95, "62 Einstein, Albert")
    result = compare([image], [pipeline])
    assert result["matches"] == [[image, pipeline]]
    assert not result["left_only"]
    assert not result["right_only"]


def test_two_possible_starts_remain_ambiguous() -> None:
    image = _mark(100, "Volume one")
    candidates = [_mark(92, "50 Volume one"), _mark(108, "51 Volume one")]
    result = compare([image], candidates)
    assert not result["matches"]
    assert result["left_only"] == [image]
    assert result["right_only"] == candidates
    assert len(result["ambiguous_pairs"]) == 2


def test_identical_prefixes_across_a_large_vertical_gap_stay_unmatched() -> None:
    result = compare([_mark(100, "Volume one")], [_mark(350, "Volume one")])
    assert not result["matches"]
    assert len(result["left_only"]) == len(result["right_only"]) == 1
