"""How fast does each system get worse when the input gets worse? Settings stay fixed.

synthetic: the development rooms are filmed again with one kind of noise changed. The rooms and
camera paths stay the same; misses and boxes change, so the questions are drawn again.
real: error is added to the camera poses of the development rooms at reading time, per frame and per
visit. Questions and labels stay the same. This is on top of the unknown error already there.
Usage: python scripts/robustness.py CONFIG DATA_DIR TEMP_DIR OUTPUT_TXT
"""

import copy
import json
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

from psm.cli import read_config, settings_of
from psm.eval.make_queries import make_queries
from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.io import read_room
from psm.perception import Perceiver
from psm.runner import answer_all, load_questions
from psm.store import AsOfStore, ObservationLog
from psm.synthetic.generate import generate, small_motion

SHOWN = ["last_sighting", "greedy_map", "persistence_map", "ours", "single_hypothesis"]
SYNTHETIC = [
    ("as developed", {}),
    ("no missed boxes", {"miss_rate": 0.0}),
    ("25% missed boxes", {"miss_rate": 0.25}),
    ("40% missed boxes", {"miss_rate": 0.40}),
    ("box edges off by 10%", {"box_jitter": 0.10}),
    ("box edges off by 20%", {"box_jitter": 0.20}),
    ("pose noise x3", {"pose_noise_m": 0.03, "pose_noise_deg": 0.9}),
    ("pose noise x6", {"pose_noise_m": 0.06, "pose_noise_deg": 1.8}),
    ("depth noise x3", {"depth_noise": 3.0}),
    ("depth noise x6", {"depth_noise": 6.0}),
]
REAL = [  # metres and degrees, per frame, then per visit after the first
    ("as recorded", (0, 0, 0, 0)),
    ("each frame 1 cm, 0.3 deg", (0.01, 0.3, 0, 0)),
    ("each frame 3 cm, 1 deg", (0.03, 1.0, 0, 0)),
    ("each visit 3 cm, 0.5 deg", (0, 0, 0.03, 0.5)),
    ("each visit 6 cm, 1 deg", (0, 0, 0.06, 1.0)),
]


def shaken(log, noise, seed):
    rng, shift, frames = np.random.default_rng(seed), {}, []
    for f in AsOfStore(log).view(float("inf")).frames:
        if f.visit not in shift:
            first = not shift
            shift[f.visit] = np.eye(4) if first else small_motion(noise[2], noise[3], rng)
        pose = shift[f.visit] @ f.world_from_camera @ small_motion(noise[0], noise[1], rng)
        frames.append(replace(f, world_from_camera=pose))
    return ObservationLog(frames)


def one(job):
    folder, questions, settings, noise, seed = job
    log, perceive = read_room(folder)[0], Perceiver()
    if any(noise):
        log = shaken(log, noise, seed)
    return {
        n: [a.record() + "\n" for a in answer_all(n, log, questions, settings, perceive)]
        for n in SHOWN
    }


def scores(config, data, noise, out):
    rooms = load_questions(data / "queries.jsonl")
    settings = settings_of(config)
    jobs = [(data / "obs" / r, q, settings, noise, i) for i, (r, q) in enumerate(rooms.items())]
    with ProcessPoolExecutor(5) as pool:
        done = list(pool.map(one, jobs))
    out.mkdir(parents=True, exist_ok=True)
    for n in SHOWN:
        lines = [line for room in done for line in room[n]]
        (out / f"predictions_{n}.jsonl").write_text("".join(lines), newline="\n")
    return {n: metrics(rows) for n, rows in judge_run(data, out, config["scoring"]).items()}


if __name__ == "__main__":
    config, data = read_config(Path(sys.argv[1])), Path(sys.argv[2])
    work, target = Path(sys.argv[3]), Path(sys.argv[4])
    real = config["data"].get("source") == "3rscan"
    text = [
        "| Input | System | Answered | Accuracy of answers | At 80% | Correct 'unknown' | AURC |"
    ]
    text.append("| --- | --- | --- | --- | --- | --- | --- |")
    for i, (name, change) in enumerate(REAL if real else SYNTHETIC):
        folder, noise = data, (0, 0, 0, 0)
        if real:
            noise = change
        elif change:
            d = copy.deepcopy(config["data"])
            folder = work / f"rooms_{i}"
            generate(folder, "dev", d["rooms"], d["scene"] | change, d["seed"], 5)
            q = config["queries"]
            make_queries(folder, q["per_type_per_room"], q["seed"], 5)
        for n, m in scores(config, folder, noise, work / f"answers_{i}").items():
            cells = [
                "-" if m[k] is None else f"{100 * m[k]:.1f}%"
                for k in ("coverage", "selective_accuracy", "accuracy_at_80", "correct_abstention")
            ]
            text.append(f"| {name} | {n} | {' | '.join(cells)} | {m['aurc']:.3f} |")
        if folder != data:
            shutil.rmtree(folder)  # made above, and rebuilt exactly by running this again
        target.write_text("\n".join(text) + "\n", newline="\n")
    print(json.dumps({"done": str(target)}))
