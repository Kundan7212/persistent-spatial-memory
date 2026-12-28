"""Fairer development numbers: every room is answered with weights fitted on the other rooms.

The thresholds and rules were still chosen while looking at all development rooms, so this removes
one kind of self-flattery and not all of it. Only the held-out rooms can do that.
Confidences are the systems' own, without calibration: scripts/fit_decision.py starts from them.
Usage: python scripts/leave_one_room_out.py CONFIG DATA_DIR LEFT_OUT_JSON OUTPUT_DIR
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from psm.cli import read_config, settings_of
from psm.eval.report import write_report
from psm.runner import load_questions, run_room


def one(job):
    folder, questions, names, settings = job
    return run_room(folder, questions, names, settings)[0]


if __name__ == "__main__":
    config, data = read_config(Path(sys.argv[1])), Path(sys.argv[2])
    left_out, out = json.loads(Path(sys.argv[3]).read_text()), Path(sys.argv[4])
    config.pop("decision", None)
    names, jobs = config["systems"], []
    for room, questions in load_questions(data / "queries.jsonl").items():
        mine = config | {"memory": config["memory"] | {"weights": left_out[room]}}
        jobs.append((data / "obs" / room, questions, names, settings_of(mine)))
    with ProcessPoolExecutor(6) as pool:
        done = list(pool.map(one, jobs))
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        lines = [a.record() + "\n" for answers in done for a in answers[name]]
        (out / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")
    write_report(data, out, config["scoring"])
    print((out / "table.md").read_text())
