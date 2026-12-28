"""The box handling of the detector test (report/detector.py), on boxes small enough to check."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))

from detector import matched, nested, one_per_thing

CABINET, DRAWER, CHAIR = [0, 0, 100, 100], [10, 10, 40, 40], [90, 0, 200, 100]


def test_a_part_goes_if_the_whole_is_surer_and_the_other_way_round():
    assert one_per_thing([CABINET, DRAWER, CHAIR], []) == [CABINET, CHAIR]
    assert one_per_thing([DRAWER, CABINET, CHAIR], []) == [DRAWER, CHAIR]


def test_an_asked_box_counts_as_the_surest():
    assert one_per_thing([CABINET, CHAIR], [DRAWER]) == [CHAIR]
    assert one_per_thing([], [DRAWER]) == []


def test_boxes_inside_another_are_counted():
    assert nested([CABINET, DRAWER, CHAIR]) == 1
    assert nested([CABINET, CABINET]) == 2
    assert nested([]) == 0


def test_each_object_gets_the_box_that_overlaps_it_best_and_only_one():
    close, closer = [0, 0, 100, 80], [0, 0, 100, 98]
    assert matched([close, closer, CHAIR], [("o1", CABINET)]) == [None, "o1", None]
    assert matched([DRAWER], [("o1", CABINET)]) == [None]
    assert matched([CABINET], []) == [None]
