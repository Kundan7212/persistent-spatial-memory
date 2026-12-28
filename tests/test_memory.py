"""The memory rules, each on a small scene made by hand: squares 2 m away, a wall 4 m away."""

import shutil
from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given
from hypothesis import settings as limits
from hypothesis import strategies as st

from psm.io import read_jsonl, read_room, write_jsonl
from psm.memory.identity import NEVER, Linker, MemorySettings, features, hypotheses, summary
from psm.memory.stays import StayBook, shared
from psm.memory.system import Memory, SingleHypothesis
from psm.perception import Perceiver, same_name
from psm.runner import load_questions
from psm.schema import Box, BoxRef, Question
from psm.store import AsOfStore, ObservationLog
from psm.systems import Settings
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
    assert ask(log, "last_seen", ("f0", "a"), at=5).reason.endswith("later_lookalike")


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


def test_two_objects_are_never_placed_at_one_spot(tiny):
    """Each explanation keeps A and B apart, so their last places must differ too. Choosing the
    likeliest place of each on its own could give the same one twice."""
    asked = 0
    for room, questions in load_questions(tiny / "queries.jsonl").items():
        system, store = Memory(SETTINGS, Perceiver()), AsOfStore(read_room(tiny / "obs" / room)[0])
        for q in sorted(questions, key=lambda q: q.t):
            system.answer(store.view(q.t), q)
            if q.type == "left_right" and system.found:
                asked += 1
                assert system.found[0].stay.index != system.found[1].stay.index
    assert asked > 5
    # A and B side by side, then one thing alone in a later visit that could be either.
    both = shot(("a", LEFT, RED), ("b", RIGHT, RED))
    log = log_of([both] * 3, [shot(("z", 30, RED), hidden=[LEFT, RIGHT])] * 4)
    system, view = Memory(SETTINGS, Perceiver()), AsOfStore(log).view(float("inf"))
    system.answer(
        view, Question("q", "r", view.t, "left_right", BoxRef("f0", "a"), BoxRef("f0", "b"))
    )
    assert system.found[0].stay.index != system.found[1].stay.index


def book_of(log):
    book, see = StayBook(), Perceiver()
    for frame in AsOfStore(log).view(float("inf")).frames:
        book.add(frame, see(frame), see.look(frame))
    return book


def test_asking_about_a_box_without_depth_does_not_change_the_memory():
    """Drawn over half of a known place it is too weak to be remembered, but it can be asked."""

    def half():
        load, _ = shot(("a", LEFT, RED), no_depth=["a"], hidden=[LEFT + 13])
        return load, [Box("z", (LEFT + 13, 25, LEFT + 43, 55))]

    log = log_of([shot(("a", LEFT, RED), ("b", RIGHT, BLUE))] * 3 + [half()])
    asked, not_asked = Memory(SETTINGS, Perceiver()), Memory(SETTINGS, Perceiver())
    view = AsOfStore(log).view(float("inf"))
    before = Question("q", "r", view.t, "last_seen", BoxRef("f3", "z"), None)
    after = Question("q2", "r", view.t, "last_seen", BoxRef("f0", "a"), None)
    a = asked.answer(view, before)
    assert a.guess is not None and a.reason != "box_not_placed"
    assert ("f3", "z") not in asked.book.of
    assert asked.answer(view, after).record() == not_asked.answer(view, after).record()
    # Without this rule there is no answer at all.
    off = Settings(memory={"weights": WEIGHTS, "outlines": False})
    assert Memory(off, Perceiver()).answer(view, before).reason == "box_not_placed"


def test_asking_about_a_box_without_depth_leaves_nothing_behind_for_later_frames():
    """The asked box counts as one more box of a known place, for this question only. The next real
    box of that place must not be mistaken for it, or a replay would give another answer."""
    load, _ = shot(("a", LEFT, RED), no_depth=["a"], hidden=[LEFT + 13])
    lost = (load, [Box("z", (LEFT + 13, 25, LEFT + 43, 55))])
    red, half_blue = shot(("a", LEFT, RED)), shot(("a", LEFT + 6, BLUE))
    log = log_of([red] * 3, [red, lost, half_blue])
    store = AsOfStore(log)
    view, last = store.view(101.0 + 3), store.view(float("inf"))
    assert (view.frames[-1].frame_id, last.frames[-1].frame_id) == ("f4", "f5")
    busy = Memory(SETTINGS, Perceiver())
    pair = (BoxRef("f0", "a"), BoxRef("f4", "z"))
    busy.answer(view, Question("q", "r", view.t, "same_object", *pair))
    later = Question("q2", "r", last.t, "same_object", BoxRef("f0", "a"), BoxRef("f3", "a"))
    fresh = Memory(SETTINGS, Perceiver())
    assert busy.answer(last, later).record() == fresh.answer(last, later).record()


def two_stays(small_is_cut):
    """The same corner of a red thing: all of it, and a part that may run out of the picture."""

    def part():
        x = 0 if small_is_cut else 10
        color, depth = np.full((80, 100, 3), 128, np.uint8), np.full((80, 100), 4.0, np.float32)
        color[25:55, x : x + 15], depth[25:55, x : x + 15] = RED, 2.0
        return color, depth

    x = 0 if small_is_cut else 10
    small = (part, [Box("s", (x, 25, x + 15, 55))])
    return book_of(log_of([shot(("a", LEFT, RED))] * 2, [small] * 2)).stays


def test_a_thing_cut_off_by_the_picture_is_not_called_smaller():
    for cut in (False, True):
        whole, small = two_stays(cut)
        assert whole.whole and small.whole is not cut
        f = features(whole, small, summary(whole), summary(small))
        g = features(small, whole, summary(small), summary(whole))
        assert f["footprint"] == pytest.approx(g["footprint"])
        assert (f["footprint"] < 0.01) is cut
        old = features(whole, small, summary(whole), summary(small), cut_sizes=False)
        assert old["footprint"] > 0.3


def test_a_new_object_costs_something_only_in_a_later_visit():
    seen, later = [shot(("a", LEFT, RED))] * 3, [shot(("b", RIGHT, RED), hidden=[LEFT])] * 3

    def share_same(log, cost):
        stays = book_of(log).stays
        assert len(stays) == 2
        kept = hypotheses(stays, [0, 1], Linker(MemorySettings(WEIGHTS | {"new": [cost]})))
        return sum(h.weight for h in kept if 1 in h.group(0))

    for log, matters in ((log_of(seen, later), True), (log_of(seen + later), False)):
        free, dear = share_same(log, 0.0), share_same(log, 2.0)
        assert (dear > free + 0.05) is matters


def test_what_a_possible_match_could_be_instead_is_asked_too(monkeypatch):
    """A blue thing stands where the asked red one stood. In an earlier visit an equal blue thing
    stood elsewhere. Only the second hop brings that one in, and with it the better explanation."""
    stays = [replace(s, index=i, together={}) for i, s in enumerate(two_stays(False) * 2)][:3]
    for i, s in enumerate(stays):
        s.visit, s.frames = (0, 0, 1)[i], [(10.0 * i, f"x{i}"), (10.0 * i + 1, f"y{i}")]
    odds = {(0, 1): NEVER, (0, 2): 1.0, (1, 2): 4.0}
    share = {}
    for hops in (1, 2):
        linker = Linker(MemorySettings(WEIGHTS, hops=hops))
        monkeypatch.setattr(linker, "odds", lambda a, b, left: odds[(a.index, b.index)])
        kept = hypotheses(stays, [0], linker)
        share[hops] = sum(h.weight for h in kept if 2 in h.group(0))
    assert share[1] > 0.7 and share[2] < 0.1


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


def test_a_box_inside_another_proves_two_things_only_if_boxes_come_from_labels():
    outer, part, beside = (np.array(x, float) for x in ([0, 0, 9, 9], [1, 1, 4, 4], [8, 0, 20, 9]))
    assert shared(outer, part) == 1 and shared(part, outer) == 1
    assert shared(outer, beside) == pytest.approx(1 / 9)
    load, whole = shot(("a", LEFT, RED))
    log = log_of([(load, [*whole, Box("b", (LEFT + 3, 28, LEFT + 21, 48))])])
    frame = AsOfStore(log).view(np.inf).frames[0]
    for repeats in (False, True):
        book, see = StayBook(repeats=repeats), Perceiver()
        book.add(frame, see(frame), see.look(frame))
        first, second = book.stays
        assert (second.index in first.together) != repeats
        assert (second.index in first.inside) == repeats == (first.index in second.inside)


def test_agreement_of_names_by_hand():
    assert same_name({"sofa": 3}, {"sofa": 1}) == pytest.approx(1)
    assert same_name({"sofa": 3}, {"lamp": 1}) == 0
    assert same_name({"sofa": 1, "bed": 1}, {"sofa": 1}) == pytest.approx(0.5**0.5)
    assert same_name({}, {"sofa": 1}) is None and same_name({"sofa": 1}, {}) is None


def named(name, box):
    return replace(box, name=name)


def test_a_box_joins_the_place_whose_boxes_have_its_name():
    """The third frame has one box over both things; only its name tells which of them it shows."""

    def both(*boxes):
        color, depth = np.full((80, 100, 3), 128, np.uint8), np.full((80, 100), 2.0, np.float32)
        return lambda: (color, depth), boxes

    left, right = Box("l", (20, 25, 50, 55)), Box("r", (50, 25, 80, 55))
    middle = Box("m", (32, 25, 68, 55))
    for name, joins in (("sofa", 0), ("lamp", 1)):
        first = both(named("sofa", left), named("lamp", right))
        log = log_of([first, first, both(named(name, middle))])
        assert book_of(log).of["f2", "m"] == joins


def test_names_are_evidence_only_where_there_are_names():
    here, later = shot(("a", LEFT, RED)), shot(("b", RIGHT, RED))

    (load, (a,)), (again, (b,)) = here, later
    for one, two, value in (("", "", 0), ("sofa", "", 0), ("sofa", "sofa", 0), ("sofa", "bed", 1)):
        log = log_of([(load, [named(one, a)])], [(again, [named(two, b)])])
        x, y = book_of(log).stays
        assert features(x, y, summary(x), summary(y))["name"] == pytest.approx(value)


def test_names_are_read_from_the_frames_and_empty_without(tiny, tmp_path):
    def names(folder):
        frames = AsOfStore(read_room(folder)[0]).view(np.inf).frames
        return {b.name for f in frames for b in f.boxes}

    source = sorted((tiny / "obs").iterdir())[0]
    assert names(source) == {""}
    room = shutil.copytree(source, tmp_path / source.name)
    records = read_jsonl(room / "frames.jsonl")
    for r in records:
        for b in r["boxes"]:
            b["name"] = "sofa"
    write_jsonl(room / "frames.jsonl", records)
    assert names(room) == {"sofa"}
