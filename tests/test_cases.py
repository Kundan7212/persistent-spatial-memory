"""The rules that pick cases to explain."""

from dataclasses import replace

import pytest

from psm.eval.cases import disagreements, failures
from psm.eval.score import Row

BASE = Row("q0", "r", "same_object", True, True, True, 0.9, True, False)


def row(i, **changes):
    return replace(BASE, query_id=f"q{i}", **changes)


def test_disagreements_are_sorted_by_id_and_split_by_who_is_right():
    ours = [
        row(3),
        row(1, answered=False, supported=False),  # "unknown" when nobody can know: right
        row(2, correct=False),
        row(4),
        row(5, answered=False),  # needless "unknown": wrong
    ]
    mine = {"q1": "unknown", "q2": "same", "q3": "same", "q4": "same", "q5": "unknown"}
    theirs = {"q1": "same", "q2": "different", "q3": "unknown", "q4": "same", "q5": "same"}
    a, b = ({k: {"value": v} for k, v in x.items()} for x in (mine, theirs))
    found = disagreements(ours, ours, a, b)
    assert [r.query_id for r in found["ours right"]] == ["q1", "q3"]  # q4 is no disagreement
    assert [r.query_id for r in found["ours wrong"]] == ["q2", "q5"]
    with pytest.raises(ValueError, match="same queries"):
        disagreements(ours, ours[1:], a, b)


def test_failures_are_sorted_by_confidence_and_listed_once():
    rows = [
        row(1, correct=False, confidence=0.7, supported=False),
        row(2, correct=False, confidence=0.9),
        row(3, type="left_right", correct=False, supported=False, stale=True),
        row(4, type="last_seen", correct=False, supported=False),
        row(5, answered=False, confidence=0.4),
        row(6, answered=False, supported=False),  # not a failure
        row(7),  # not a failure
        row(8, correct=False),
    ]
    said = {f"q{i}": {"value": "same"} for i in range(1, 8)} | {"q8": {"value": "different"}}
    found = {k: [r.query_id for r in v] for k, v in failures(rows, said).items()}
    assert found == {
        "identity swap": ["q2", "q1"],
        "stale location": ["q3"],
        "wrong answer to an unanswerable question": ["q4"],
        "needless unknown": ["q5"],
        "other wrong answer": ["q8"],
    }
