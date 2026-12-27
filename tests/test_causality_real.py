"""The causality test on real rooms, with the frozen settings. Skipped where 3RScan is not present.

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

DATA, RUN = Path("data/3rscan/dev"), Path("runs/phase4_3rscan_dev")


@pytest.mark.skipif(not (DATA / "queries.jsonl").exists(), reason="needs the 3RScan rooms")
@pytest.mark.parametrize("room", ["rio_dev_03", "rio_dev_07", "rio_dev_10"])
def test_committed_answers_do_not_depend_on_later_frames(room):
    settings = settings_of(read_config(Path("configs/3rscan_dev.yaml")))
    frames = read_room(DATA / "obs" / room)[0]._frames
    early = [
        q for q in load_questions(DATA / "queries.jsonl")[room] if q.t < frames[len(frames) // 2].t
    ]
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
            saved = {a["query_id"]: a for a in read_jsonl(RUN / f"predictions_{name}.jsonl")}
            for log in (past, past + nonsense):
                found = json.loads(answer_one(name, ObservationLog(log), q, settings).record())
                assert found == saved[q.query_id], (name, q.query_id)
