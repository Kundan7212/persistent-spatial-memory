"""The memory rules, each on a small scene made by hand: squares 2 m away, a wall 4 m away."""

import numpy as np
import pytest
from hypothesis import given
from hypothesis import settings as limits
from hypothesis import strategies as st

from psm.memory.identity import Linker, MemorySettings, hypotheses
from psm.memory.stays import StayBook
from psm.memory.system import Memory, SingleHypothesis
from psm.perception import Perceiver
from psm.schema import Box, BoxRef, Question
from psm.store import AsOfStore, ObservationLog
from tests.conftest import SETTINGS, WEIGHTS, make_frame

RED, BLUE = (200, 30, 30), (30, 30, 200)
LEFT, RIGHT = 5, 62  # columns: the two places are 1.1 m apart


def shot(*things, hidden=(), unboxed=(), no_depth=()):
    """Each thing: (box name, column, colour). `hidden`: columns whose place has no depth reading.
    `unboxed`: things that are there but whose box was missed."""

    def load():
        color, depth = np.full((80, 100, 3), 128, np.uint8), np.full((80, 100), 4.0, np.float32)
        for name, x, rgb in things:
            color[25:55, x : x + 30] = rgb
            depth[25:55, x : x + 30] = 0.0 if name in no_depth else 2.0
        for x in hidden:
            depth[20:60, x : x + 35] = 0.0
        return color, depth

    boxes = [Box(n, (x, 25, x + 30, 55)) for n, x, _ in things if n not in unboxed]
    return load, boxes


def log_of(*visits):
    frames = []
    for v, shots in enumerate(visits):
        for load, boxes in shots:
            n = len(frames)
            frames.append(make_frame(f"f{n}", 100.0 * v + n, v, boxes, load))
    return ObservationLog(frames)


def ask(log, kind, a, b=None, at=None, system=Memory):
    """`at` is a frame number; by default the newest frame."""
    frames = AsOfStore(log).view(float("inf")).frames
    view = AsOfStore(log).view(frames[-1 if at is None else at].t)
    q = Question("q", "r", view.t, kind, BoxRef(*a), BoxRef(*b) if b else None)
    return system(SETTINGS, Perceiver()).answer(view, q)


def test_out_of_view_is_remembered_and_not_removed():
    log = log_of([shot(("a", LEFT, RED))] * 3 + [shot(hidden=[LEFT])] * 3)
    a = ask(log, "last_seen", ("f0", "a"))
    assert a.value["frame_id"] == "f2"
    assert a.location_status == {"a": "remembered"}


def test_a_missed_box_is_not_an_empty_place():
    seen = shot(("a", LEFT, RED))
    log = log_of([seen] * 3 + [shot(("a", LEFT, RED), unboxed=["a"])] * 4)
    assert ask(log, "last_seen", ("f0", "a")).location_status == {"a": "remembered"}


def test_a_place_seen_empty_is_refuted_and_the_frames_are_cited():
    both = shot(("a", LEFT, RED), ("b", RIGHT, BLUE))
    log = log_of([both] * 3 + [shot(("b", RIGHT, BLUE))] * 2)
    a = ask(log, "left_right", ("f0", "a"), ("f0", "b"))
    assert a.location_status == {"a": "refuted", "b": "observed_now"}
    assert a.value == "unknown" and a.guess == "left"
    assert {"f3", "f4"} <= set(a.evidence)
    # One empty frame is not enough, and before the object left the answer was a plain "left".
    early = ask(log, "left_right", ("f0", "a"), ("f0", "b"), at=3)
    assert early.location_status["a"] == "remembered"
    assert ask(log, "left_right", ("f0", "a"), ("f0", "b"), at=2).value == "left"


def moved_later():
    """A red thing is lost, a red thing turns up elsewhere, then the old place is seen empty."""
    first = [shot(("a", LEFT, RED))] * 3
    later = [shot(("b", RIGHT, RED), hidden=[LEFT])] * 3
    return log_of(first, later + [shot(("b", RIGHT, RED))] * 2)


def test_a_lookalike_elsewhere_is_unknown_until_the_old_place_is_checked():
    log = moved_later()
    before = ask(log, "same_object", ("f0", "a"), ("f3", "b"), at=5)
    after = ask(log, "same_object", ("f0", "a"), ("f3", "b"))
    assert before.value == "unknown"
    assert after.confidence != before.confidence  # the new evidence was used
    assert ask(log, "last_seen", ("f0", "a"), at=5).reason in ("later_lookalike", "low_confidence")


def test_new_evidence_revises_a_match_without_touching_the_earlier_answer():
    log = moved_later()
    a, b = ("f0", "a"), ("f3", "b")
    early = ask(log, "same_object", a, b, at=5).record()
    system, store = Memory(SETTINGS, Perceiver()), AsOfStore(log)
    answers = []
    for t in [f.t for f in store.view(float("inf")).frames][5:]:
        q = Question("q", "r", t, "same_object", BoxRef(*a), BoxRef(*b))
        answers.append(system.answer(store.view(t), q).record())
    assert answers[0] == early and answers[-1] != early
    lost, found = system.book.stays[:2]
    assert system.linker.odds(lost, found, 0) > system.linker.odds(lost, found, np.inf)


def test_the_same_place_in_a_later_visit_is_the_same_object():
    log = log_of([shot(("a", LEFT, RED))] * 4, [shot(("b", LEFT, RED))] * 4)
    for system in (Memory, SingleHypothesis):
        assert ask(log, "same_object", ("f0", "a"), ("f5", "b"), system=system).value == "same"
    gone = [shot(hidden=[RIGHT])] * 2  # seen empty in between: whatever stands there is no proof
    log = log_of([shot(("a", LEFT, RED))] * 4, gone + [shot(("b", LEFT, RED))] * 4)
    assert ask(log, "same_object", ("f0", "a"), ("f7", "b")).reason != "same_stay"


def test_two_boxes_in_one_frame_are_never_one_object():
    log = log_of([shot(("a", LEFT, RED), ("b", RIGHT, RED))] * 3)
    a = ask(log, "same_object", ("f0", "a"), ("f2", "b"))
    assert (a.value, a.reason) == ("different", "seen_together")


def test_a_box_without_depth_is_recognised_by_its_outline():
    log = log_of([shot(("a", LEFT, RED))] * 3 + [shot(("z", LEFT, RED), no_depth=["z"])])
    assert ask(log, "same_object", ("f0", "a"), ("f3", "z")).value == "same"
    assert ask(log, "last_seen", ("f0", "a")).value["frame_id"] == "f3"
    # With nothing remembered to compare it with, the system says so instead of guessing.
    alone = log_of([shot(("z", LEFT, RED), no_depth=["z"])])
    a = ask(alone, "last_seen", ("f0", "z"))
    assert (a.value, a.guess, a.reason) == ("unknown", None, "box_not_placed")


things = st.lists(
    st.tuples(st.sampled_from([LEFT, RIGHT]), st.sampled_from([RED, BLUE])),
    max_size=2,
    unique_by=lambda t: t[0],
)


@given(st.lists(things, min_size=2, max_size=8), st.integers(1, 7))
@limits(max_examples=40, deadline=None)
def test_explanations_are_proper_groupings(room, cut):
    """Weights sum to 1, every stay is in one object, and nothing seen together is merged."""
    shots = [shot(*((f"b{i}", x, c) for i, (x, c) in enumerate(s))) for s in room]
    log = log_of(shots[:cut], shots[cut:]) if shots[cut:] else log_of(shots)
    book, see = StayBook(), Perceiver()
    for frame in AsOfStore(log).view(float("inf")).frames:
        book.add(frame, see(frame), see.look(frame))
    if not book.stays:
        return
    for beam in (1, 30):
        kept = hypotheses(book.stays, [0], Linker(MemorySettings(WEIGHTS, beam=beam)))
        assert 1 <= len(kept) <= beam
        assert sum(h.weight for h in kept) == pytest.approx(1)
        for h in kept:
            members = [i for g in h.groups for i in g]
            assert len(members) == len(set(members)) and 0 in members
            for g in h.groups:
                assert not any(j in book.stays[i].together for i in g for j in g)
