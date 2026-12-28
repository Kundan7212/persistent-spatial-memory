"""The two extra comparison methods follow the published rules they are named after."""

from dataclasses import replace

import pytest

from psm.rivals import GreedyMap, PersistenceMap
from tests.test_memory import BLUE, LEFT, RED, RIGHT, ask, log_of, shot

BOTH = [GreedyMap, PersistenceMap]
HERE, GONE = shot(("a", LEFT, RED), ("w", RIGHT, BLUE)), shot(("w", RIGHT, BLUE))


@pytest.mark.parametrize("system", BOTH)
def test_an_object_that_stays_is_recognised_across_visits(system):
    log = log_of([HERE] * 4, [shot(("b", LEFT, RED), ("v", RIGHT, BLUE))] * 4)
    assert ask(log, "same_object", ("f0", "a"), ("f6", "b"), system=system).value == "same"
    assert ask(log, "same_object", ("f0", "a"), ("f6", "v"), system=system).value == "different"
    assert ask(log, "last_seen", ("f0", "a"), system=system).value["frame_id"] == "f7"
    assert ask(log, "left_right", ("f0", "a"), ("f6", "v"), system=system).value == "left"


def test_only_the_persistence_map_notices_an_empty_place():
    log = log_of([HERE] * 4, [GONE] * 4, [GONE] * 4)
    question = ("left_right", ("f0", "a"), ("f0", "w"))
    assert ask(log, *question, system=GreedyMap).value == "left"
    gone = ask(log, *question, system=PersistenceMap)
    assert gone.value == "unknown" and gone.guess == "left"
    # A place that was hidden rather than empty costs far less belief.
    hidden = [shot(("w", RIGHT, BLUE), hidden=[LEFT])] * 4
    unseen = ask(log_of([HERE] * 4, hidden, hidden), *question, system=PersistenceMap)
    assert unseen.confidence > 2 * gone.confidence


def test_only_the_persistence_map_can_follow_a_move():
    log = log_of([shot(("a", LEFT, RED))] * 4, [shot(("b", RIGHT, RED))] * 4)
    question = ("same_object", ("f0", "a"), ("f6", "b"))
    assert ask(log, *question, system=PersistenceMap).guess == "same"
    assert ask(log, *question, system=GreedyMap).guess == "different"


def test_the_persistence_map_never_joins_things_seen_together():
    log = log_of([shot(("a", LEFT, RED), ("b", RIGHT, RED))] * 4)
    a = ask(log, "same_object", ("f0", "a"), ("f3", "b"), system=PersistenceMap)
    assert a.value == "different"


@pytest.mark.parametrize("system", BOTH)
def test_names_of_a_detector_count_for_the_comparison_methods_too(system):
    """The same place and colour in a later visit, once under the same name and once not."""

    def seen(box, name):
        load, boxes = shot((box, LEFT, RED))
        return load, [replace(b, name=name) for b in boxes]

    sure = {}
    for later in ("", "sofa", "lamp"):
        log = log_of([seen("a", "sofa")] * 4, [seen("b", later)] * 4)
        a = ask(log, "same_object", ("f0", "a"), ("f6", "b"), system=system)
        sure[later] = a.confidence if a.guess == "same" else 1 - a.confidence
    assert sure["lamp"] < sure[""] <= sure["sofa"] + 1e-9
