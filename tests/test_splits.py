import json
from itertools import combinations
from pathlib import Path

import pytest

from psm.synthetic.world import FAMILIES

SPLITS = Path(__file__).parents[1] / "splits"


@pytest.fixture(scope="module")
def splits():
    return {
        n: json.loads((SPLITS / f"3rscan_{n}.json").read_text())
        for n in ("dev", "heldout", "heldout_v3", "repro")
    }


def test_no_3rscan_visit_is_in_two_splits(splits):
    visits = {n: [v for r in s["rooms"] for v in r["visits"]] for n, s in splits.items()}
    everything = [v for group in visits.values() for v in group]
    assert len(everything) == len(set(everything))


def test_split_sizes_are_the_approved_ones(splits):
    assert {n: len(s["rooms"]) for n, s in splits.items()} == {
        "dev": 12,
        "heldout": 20,
        "heldout_v3": 20,
        "repro": 27,
    }


def test_synthetic_layouts_and_appearances_share_nothing():
    assert set(FAMILIES) == {"dev", "heldout", "heldout_v3"}
    for one, other in combinations(FAMILIES.values(), 2):
        for part in ("rooms", "shapes", "bins", "hues", "textures"):
            assert not set(getattr(one, part)) & set(getattr(other, part)), part
        assert min(abs(a - b) for a in one.hues for b in other.hues) > 0.05
