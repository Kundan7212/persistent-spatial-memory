"""Small hand-built rooms and one tiny generated dataset shared by the tests."""

from pathlib import Path

import numpy as np
import pytest
import yaml

from psm.eval.make_queries import make_queries
from psm.schema import Box, Frame
from psm.synthetic.generate import generate
from psm.systems import Settings

ROOT = Path(__file__).parents[1]
# Fixed copy of plausible weights, so that refitting them cannot change what these tests check.
WEIGHTS = {
    "piece": [2.8, 2.1, -3.2, -1.7, -1.1, 0.0, 0.0, -0.4],
    "still": [4.0, 4.0, -0.5, -1.0, -1.6, -0.5, -0.3, 0.0, -1.2],
    "moved": [-3.0, -1.0, -0.5, -1.0, 0.0, 0.8, -2.0, 3.0],
    "new": [0.6],
    "box": [2.3, -1.5, 1.2],
}
SETTINGS = Settings(memory={"weights": WEIGHTS})
K = np.array([[100.0, 0, 50], [0, 100, 40], [0, 0, 1]])


def flat_images(depth=2.0, rgb=(200, 30, 30), shape=(80, 100)):
    color = np.full((*shape, 3), rgb, np.uint8)
    return lambda: (color, np.full(shape, depth, np.float32))


def make_frame(name="f0", t=0.0, visit=0, boxes=(), load=None, pose=None):
    return Frame(
        name,
        t,
        visit,
        K,
        K,
        np.eye(4) if pose is None else pose,
        tuple(boxes),
        load or flat_images(),
    )


@pytest.fixture
def frame():
    return make_frame


@pytest.fixture
def box():
    return Box("b1", (30.0, 20.0, 70.0, 60.0))


@pytest.fixture(scope="session")
def scene_config():
    return yaml.safe_load((ROOT / "configs/synthetic_dev.yaml").read_text())


@pytest.fixture(scope="session")
def tiny(tmp_path_factory, scene_config):
    """Two rooms, two visits, low resolution: enough to exercise every step quickly."""
    scene = scene_config["data"]["scene"] | {
        "visits": 2,
        "seconds": 10,
        "width": 160,
        "height": 120,
        "focal": 130,
        "min_pixels": 100,
    }
    out = tmp_path_factory.mktemp("tiny")
    generate(out, "dev", 2, scene, seed=5, workers=1)
    make_queries(out, per_type=8, seed=3, workers=1)
    return out
