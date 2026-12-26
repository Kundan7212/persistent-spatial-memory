"""Every expected number here was worked out by hand."""

import itertools

import pytest

from psm.eval.score import Row, accuracy_at, aurc, bootstrap, calibration, judge, metrics


def row(
    conf, correct, answered=True, supported=True, guess=True, room="r", kind="same_object", **kw
):
    return Row("q", room, kind, answered, guess, correct, conf, supported, False, **kw)


def test_accuracy_at_80_percent_takes_the_most_confident():
    rows = [row(0.9, True), row(0.8, True), row(0.7, False), row(0.6, True), row(0.5, False)]
    assert accuracy_at(rows, 0.8) == pytest.approx(3 / 4)


def test_ties_at_the_cut_are_averaged_so_order_cannot_matter():
    rows = [row(0.9, True), row(0.5, True), row(0.5, False), row(0.5, False), row(0.5, False)]
    # 4 answers needed: one certain, then 3 of 4 tied ones that are right 1/4 of the time.
    expected = (1 + 3 * 0.25) / 4
    for order in itertools.permutations(rows):
        assert accuracy_at(list(order), 0.8) == pytest.approx(expected)
        assert aurc(list(order)) == pytest.approx(aurc(rows))


def test_80_percent_is_not_attainable_with_too_few_guesses():
    rows = [row(0.9, True)] * 7 + [row(0.0, False, answered=False, guess=False)] * 3
    assert accuracy_at(rows, 0.8) is None
    assert accuracy_at(rows, 0.7) == 1.0
    assert metrics(rows)["max_coverage"] == pytest.approx(0.7)


def test_aurc_by_hand():
    rows = [row(0.9, True), row(0.8, False), row(0.7, True)]
    assert aurc(rows) == pytest.approx((0 + 1 / 2 + 1 / 3) / 3)
    # A query without a guess is ranked last and counts as wrong.
    rows = [row(0.9, True), row(0.0, False, answered=False, guess=False)]
    assert aurc(rows) == pytest.approx((0 + 1 / 2) / 2)


def test_calibration_by_hand():
    rows = [row(0.8, True), row(0.6, False)]
    ece, brier = calibration(rows, bins=2)
    assert ece == pytest.approx((0.2 + 0.6) / 2)
    assert brier == pytest.approx((0.04 + 0.36) / 2)
    tied = [row(0.5, True), row(0.5, False)] * 5
    assert calibration(tied)[0] == pytest.approx(0)


def test_lucky_and_wrong_answers_on_unanswerable_queries_are_separate():
    rows = [
        row(0.9, True, supported=False),
        row(0.9, False, supported=False),
        row(0.1, True, supported=False, answered=False),
        row(0.1, True, supported=False, answered=False),
        row(0.9, True),
        row(0.1, True, answered=False),
    ]
    m = metrics(rows)
    assert m["coverage"] == pytest.approx(3 / 6)
    assert m["selective_accuracy"] == pytest.approx(2 / 3)
    assert m["correct_abstention"] == pytest.approx(2 / 4)
    assert (m["unsupported_lucky"], m["unsupported_wrong"]) == (0.25, 0.25)
    assert m["missed_answers"] == pytest.approx(1 / 2)


LABEL = {"supported": True, "ambiguous_look": False, "reason": ""}


def answer(value, guess=None, confidence=0.9):
    return {"value": value, "guess": value if guess is None else guess, "confidence": confidence}


def test_judging_last_seen_needs_both_place_and_time():
    query = {"query_id": "q", "room": "r", "type": "last_seen"}
    label = LABEL | {"truth": {"frame_id": "f", "t": 10.0, "position": [0, 0, 0]}}

    def right(t, x):
        value = {"frame_id": "g", "t": t, "position": [x, 0, 0]}
        return judge(query, label, answer(value), 0.25, 1.0).correct

    assert right(9.0, 0.25) and right(10, 0)
    assert not right(8.9, 0.0)
    assert not right(10, 0.26)


def test_no_left_right_answer_is_right_when_an_object_is_gone():
    query = {"query_id": "q", "room": "r", "type": "left_right"}
    label = LABEL | {"truth": "none", "supported": False, "reason": "seen_empty"}
    for value in ("left", "right"):
        r = judge(query, label, answer(value), 0.25, 1.0)
        assert not r.correct and r.stale


def test_unknown_keeps_its_guess_for_matched_coverage():
    query = {"query_id": "q", "room": "r", "type": "same_object"}
    r = judge(query, LABEL | {"truth": "same"}, answer("unknown", "same", 0.3), 0.25, 1.0)
    assert not r.answered and r.has_guess and r.correct


def test_bootstrap_is_paired_and_needs_six_rooms():
    good = [[row(0.9, True), row(0.9, i % 2 == 0)] for i in range(8)]
    out = bootstrap({"a": good, "b": good}, ["selective_accuracy"], 500, 0)
    assert out["b minus a"]["selective_accuracy"] == (0.0, 0.0)
    low, high = out["a"]["selective_accuracy"]
    assert 0.5 <= low < 0.75 < high <= 1.0
    assert bootstrap({"a": good[:5]}, ["coverage"], 10, 0) == {}
