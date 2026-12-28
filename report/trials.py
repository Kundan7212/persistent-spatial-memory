"""What was tried for the boxes of a real detector and did not reach its goal (D46).

Scores the saved raw answers in runs/v4_trials, development rooms only. Each room is decided by
weights, curves and limits fitted on the other rooms, the same for both systems. The code that made
the answers is at the tag v4-detector-trial; the box sets come from report/detector.py.
Usage: python report/trials.py > runs/v4_facts/trials.txt
"""

import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, "scripts")
from compare_systems import scores
from fit_decision import fit_system

from psm.cli import read_config
from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.io import read_jsonl

RUNS, SAMPLES = Path("runs/v4_trials"), 10_000
TRIALS = {  # what was changed -> the boxes used, saved answers, is it a ceiling?
    "Labelled boxes, for comparison": ("usual", "usual"),
    "Detector: curves and limits fitted on its boxes": ("detector", "refit_curves_only"),
    "Detector: also weights; a box inside another is no proof": ("detector", "inside_no_proof"),
    "One box per thing: weights, curves, limits fitted on them": ("single", "one_per_thing"),
    "One box per thing: also the detector's names": ("single", "one_per_thing_named"),
    "Ceiling: one box per thing, grouped by the truth": (
        "single",
        "perfect_grouping_one_per_thing",
    ),
    "Ceiling: labelled boxes, grouped by the truth": ("usual", "perfect_grouping_usual"),
}


def trial(job):
    kind, folder = job
    data, scoring = Path(f"data/3rscan/{kind}_boxes"), read_config(CONFIG)["scoring"]
    queries = read_jsonl(data / "queries.jsonl")
    with tempfile.TemporaryDirectory() as out:
        for name, rows in judge_run(data, RUNS / folder, scoring).items():
            right, settled = ({r.query_id: getattr(r, k) for r in rows} for k in KEYS)
            raw = read_jsonl(RUNS / folder / f"predictions_{name}.jsonl")
            decided = fit_system(raw, queries, right, settled)[0]
            lines = [json.dumps(a) + "\n" for a in decided]
            (Path(out) / f"predictions_{name}.jsonl").write_text("".join(lines))
        judged = judge_run(data, Path(out), scoring)
    found, rival = metrics(judged["ours"]), judged.get("persistence_map")
    if rival is None:
        return found, None, None
    rooms = sorted({r.room for r in rival})
    draws = np.random.default_rng(scoring["seed"]).integers(len(rooms), size=(SAMPLES, len(rooms)))
    ours, other = (
        scores(([[r for r in rows if r.room == k] for k in rooms], [np.arange(len(rooms)), *draws]))
        for rows in (judged["ours"], rival)
    )
    gap = 100 * (ours - other)[:, 0]
    return found, metrics(rival), (gap[0], *np.nanpercentile(gap[1:], [2.5, 97.5]))


CONFIG, KEYS = Path("configs/3rscan_dev.yaml"), ("correct", "supported")


def changed(before, after):
    """Of the same questions: how many best guesses of ours became right, and how many wrong."""
    data, scoring = Path("data/3rscan/single_boxes"), read_config(CONFIG)["scoring"]
    old, new = (judge_run(data, RUNS / f, scoring)["ours"] for f in (before, after))
    pairs = [(a.correct, b.correct) for a, b in zip(old, new, strict=True)]
    return len(pairs), pairs.count((False, True)), pairs.count((True, False))


if __name__ == "__main__":
    print("| Tried | At 80% | Answered | Right | Correct 'unknown' | HiPer-style at 80% | Lead |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    keys = ("accuracy_at_80", "coverage", "selective_accuracy", "correct_abstention")
    with ProcessPoolExecutor(4) as pool:
        for what, (own, rival, lead) in zip(TRIALS, pool.map(trial, TRIALS.values()), strict=True):
            cells = [f"{own[k]:.1%}" for k in keys]
            cells += (
                [f"{rival['accuracy_at_80']:.1%}", "{:+.1f} ({:+.1f} to {:+.1f})".format(*lead)]
                if rival
                else ["", ""]
            )
            print(f"| {what} | " + " | ".join(cells) + " |")
    print(
        "\nWith the names, of {} best guesses {} became right and {} wrong.".format(
            *changed("one_per_thing", "one_per_thing_named")
        )
    )
