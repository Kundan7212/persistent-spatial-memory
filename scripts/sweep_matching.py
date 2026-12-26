"""Choose the matching settings of one tier on its development rooms, by the rule in decision D18.

Usage: python scripts/sweep_matching.py CONFIG_YAML DATA_DIR WORK_DIR
Answers are produced without ground truth, saved, and then judged like any other run.
"""

import dataclasses
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import yaml

from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.io import read_room
from psm.perception import Perceiver
from psm.runner import answer_all, load_questions
from psm.store import AsOfStore
from psm.systems import Settings

SYSTEM = "last_sighting"
GATES, SCALES = (0.35, 0.5, 0.65, 0.8, 1.0), (0.5, 1.0, 2.0)


def one(job):
    folder, questions, grid = job
    log, _ = read_room(folder)
    perceive = Perceiver()
    for frame in AsOfStore(log).view(float("inf")).frames:
        perceive(frame)
    return [answer_all(SYSTEM, log, questions, s, perceive) for s in grid]


def main():
    config, data, work = yaml.safe_load(Path(sys.argv[1]).read_text()), *map(Path, sys.argv[2:4])
    base, rooms, seen = Settings(**config["matching"]), load_questions(data / "queries.jsonl"), {}

    def score(grid):
        # Largest rooms first, so that one of them does not start last.
        order = sorted(rooms, key=lambda r: -len(list((data / "obs" / r / "depth").iterdir())))
        with ProcessPoolExecutor(5) as pool:
            jobs = [(data / "obs" / r, rooms[r], grid) for r in order]
            done = dict(zip(order, pool.map(one, jobs), strict=True))
        for i, s in enumerate(grid):
            folder = work / f"gate{s.appearance_gate}_scale{s.distance_scale}"
            folder.mkdir(parents=True, exist_ok=True)
            lines = [a.record() + "\n" for r in rooms for a in done[r][i]]
            (folder / f"predictions_{SYSTEM}.jsonl").write_text("".join(lines), newline="\n")
            (folder / "run.json").write_text(json.dumps({"config": config}))
            rows = judge_run(data, folder, config["scoring"])[SYSTEM]
            seen[s] = m = metrics(rows)
            parts = [metrics([r for r in rows if r.type == t]) for t in
                     ("same_object", "left_right", "last_seen")]  # fmt: skip
            print(
                f"gate {s.appearance_gate:<4} scale {s.distance_scale:<3}  AURC {m['aurc']:.3f}"
                f"  (same {parts[0]['aurc']:.3f}, left/right {parts[1]['aurc']:.3f},"
                f" last seen {parts[2]['aurc']:.3f})  answered {100 * m['coverage']:.1f}%",
                flush=True,
            )

    def best():
        return min(seen, key=lambda s: seen[s]["aurc"])

    score([dataclasses.replace(base, appearance_gate=g) for g in GATES])
    gate = best().appearance_gate
    rest = [s for s in SCALES if s != base.distance_scale]
    score([dataclasses.replace(base, appearance_gate=gate, distance_scale=s) for s in rest])
    print(f"chosen: gate {best().appearance_gate}, distance scale {best().distance_scale}")


if __name__ == "__main__":
    main()
