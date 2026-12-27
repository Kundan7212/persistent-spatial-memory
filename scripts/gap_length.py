"""Accuracy by how long ago the asked object was boxed, from saved answers.

The gap of a "same object?" question lies between its two boxes. For the other questions it runs
from the older box to the question. 3RScan has no clock, so gaps are counted in visits there.
Usage: python scripts/gap_length.py CONFIG DATA_DIR RUN_DIR
"""

import sys
from pathlib import Path

import numpy as np

from psm.cli import read_config
from psm.eval.report import judge_run
from psm.eval.score import accuracy_at
from psm.io import read_jsonl, read_room
from psm.store import AsOfStore

SHOWN = ["last_sighting", "greedy_map", "persistence_map", "ours", "single_hypothesis"]
SHORT = 5.0  # seconds

if __name__ == "__main__":
    config, data, run = read_config(Path(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3])
    clock = config["data"].get("source") != "3rscan"
    when = {}
    for folder in sorted((data / "obs").iterdir()):
        for f in AsOfStore(read_room(folder)[0]).view(float("inf")).frames:
            when[f.frame_id] = (f.t, f.visit)
    group = {}
    for q in read_jsonl(data / "queries.jsonl"):
        boxes = [when[q[k]["frame_id"]] for k in ("box_a", "box_b") if q.get(k)]
        start = min(boxes)
        end = max(boxes) if q["type"] == "same_object" else None
        if end is None:
            now = max(v for f, v in when.items() if f.startswith(q["room"]) and v[0] <= q["t"])
            end = (q["t"], now[1])
        visits = end[1] - start[1]
        if visits:
            name = "1 visit later" if visits == 1 else "2 or more visits later"
        elif clock:
            name = f"same visit, {'up to' if end[0] - start[0] <= SHORT else 'over'} {SHORT:g} s"
        else:
            name = "same visit"
        group[q["query_id"]] = name
    judged = judge_run(data, run, config["scoring"])
    names = sorted(set(group.values()), key=lambda n: (not n.startswith("same"), "over" in n, n))
    print("| Gap | Questions | Answerable | System | Answered | Accuracy of answers | At 80% |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for name in names:
        for system in SHOWN:
            rows = [r for r in judged[system] if group[r.query_id] == name]
            given, at = [r.correct for r in rows if r.answered], accuracy_at(rows, 0.8)
            cells = [f"{100 * len(given) / len(rows):.1f}%"]
            cells.append(f"{100 * np.mean(given):.1f}%" if given else "-")
            cells.append("-" if at is None else f"{100 * at:.1f}%")
            able = f"{100 * np.mean([r.supported for r in rows]):.0f}%"
            print(f"| {name} | {len(rows)} | {able} | {system} | {' | '.join(cells)} |")
