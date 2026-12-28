"""The fit must score a choice exactly as the method does, or it would fit something else."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from fit_identity import DIM, SIZE, Choices, as_json, choices_now, compare_all, room_examples

from psm.io import read_room
from psm.memory.identity import FEATURES, NEVER, Linker, MemorySettings, left_at
from psm.memory.stays import StayBook
from psm.perception import Perceiver
from psm.store import AsOfStore


@pytest.fixture(scope="module")
def rooms(tiny):
    return [room_examples((tiny, p.name, True, False)) for p in sorted((tiny / "obs").iterdir())]


def theta_of(seed):
    rng = np.random.default_rng(seed)
    return np.r_[rng.normal(0, 1, DIM), 0.8]


def test_gradient_is_the_slope_of_the_loss(rooms):
    part, step = Choices([c for _, found in rooms for c in found]), 1e-5
    theta = theta_of(1)
    slope = part.loss(theta)[1]
    for i in range(DIM + 1):
        d = np.eye(DIM + 1)[i] * step
        by_steps = (part.loss(theta + d)[0] - part.loss(theta - d)[0]) / (2 * step)
        assert slope[i] == pytest.approx(by_steps, abs=1e-3)


def test_options_are_scored_as_the_method_scores_them(tiny):
    """Probability of the true choice, once from the fit and once from the method's own odds."""
    folder = sorted((tiny / "obs").iterdir())[0]
    book, see = StayBook(), Perceiver()
    for frame in AsOfStore(read_room(folder)[0]).view(np.inf).frames:
        book.add(frame, see(frame), see.look(frame))
    stays = book.stays
    owner = [f"o{i % 3}" for i in range(len(stays))]  # any grouping will do
    for s in stays:
        s.together = {j: f for j, f in s.together.items() if owner[j] != owner[s.index]}
    theta = theta_of(2)
    weights = as_json(theta, np.zeros(3))
    theta = np.r_[np.concatenate([weights[k] for k in FEATURES]), weights["new"]]
    choices = choices_now(stays, owner, compare_all(stays, {}), True)
    fits, linker = Choices(choices).loss(theta)[2], Linker(MemorySettings(weights))
    order, n = sorted(range(len(stays)), key=lambda i: (stays[i].start, i)), 0
    assert len(choices) > 3
    for k, j in enumerate(order):
        options = {}
        for i in order[:k]:
            options.setdefault(owner[i], []).append(i)
        beside = {g for g, m in options.items() if any(j in stays[i].together for i in m)}
        if owner[j] in beside or not set(options) - beside:
            continue
        scores = {}
        for g in set(options) - beside:
            odds = {i: linker.odds(stays[i], stays[j], left_at(stays[i])) for i in options[g]}
            best = max(odds, key=odds.get)
            against = [
                o
                for i, o in odds.items()
                if i != best and o < 0 and stays[i].visit == stays[j].visit
            ]
            scores[g] = max(odds[best], NEVER) + sum(against)
        new = -weights["new"][0] * (stays[j].visit > 0)
        true = scores.get(owner[j], new)
        expected = true - np.logaddexp.reduce([*scores.values(), new])
        assert fits[n] == pytest.approx(expected, abs=1e-6)
        n += 1
    assert n == len(choices)


def test_weights_have_one_number_per_input_and_a_bias():
    assert SIZE == {k: len(v) + 1 for k, v in FEATURES.items()}
    assert set(as_json(np.zeros(DIM + 1), np.zeros(3))) == {*FEATURES, "new", "box"}
