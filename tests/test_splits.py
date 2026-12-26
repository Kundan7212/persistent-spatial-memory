import json
from pathlib import Path

import pytest

from psm.synthetic.world import FAMILIES

SPLITS = Path(__file__).parents[1] / "splits"


@pytest.fixture(scope="module")
def splits():
    return {
        n: json.loads((SPLITS / f"3rscan_{n}.json").read_text())
        for n in ("dev", "heldout", "repro")
    }


def test_no_3rscan_visit_is_in_two_splits(splits):
    visits = {n: [v for r in s["rooms"] for v in r["visits"]] for n, s in splits.items()}
    everything = [v for group in visits.values() for v in group]
    assert len(everything) == len(set(everything))


def test_split_sizes_are_the_approved_ones(splits):
    assert [len(splits[n]["rooms"]) for n in ("dev", "heldout", "repro")] == [12, 20, 27]


def test_synthetic_layouts_and_appearances_share_nothing():
    dev, held = FAMILIES["dev"], FAMILIES["heldout"]
    for part in ("rooms", "shapes", "bins", "hues", "textures"):
        assert not set(getattr(dev, part)) & set(getattr(held, part)), part
    assert min(abs(a - b) for a in dev.hues for b in held.hues) > 0.05
