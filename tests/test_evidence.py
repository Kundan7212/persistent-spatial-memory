"""Label rules on small stories. Protocol section 6. Bins P and Q are places 2 m apart."""

import numpy as np
import pytest

from psm.eval.evidence import RoomEvidence, seen_past
from psm.eval.truth import Placement, RoomTruth, TrueObject
from psm.schema import Box
from tests.conftest import flat_images, make_frame

P, Q, R = [0.0, 0, 0], [2.0, 0, 0], [4.0, 0, 0]


def story(objects, seen, empty=None, still=False):
    """objects: name -> (look, stays); seen: (time, visit, names); empty: stay -> times."""
    truth = RoomTruth(
        "r", "synthetic", 1.0, 1.0, still,
        {k: TrueObject(k, look, [Placement(a, b, c, [c]) for a, b, c in stays])
         for k, (look, stays) in objects.items()},
        {f"f{t}": {f"b{n}": n for n in names} for t, _, names in seen},
    )  # fmt: skip
    boxes = {t: [Box(f"b{n}", (1, 1, 9, 9)) for n in names] for t, _, names in seen}
    frames = tuple(make_frame(f"f{t}", t, v, boxes[t]) for t, v, _ in seen)

    class Told(RoomEvidence):
        def _find_empty(self):
            self.empty = {(k, i): [] for k, (_, s) in objects.items() for i in range(len(s))}
            for (k, i), times in (empty or {}).items():
                self.empty[(k, i)] = times

    return Told(truth, frames)


def test_unbroken_chain_is_the_same_object():
    e = story({"a": ("bin", [(0, 9, P)])}, [(0, 0, "a"), (1, 0, "a"), (2, 0, "a")]).at(2)
    assert e.identity(0, "a", 2, "a") == "same"
    assert e.location_now(0, "a") == "ok"


def test_similar_bin_elsewhere_after_a_gap_is_ambiguous():
    """The assignment's example: a bin is lost, then a similar bin is found elsewhere."""
    seen = [(0, 0, "a"), (5, 0, "b")]
    two = story({"a": ("bin", [(0, 9, P)]), "b": ("bin", [(0, 9, Q)])}, seen).at(5)
    assert two.identity(0, "a", 5, "b") is None
    assert two.last_anchor(0, "a")[1] is False
    assert two.location_now(0, "a") == "identity_ambiguous"


def test_worlds_with_the_same_frames_get_the_same_label():
    one = story({"a": ("bin", [(0, 3, P), (4, 9, Q)])}, [(0, 0, "a"), (5, 0, "a")]).at(5)
    two = story(
        {"a": ("bin", [(0, 9, P)]), "b": ("bin", [(0, 9, Q)])}, [(0, 0, "a"), (5, 0, "b")]
    ).at(5)
    assert one.identity(0, "a", 5, "a") is None
    assert two.identity(0, "a", 5, "b") is None


def test_old_spot_seen_empty_settles_a_move():
    world = {"a": ("bin", [(0, 3, P), (4, 9, Q)])}
    seen = [(0, 0, "a"), (5, 0, "a"), (6, 0, "a"), (7, 0, "a")]
    room = story(world, seen, empty={("a", 0): [6, 7]})
    assert room.at(6).identity(0, "a", 5, "a") is None  # one empty frame is not enough
    assert room.at(7).identity(0, "a", 5, "a") == "same"


def test_old_spot_still_occupied_proves_two_objects():
    world = {"a": ("bin", [(0, 9, P)]), "b": ("bin", [(0, 9, Q)])}
    room = story(world, [(0, 0, "a"), (5, 0, "b"), (8, 0, "a")])
    assert room.at(5).identity(0, "a", 5, "b") is None
    assert room.at(8).identity(0, "a", 5, "b") == "different"


def test_seen_together_means_different():
    world = {"a": ("bin", [(0, 9, P)]), "b": ("bin", [(0, 9, Q)])}
    assert story(world, [(0, 0, "ab")]).at(0).identity(0, "a", 0, "b") == "different"


def test_different_looks_are_always_different():
    world = {"a": ("bin", [(0, 9, P)]), "b": ("rack", [(0, 9, Q)])}
    assert story(world, [(0, 0, "a"), (5, 0, "b")]).at(5).identity(0, "a", 5, "b") == "different"


def test_two_missing_twins_cannot_be_told_apart():
    """Both old spots are empty and one twin turns up elsewhere: it could be either."""
    world = {"a": ("bin", [(0, 3, P), (4, 9, R)]), "b": ("bin", [(0, 3, Q)])}
    seen = [(0, 0, "ab"), (5, 1, "a"), (6, 1, "a")]
    e = story(world, seen, empty={("a", 0): [5, 6], ("b", 0): [5, 6]}).at(6)
    assert e.identity(0, "a", 5, "a") is None
    assert e.location_now(0, "a") == "identity_ambiguous"


def test_one_missing_twin_is_found_by_elimination():
    world = {"a": ("bin", [(0, 3, P), (4, 9, R)]), "b": ("bin", [(0, 9, Q)])}
    seen = [(0, 0, "ab"), (5, 1, "ab"), (6, 1, "ab")]
    e = story(world, seen, empty={("a", 0): [5, 6]}).at(6)
    assert e.identity(0, "a", 5, "a") == "same"
    assert e.identity(0, "b", 5, "a") == "different"


def test_reasons_for_an_unsupported_present_location():
    world = {"a": ("bin", [(0, 3, P)]), "b": ("rack", [(0, 99, Q)])}
    seen = [(0, 0, "a"), (50, 1, "b"), (51, 1, "b")]
    assert story(world, seen).at(51).location_now(0, "a") == "stale_not_rechecked"
    e = story(world, seen, empty={("a", 0): [50, 51]}).at(51)
    assert e.location_now(0, "a") == "seen_empty"


def test_silent_swap_is_invisible_to_the_labels():
    world = {"a": ("bin", [(0, 3, P), (4, 9, Q)]), "b": ("bin", [(0, 3, Q), (4, 9, P)])}
    e = story(world, [(0, 0, "ab"), (5, 1, "ab")]).at(5)
    assert e.identity(0, "a", 5, "b") == "same"  # both stood at P; the truth is 'different'


def test_still_visits_rule_only_applies_when_the_data_says_so():
    world = {"a": ("bin", [(0, 9, P)]), "b": ("bin", [(0, 9, Q)])}
    seen = [(0, 0, "a"), (5, 0, "b")]
    assert story(world, seen, still=True).at(5).identity(0, "a", 5, "b") == "different"


@pytest.mark.parametrize(("depth", "expected"), [(3.0, True), (2.05, False), (1.0, False)])
def test_seen_past_needs_depth_behind_the_old_surface(depth, expected):
    points = np.random.default_rng(0).uniform([-0.2, -0.2, 1.95], [0.2, 0.2, 2.05], (100, 3))
    frame = make_frame(load=flat_images(depth))
    assert seen_past(frame, frame.images()[1], [points]).tolist() == [expected]


def test_seen_past_is_false_outside_the_picture_or_without_depth():
    outside, centre = np.full((50, 3), [9.0, 0, 2.0]), np.full((50, 3), [0.0, 0, 2.0])
    frame = make_frame(load=flat_images(3.0))
    clouds = [outside, centre]
    assert seen_past(frame, frame.images()[1], clouds).tolist() == [False, True]
    assert seen_past(frame, np.zeros((80, 100), np.float32), clouds).tolist() == [False, False]
