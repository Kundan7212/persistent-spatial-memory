"""Same pictures, same label: the corrected "too close" test uses only what pictures showed."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
from unseen import as_seen

from tests.test_evidence import story

NEAR, FAR = [0.05, 0, 0], [2.0, 0, 0]
A, B = (0, "f0", "ba", "a"), (0, "f0", "bb", "b")


def test_an_unseen_move_does_not_change_the_label():
    """A and B are seen 5 cm apart. In one world A then moves 2 m away while nobody looks."""
    seen = [(0, 0, "ab"), (5, 0, "")]
    stays = {"a": ("bin", [(0, 9, NEAR)]), "b": ("box", [(0, 9, [0, 0, 0])])}
    moves = {**stays, "a": ("bin", [(0, 2, NEAR), (3, 9, FAR)])}
    assert as_seen(story(stays, seen).at(5), A, B) == (False, "too_close", 0.05)
    assert as_seen(story(moves, seen).at(5), A, B) == (False, "too_close", 0.05)


def test_the_last_picture_counts_not_the_first():
    """A is seen again after its move, so its new place is known."""
    world = {"a": ("bin", [(0, 2, NEAR), (3, 9, FAR)]), "b": ("box", [(0, 9, [0, 0, 0])])}
    seen = [(0, 0, "ab"), (5, 0, "ab"), (6, 0, "ab"), (7, 0, "ab")]
    room = story(world, seen, empty={("a", 0): [5, 6, 7]})
    assert as_seen(room.at(7), A, B) == (True, "", 2.0)


def test_a_replaced_twin_is_one_object_by_the_pictures():
    """A is taken away, its twin B appears elsewhere: the pictures show one bin that moved."""
    world = {"a": ("bin", [(0, 2, [0, 0, 0])]), "b": ("bin", [(3, 9, FAR)])}
    seen = [(0, 0, "a"), (5, 0, "b"), (6, 0, "b"), (7, 0, "b")]
    room = story(world, seen, empty={("a", 0): [5, 6, 7]})
    assert as_seen(room.at(7), A, (5, "f5", "bb", "b")) == (False, "too_close", 0.0)


def test_other_reasons_still_come_first():
    world = {"a": ("bin", [(0, 9, NEAR)]), "b": ("box", [(0, 9, [0, 0, 0])])}
    old = story(world, [(0, 0, "ab"), (5, 1, "")]).at(5)
    assert as_seen(old, A, B)[:2] == (False, "stale_not_rechecked")
