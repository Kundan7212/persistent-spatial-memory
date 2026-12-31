"""After the run (D52, rule 23): is it the method, or what it had learned in other rooms?

    python robot/refit.py CONFIG DATA OUT
    PSM_LOOKS=1 python robot/refit.py CONFIG DATA OUT      the same with a learned look (rule 28)

Each robot room is answered again with everything that was learned or tuned for a system taken from
the other robot room: the weights of ours, by the same fit as always (report/left_out.py), and the
settings of the two rivals, the best of both grids of scripts/tune_rivals.py. The rest stays frozen,
calibration and thresholds too, so only the best guesses are worth comparing.

Reads the truth of the other room, and was made because the run went badly. So it explains the
result; it is no test result, and the submitted method keeps its weights.
With PSM_LOOKS=1 the vectors of report/box_features.py are added as in D47 (report/features.py): for
ours one more input beside colour and size, for the two maps in place of the colours.
"""

import itertools
import json
import multiprocessing
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import features  # adds the look to the models of ours if asked, so it comes before the fit
import fit_identity as fi
import records
import table
import tune_rivals
from left_out import fit_left_out

from psm.cli import read_config, settings_of
from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.io import read_room
from psm.perception import Perceiver
from psm.rivals import GreedyMap, PersistenceMap
from psm.runner import answer_all, load_questions, run_room

LOOKS = bool(os.environ.get("PSM_LOOKS"))  # also set in the worker processes

# Both grids of scripts/tune_rivals.py in one. Set here, so that the worker processes see it too.
tune_rivals.GREEDY = [
    {"near": n, "similar": s}
    for n, s in itertools.product((0.025, 0.05, 0.1), (0.6, 0.75, 0.9, 1.1, 1.3, 1.5))
]
tune_rivals.PERSISTENCE = [
    {"place": p, "similar": s, "survive": v}
    for p, s, v in itertools.product(
        (0.25, 0.5, 1.0, 2.0, 4.0), (0.3, 0.5, 0.7, 0.9, 1.1), (0.8, 0.95, 0.99)
    )
]
if LOOKS:
    tune_rivals.Perceiver = features.WithFeatures
GRIDS = {GreedyMap.name: tune_rivals.GREEDY, PersistenceMap.name: tune_rivals.PERSISTENCE}


def best_settings(config, data, rooms, tried, work):
    """For every room and rival, the setting with the lowest AURC, which needs no threshold."""
    best, first = {r: {} for r in rooms}, 0
    for name, grid in GRIDS.items():
        areas = []
        for i in range(len(grid)):
            lines = [line for room in tried for line in room[first + i]]
            (work / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")
            rows = judge_run(data, work, config["scoring"])[name]
            areas.append([metrics([q for q in rows if q.room == r])["aurc"] for r in rooms])
        for k, room in enumerate(rooms):
            best[room][name] = grid[min(range(len(grid)), key=lambda i: areas[i][k])]
        (work / f"predictions_{name}.jsonl").unlink()
        first += len(grid)
    return best


def answers(job):
    config, folder, questions = job
    if not LOOKS:
        return run_room(folder, questions, config["systems"], settings_of(config))[0]
    log, settings, plain = read_room(folder)[0], settings_of(config), Perceiver()
    both, alone = features.WithFeatures(keep_colours=True), features.WithFeatures()
    given = {"ours": both, "single_hypothesis": both, **dict.fromkeys(GRIDS, alone)}
    return {
        name: answer_all(name, log, questions, settings, given.get(name, plain))
        for name in config["systems"]
    }


def main(config_file, data, out):
    config, data, out = read_config(Path(config_file)), Path(data), Path(out)
    questions = load_questions(data / "queries.jsonl")
    one, two = rooms = sorted(questions)
    out.mkdir(parents=True)
    raw = {k: v for k, v in config.items() if k != "decision"}
    with ProcessPoolExecutor(2, multiprocessing.get_context("spawn")) as pool:
        found = list(pool.map(fi.room_examples, [(data, r, True) for r in rooms]))
        weights = [fi.as_json(*w) for w in fit_left_out(found, pool)]  # each without its room
        jobs = [(raw, data / "obs" / r, questions[r]) for r in rooms]
        best = best_settings(config, data, rooms, list(pool.map(tune_rivals.one, jobs)), out)
        used = {
            room: {
                "memory": config["memory"] | {"weights": w},
                "rivals": config["rivals"] | best[other],
            }
            for room, other, w in ((one, two, weights[0]), (two, one, weights[1]))
        }
        jobs = [(config | used[r], data / "obs" / r, questions[r]) for r in rooms]
        done = list(pool.map(answers, jobs))
    for name in config["systems"]:
        lines = [a.record() + "\n" for room in done for a in room[name]]
        (out / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")
    info = {"config": config, "from_the_other_room": used}
    (out / "run.json").write_text(json.dumps(info, indent=1) + "\n", newline="\n")
    if LOOKS:
        used = {}  # robot/show.py does not know the look
    for room, own in used.items():  # to look at one room with these settings, as robot/show.py does
        lines = yaml.safe_dump(config | own, sort_keys=False)
        (out / f"{room}.yaml").write_text(lines, newline="\n")
    records.export(Path(config_file), data, out)
    table.main(data, out)


if __name__ == "__main__":
    main(*sys.argv[1:])
