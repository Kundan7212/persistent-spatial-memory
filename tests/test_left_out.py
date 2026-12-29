"""A room must not reach the weights it is answered with, not even as a starting point (D48)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
from left_out import fit_without


@pytest.fixture(scope="module")
def rooms(tiny):
    from fit_identity import room_examples

    return [room_examples((tiny, p.name)) for p in sorted((tiny / "obs").iterdir())]


@pytest.mark.filterwarnings("ignore::RuntimeWarning")  # a tiny room has no pair of some kinds
def test_changing_the_left_out_room_changes_nothing(rooms):
    assert len(rooms) > 1
    theta, box = fit_without((rooms, 0))
    other = [rooms[1], *rooms[1:]]  # its examples are replaced by those of another room
    again, box_again = fit_without((other, 0))
    assert np.array_equal(theta, again) and np.array_equal(box, box_again)
    whole = fit_without(([*rooms, rooms[0]], len(rooms)))[0]  # the same fit with the room in it
    assert not np.allclose(theta, whole)
