"""The blind check of labels: the saved answers are well formed, and agreement means what we say."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "report" / "hand_check"))
from compare import CHOICES, MARKED, UNSURE, answers, judge
from last_picture import QUOTES, named


@pytest.mark.parametrize(("name", "count"), [("synthetic", 29), ("real", 10)])
def test_answers_are_complete(name, count):
    rows = answers(name)
    assert len(rows) == len({r[1] for r in rows}) == count
    assert all(r[2] in set().union(*CHOICES.values()) and r[3] for r in rows)
    assert "syn_dev_11_q019" not in {r[1] for r in rows}  # its answer had been seen


def test_agreement():
    pair, seen = {"type": "same_object"}, {"type": "last_seen", "box_a": {"frame_id": "f7"}}
    assert judge("same", pair, {"supported": True, "truth": "same"}) == (True, True)
    assert judge("same", pair, {"supported": True, "truth": "different"}) == (True, False)
    assert judge("same", pair, {"supported": False, "truth": "same"}) == (False, None)
    assert judge(UNSURE, pair, {"supported": False, "truth": "same"}) == (True, None)
    assert judge(UNSURE, pair, {"supported": True, "truth": "same"}) == (False, None)
    assert judge(MARKED, seen, {"supported": True, "truth": {"frame_id": "f7"}}) == (True, True)
    assert judge(MARKED, seen, {"supported": True, "truth": {"frame_id": "f8"}}) == (True, False)


def test_quoted_last_pictures_stand_in_the_saved_answers():
    sure = {r[1] for r in answers("synthetic") if r[2] == MARKED}
    assert set(QUOTES) == set(named()) == sure  # named() fails if a quote is not in the reason
