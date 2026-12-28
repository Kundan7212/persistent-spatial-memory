"""Development sweep of the rules in our method that were chosen by hand, one change at a time.

Usage: python scripts/sweep_memory.py CONFIG DATA_DIR WORK_DIR
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import psm.memory.identity as identity
import psm.memory.system as system
from psm.cli import read_config, settings_of
from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.io import read_room
from psm.perception import Perceiver
from psm.runner import answer_all, load_questions

USED = {"FAINT": identity.FAINT, "LIKELY": identity.LIKELY, "ALIKE": system.ALIKE}
USED |= {"hops": identity.HOPS, "beam": identity.MemorySettings({}).beam}
CHANGES = [
    {},
    {"hops": 1},
    {"LIKELY": -1.0},
    {"LIKELY": 1.0},
    {"FAINT": -4.0},
    {"FAINT": -2.0},
    {"ALIKE": -3.5},
    {"ALIKE": -1.5},
    {"ALIKE": 99.0},  # nothing later is ever taken for the same object
    {"beam": 1},
    {"beam": 30},
]


def one(job):
    config, folder, questions = job
    log, perceive, out = read_room(folder)[0], Perceiver(), []
    for change in CHANGES:
        now = USED | change
        identity.FAINT, identity.LIKELY, system.ALIKE = now["FAINT"], now["LIKELY"], now["ALIKE"]
        own = {k: now[k] for k in ("hops", "beam")}
        settings = settings_of(config | {"memory": config["memory"] | own})
        out.append(
            [a.record() + "\n" for a in answer_all("ours", log, questions, settings, perceive)]
        )
    return out


if __name__ == "__main__":
    config, data, work = read_config(Path(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3])
    rooms = load_questions(data / "queries.jsonl")
    jobs = [(config, data / "obs" / r, q) for r, q in rooms.items()]
    with ProcessPoolExecutor(5) as pool:
        done = list(pool.map(one, sorted(jobs, key=lambda j: str(j[1]))))
    print(f"used: {USED}")
    for i, change in enumerate(CHANGES):
        folder = work / f"sweep_{i}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "predictions_ours.jsonl").write_text(
            "".join(line for room in done for line in room[i]), newline="\n"
        )
        m = metrics(judge_run(data, folder, config["scoring"])["ours"])
        print(
            f"{change or 'as used'!s:18} answered {100 * m['coverage']:.1f}%, right "
            f"{100 * m['selective_accuracy']:.1f}%, right at 80% coverage "
            f"{100 * m['accuracy_at_80']:.1f}%, right 'unknown' "
            f"{100 * m['correct_abstention']:.1f}%, AURC {m['aurc']:.3f}"
        )
