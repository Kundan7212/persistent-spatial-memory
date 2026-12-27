"""Bonus B1: finding look-alike pairs across a gap, and counting swaps, by hand."""

import math

import pytest

from psm.eval.exchange import find_pairs, links, rates
from psm.eval.truth import Placement, RoomTruth, TrueObject


def thing(look, *places):
    return TrueObject(
        "bin", look, [Placement(a, b, [x, 0.0, 0.0], [[x, 0, 0]]) for a, b, x in places]
    )


def room(boxes):
    objects = {
        "a": thing("same", (0, 4, 0.0), (5, 200, 2.0)),  # moves between t=4 and t=5
        "b": thing("same", (0, 200, 1.0)),
        "c": thing("other", (0, 200, 3.0)),
    }
    return RoomTruth("r", "synthetic", 1.0, 1.0, False, objects, boxes)


def test_pairs_need_both_bins_on_both_sides_of_the_gap():
    times = {f"f{i}": (float(i), 0) for i in range(8)} | {"g0": (100.0, 1), "g1": (101.0, 1)}
    boxes = {
        "f0": {"1": "a", "2": "b", "3": "c"},
        "f2": {"4": "a"},
        "f6": {"5": "b", "6": "c"},  # c is seen during no gap of a and b that matters
        "f7": {"7": "a"},
        "g0": {"8": "b"},
        "g1": {"9": "a"},
    }
    found = find_pairs(room(boxes), times, short=True)
    assert [(p.gap, p.moved) for p, _ in found] == [("short", True), ("long", False)]
    short, long = (q for _, q in found)
    assert [q["box_a"]["frame_id"] for q in short] == ["f2", "f2", "f0", "f0"]
    assert [q["box_b"]["frame_id"] for q in short] == ["f7", "f6", "f7", "f6"]
    assert {q["t"] for q in short} == {7.0} and {q["t"] for q in long} == {101.0}
    assert [p.gap for p, _ in find_pairs(room(boxes), times, short=False)] == ["long"]
    del boxes["g0"]  # b is never seen again, so there is no long pair
    assert [p.gap for p, _ in find_pairs(room(boxes), times, short=True)] == ["short"]


S, D = "same", "different"


def said(*items):
    """Each: (guess, confidence), and False when it was not given as an answer."""
    return [
        {"guess": g, "confidence": c, "value": "unknown" if no or g is None else g}
        for g, c, *no in items
    ]


NONE = links(said(*[(None, 0.0)] * 4))


def test_links_swaps_and_half_swaps():
    good = links(said((S, 0.9), (D, 0.8), (D, 0.9), (S, 0.7)))
    assert (good.wrong, good.answered, good.answered_wrong) == (0, True, 0)
    assert good.confidence == pytest.approx(min(0.9 - 0.2, 0.7 - 0.1))
    swap = links(said((D, 0.9), (S, 0.8), (S, 0.9), (D, 0.7)))
    assert (swap.wrong, swap.answered_wrong) == (2, 2)
    # Both old bins are linked to the first new one: half a swap. The second is only a guess.
    half = links(said((S, 0.9), (D, 0.9), (S, 0.6, "guess"), (D, 0.9)))
    assert (half.wrong, half.answered) == (1, False)
    assert NONE.confidence == 0.0


def test_rates_use_the_most_confident_pairs_and_say_when_out_of_reach():
    ok = links(said((S, 0.9), (D, 0.9), (D, 0.9), (S, 0.9)))
    bad = links(said((D, 0.6), (S, 0.6), (S, 0.6), (D, 0.6)))
    assert rates([ok, bad], 0.5) == (0.0, 0.0)
    assert rates([ok, bad], 1.0) == (0.5, 0.0)
    assert math.isnan(rates([ok, NONE], 0.8)[0])
