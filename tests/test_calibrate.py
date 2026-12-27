"""Calibration and the threshold rule, on cases small enough to work out by hand."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from psm.calibrate import calibrated, choose_threshold, decide, fit_curve
from psm.cli import read_config, settings_of
from psm.io import read_room
from psm.memory.system import Memory
from psm.perception import Perceiver
from psm.rivals import PersistenceMap
from psm.runner import answer_all, load_questions
from psm.systems import UNSURE, Settings
from tests.conftest import SETTINGS
from tests.test_memory import LEFT, RED, ask, log_of, shot


def test_without_a_curve_confidence_is_unchanged():
    assert calibrated({}, "last_seen", "x", 0.73) == 0.73
    same = {"last_seen": {"slope": 1.0, "bias": 0.0, "reasons": {}}}
    assert calibrated(same, "last_seen", "x", 0.73) == pytest.approx(0.73)


def test_a_curve_moves_overconfident_answers_towards_their_true_rate():
    rng = np.random.default_rng(0)
    rows = [(0.95, "a", bool(rng.random() < 0.6)) for _ in range(2000)]
    rows += [(0.95, "b", bool(rng.random() < 0.9)) for _ in range(2000)]
    curves = {"q": fit_curve(rows)}
    assert calibrated(curves, "q", "a", 0.95) == pytest.approx(0.6, abs=0.04)
    assert calibrated(curves, "q", "b", 0.95) == pytest.approx(0.9, abs=0.04)


def test_more_confidence_never_means_less():
    rows = [(0.9, "a", False), (0.8, "a", False), (0.2, "a", True), (0.1, "a", True)] * 20
    curves = {"q": fit_curve(rows)}
    p = [calibrated(curves, "q", "a", c) for c in (0.1, 0.5, 0.9)]
    assert p == sorted(p)


def test_an_unlikely_guess_is_turned_but_never_answered():
    curves = {"same_object": {"slope": 1.0, "bias": 0.0, "reasons": {"weak": -3.0}}}
    guess, p, may = decide(curves, "same_object", "weak", "different", 0.5, 0.0)
    assert guess == "same" and p == pytest.approx(0.9526, abs=1e-3) and not may
    assert decide(curves, "same_object", "x", "different", 0.7, 0.6)[::2] == ("different", True)
    # Only yes/no questions have an opposite, and without curves nothing is turned.
    assert decide({"left_right": curves["same_object"]}, "left_right", "weak", "left", 0.5, 0)[2]
    assert decide({}, "same_object", "weak", "different", 0.2, 0.1) == ("different", 0.2, True)


def test_threshold_rule_by_hand():
    rows = [(0.9, True), (0.8, True), (0.7, False), (0.6, True)]
    # From 0.8 up 2 of 2 are right; from 0.6 up 3 of 4.
    assert choose_threshold(rows, 0.9) == (0.8, True)
    assert choose_threshold(rows, 0.75) == (0.6, True)
    # Out of reach: correct - 2 x wrong is -2, -1, 0 and -2 from the top down.
    rows = [(0.9, False), (0.8, True), (0.7, True), (0.6, False)]
    assert choose_threshold(rows, 0.9) == (0.7, False)


@pytest.mark.parametrize("system", [Memory, PersistenceMap])
def test_a_decision_belongs_to_one_system_and_can_silence_it(system):
    log = log_of([shot(("a", LEFT, RED))] * 3)
    curve = {"slope": 0.0, "bias": 0.0, "reasons": {}}  # everything becomes 0.5
    decision = {system.name: {"threshold": 0.6, "curves": {"last_seen": curve}}}
    assert SETTINGS.of(system.name) == SETTINGS
    settings = replace(SETTINGS, decision=decision)
    assert settings.of("another").threshold == Settings().threshold
    assert settings.of(system.name).threshold == 0.6
    plain = ask(log, "last_seen", ("f0", "a"), system=system)
    silent = ask(
        log, "last_seen", ("f0", "a"), system=lambda s, p: system(settings.of(system.name), p)
    )
    assert plain.value != "unknown"
    assert (silent.value, silent.confidence, silent.guess) == ("unknown", 0.5, plain.guess)
    assert silent.reason == UNSURE + plain.reason and json.loads(silent.record())


def test_calibration_inside_a_run_equals_calibration_afterwards():
    """Tables are made from left-out curves applied to saved answers; runs apply them on the way."""
    config = read_config(Path("data_small/config.yaml"))
    plain = settings_of({k: v for k, v in config.items() if k != "decision"})
    changed = 0
    for room, questions in load_questions(Path("data_small/queries.jsonl")).items():
        log, _ = read_room(Path("data_small/obs") / room)
        for name, d in config["decision"].items():
            own = answer_all(name, log, questions, plain, Perceiver())
            used = answer_all(name, log, questions, settings_of(config), Perceiver())
            for q, a, b in zip(questions, own, used, strict=True):
                if a.guess is None:
                    assert a == b
                    continue
                why = a.reason.removeprefix(UNSURE)
                guess, p, may = decide(
                    d["curves"], q.type, why, a.guess, a.confidence, d["threshold"]
                )
                assert (b.guess, b.confidence) == (guess, pytest.approx(p))
                assert b.value == (guess if may else "unknown")
                assert b.evidence == a.evidence
                changed += a.value != b.value
    assert changed
