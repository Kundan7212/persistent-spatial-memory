"""Whether an object is at the reported place: the table behind "remembered or current"."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
from places import there_now, weakest

from psm.eval.truth import Placement, RoomTruth, TrueObject


@pytest.fixture
def truth():
    def stood(t0, t1, x):
        return Placement(t0, t1, [x, 0.0, 0.0], [[x - 0.2, -0.2, 0.0], [x + 0.2, 0.2, 0.4]])

    bin_ = TrueObject("bin", "g1", [stood(0, 10, 1.0), stood(11, 20, 3.0)], unknown=[[30, 40]])
    return RoomTruth("r", "synthetic", 3, 3, False, {"o1": bin_}, {"f": {"b": "o1"}})


@pytest.mark.parametrize(
    ("x", "t", "expected"),
    [
        (1.0, 5, "there"),
        (1.24, 5, "there"),  # 4 cm outside the box
        (1.26, 5, "elsewhere or gone"),  # 6 cm outside
        (1.0, 15, "elsewhere or gone"),  # right once, but it has moved since
        (3.0, 15, "there"),
        (3.0, 25, "elsewhere or gone"),  # removed
        (3.0, 35, "not recorded"),
    ],
)
def test_the_reported_place_is_judged_at_the_time_of_the_question(truth, x, t, expected):
    question = {"box_a": {"frame_id": "f", "box_id": "b"}, "t": t}
    answer = {"guess": {"position": [x, 0.0, 0.2]}}
    assert there_now(truth, answer, question, 0.05) == expected


def test_a_pair_takes_the_weaker_state():
    assert weakest({"location_status": {"a": "observed_now", "b": "refuted"}}) == "refuted"
    assert weakest({"location_status": {"a": "observed_now", "b": "remembered"}}) == "remembered"
    assert weakest({"location_status": {}}) is None
