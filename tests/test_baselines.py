import numpy as np
import pytest

from psm.baselines import LastSighting, LatestView
from psm.perception import Perceiver, appearance_distance, detect_box
from psm.schema import Box, BoxRef, Question
from psm.store import AsOfStore, ObservationLog
from psm.systems import Settings
from tests.conftest import K, make_frame

RED, BLUE = (200, 30, 30), (30, 30, 200)


def scene(*things):
    """Each thing: (name, column, colour). A 30 px square, 2 m away, on a grey wall 4 m away."""

    def load():
        color = np.full((80, 100, 3), 128, np.uint8)
        depth = np.full((80, 100), 4.0, np.float32)
        for _, x, rgb in things:
            color[25:55, x : x + 30], depth[25:55, x : x + 30] = rgb, 2.0
        return color, depth

    return load, [Box(n, (x, 25, x + 30, 55)) for n, x, _ in things]


def view(*scenes, t=None):
    frames = []
    for i, s in enumerate(scenes):
        load, boxes = scene(*s)
        frames.append(make_frame(f"f{i}", i, 0, boxes, load))
    return AsOfStore(ObservationLog(frames)).view(len(scenes) - 1 if t is None else t)


def ask(system, v, kind, a, b=None):
    q = Question("q", "r", v.t, kind, BoxRef(*a), BoxRef(*b) if b else None)
    return system(Settings(), Perceiver()).answer(v, q)


def test_box_depth_gives_the_object_and_not_the_wall():
    load, boxes = scene(("a", 35, RED))
    frame = make_frame(boxes=boxes, load=load)
    d = detect_box(frame, Box("a", (30, 20, 70, 60)), *frame.images())  # a loose box
    assert d is not None
    assert d.position == pytest.approx(
        [(49.5 - K[0, 2]) / 50, (39.5 - K[1, 2]) / 50, 2.0], abs=0.03
    )


def test_colour_separates_objects():
    load, boxes = scene(("a", 5, RED), ("b", 60, BLUE), ("c", 35, RED))
    a, b, c = (detect_box(make_frame(boxes=boxes, load=load), x, *load()) for x in boxes)
    assert appearance_distance(a, c) < 0.1 < 0.5 < appearance_distance(a, b)


@pytest.mark.parametrize("system", [LatestView, LastSighting])
def test_both_baselines_answer_when_everything_is_in_view(system):
    v = view([("a", 5, RED), ("b", 60, BLUE)], [("c", 5, RED), ("d", 60, BLUE)])
    assert ask(system, v, "same_object", ("f0", "a"), ("f1", "c")).value == "same"
    assert ask(system, v, "same_object", ("f0", "a"), ("f1", "d")).value == "different"
    left = ask(system, v, "left_right", ("f0", "a"), ("f0", "b"))
    assert left.value == "left" and left.location_status == {
        "a": "observed_now",
        "b": "observed_now",
    }
    assert ask(system, v, "last_seen", ("f0", "a")).value["frame_id"] == "f1"


def test_out_of_view_separates_the_two_baselines():
    v = view([("a", 5, RED)], [("b", 60, BLUE)])
    latest = ask(LatestView, v, "last_seen", ("f0", "a"))
    assert latest.value == "unknown" and latest.guess is None and latest.evidence == ()
    last = ask(LastSighting, v, "last_seen", ("f0", "a"))
    assert last.value["frame_id"] == "f0" and last.location_status == {"a": "remembered"}
    assert last.evidence == ("f0",)


def test_every_answer_has_value_confidence_and_evidence():
    v = view([("a", 5, RED), ("b", 60, BLUE)], [("c", 5, RED)])
    for system in (LatestView, LastSighting):
        for kind, b in (
            ("same_object", ("f1", "c")),
            ("left_right", ("f0", "b")),
            ("last_seen", None),
        ):
            a = ask(system, v, kind, ("f0", "a"), b)
            assert 0 <= a.confidence <= 1
            assert (a.value == "unknown") or (a.evidence and a.value == a.guess)


def test_a_query_about_a_later_box_is_refused():
    v = view([("a", 5, RED)], [("b", 60, BLUE)], t=0)
    for system in (LatestView, LastSighting):
        with pytest.raises(RuntimeError):
            ask(system, v, "same_object", ("f0", "a"), ("f1", "b"))


def test_time_cannot_run_backwards_inside_one_system():
    v = view([("a", 5, RED)], [("b", 60, BLUE)])
    system = LastSighting(Settings(), Perceiver())
    q = Question("q", "r", 1, "last_seen", BoxRef("f0", "a"))
    system.answer(v, q)
    with pytest.raises(RuntimeError, match="time order"):
        system.answer(view([("a", 5, RED)]), q)
