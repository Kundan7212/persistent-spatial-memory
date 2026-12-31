"""The causality test on real rooms, with the frozen settings: three of 3RScan, skipped where its
data is not present, and the small clip of a robot in a kitchen, which is in the repository.

The committed answers were made with the whole recording on disk. Here the same question is asked of
a log that ends at t, and of one whose later frames are nonsense. Every byte must be equal.
"""

import json
import random
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from psm.cli import read_config, settings_of
from psm.io import read_jsonl, read_room
from psm.runner import SYSTEMS, answer_one, load_questions
from psm.schema import Box
from psm.store import ObservationLog

SCANNED = "configs/3rscan_dev.yaml", "data/3rscan/dev", "runs/v3_3rscan_dev"
ROBOT = "data_robot/config.yaml", "data_robot", "data_robot/expected"


@pytest.mark.parametrize(
    "config, data, run, room",
    [(*SCANNED, f"rio_dev_{n}") for n in ("03", "07", "10")] + [(*ROBOT, "robot_kitchen")],
    ids=lambda x: x if "_dev_" in x or x == "robot_kitchen" else "",
)
def test_committed_answers_do_not_depend_on_later_frames(config, data, run, room):
    if data == SCANNED[1] and not Path(data, "queries.jsonl").exists():
        pytest.skip("needs the 3RScan rooms")
    settings = settings_of(read_config(Path(config)))
    frames = read_room(Path(data) / "obs" / room)[0]._frames
    questions = load_questions(Path(data) / "queries.jsonl")[room]
    early = [q for q in questions if q.t < frames[len(frames) // 2].t]
    for q in random.Random(5).sample(early, 3):
        past = [f for f in frames if f.t <= q.t]
        nonsense = [
            replace(
                f,
                boxes=(Box("b100", (5.0, 5.0, 300.0, 200.0)),),
                world_from_camera=np.eye(4),
                load=past[0].load,
            )
            for f in frames
            if f.t > q.t
        ]
        assert nonsense
        for name in SYSTEMS:
            saved = {a["query_id"]: a for a in read_jsonl(Path(run) / f"predictions_{name}.jsonl")}
            for log in (past, past + nonsense):
                found = json.loads(answer_one(name, ObservationLog(log), q, settings).record())
                assert found == saved[q.query_id], (name, q.query_id)
