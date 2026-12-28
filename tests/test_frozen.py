"""The held-out configs may differ from the development ones only in which rooms they use."""

import json
from pathlib import Path

import pytest
import yaml

from psm.cli import read_config
from psm.runner import SYSTEMS

ROOMS = {
    "3rscan": {"split", "prefix", "rooms", "raw"},
    "synthetic": {"split", "seed"},
}


@pytest.mark.parametrize("tier", ROOMS)
def test_held_out_settings_equal_development_settings(tier):
    dev, held = (read_config(Path(f"configs/{tier}_{s}.yaml")) for s in ("dev", "heldout"))
    a, b = dev.pop("data"), held.pop("data")
    assert dev == held
    assert {k for k in a | b if a.get(k) != b.get(k)} == ROOMS[tier]
    assert (a["split"], b["split"]) == ("dev", "heldout_v3")


@pytest.mark.parametrize("tier", ROOMS)
def test_frozen_file_names_the_settings_in_use(tier):
    frozen = yaml.safe_load(Path("configs/frozen.yaml").read_text())
    config = read_config(Path(f"configs/{tier}_heldout.yaml"))
    assert frozen["position_tolerance_m"] == config["scoring"]["box_margin"]
    assert set(config["systems"]) == set(SYSTEMS) == set(config["decision"])
    used = {n: d["threshold"] for n, d in config["decision"].items()}
    assert frozen["confidence_threshold"][tier] == used
    settled = {n: d.get("settled", 0.0) for n, d in config["decision"].items()}
    assert frozen["settled_threshold"][tier] == settled
    assert json.loads(Path(f"configs/decision_{tier}.json").read_text()) == config["decision"]
