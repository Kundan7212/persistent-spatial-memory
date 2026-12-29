"""When should ours say "unknown"? Two checks of its threshold, not part of the method (D49).

The submitted method has one threshold, set so that 90% of all given answers are right.
  one per type                every type gets a threshold of its own, by the same rule
  as many as the first gave   only the surest answers, as many as the first version gave on the same
                              questions: is the present one worse at saying "unknown", or bolder?
Curves and the order of the answers stay as they are. Development rooms, saved answers.
Usage: python report/per_type.py > runs/v3_clean_facts/per_type.txt
"""

import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from fit_decision import left_out

from psm.cli import read_config
from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.io import read_jsonl

TYPES = {
    "same_object": "same object?",
    "left_right": "left or right?",
    "last_seen": "last seen?",
}


FIRST = "runs/phase4_{}_leave_one_out"  # the first version on the same rooms and questions
SAMPLES = 10_000


def surest(rows, number):
    """The same answers, only the surest given."""
    guessed = sorted((r for r in rows if r.has_guess), key=lambda r: (-r.confidence, r.query_id))
    given = {r.query_id for r in guessed[:number]}
    return [replace(r, answered=r.query_id in given) for r in rows]


def gaps(rows, first, seed):
    """Differences in the share right, correct and needless "unknown", with 95% intervals."""
    names = sorted({r.room for r in rows})
    draws = np.random.default_rng(seed).integers(len(names), size=(SAMPLES, len(names)))
    draws = np.r_[[np.arange(len(names))], draws]
    shares = []
    for found in (rows, first):
        counts = np.zeros((len(names), 3, 2))
        for r in found:
            said, known = r.answered, r.supported
            counts[names.index(r.room)] += (
                (said and r.correct, said),
                (not said and not known, not known),
                (not said and known, known),
            )
        top, bottom = np.moveaxis(counts[draws].sum(axis=1), -1, 0)
        shares.append(100 * top / bottom)
    gap = shares[0] - shares[1]
    low, high = np.percentile(gap[1:], [2.5, 97.5], axis=0)
    return [f"{m:+.1f} ({a:+.1f} to {b:+.1f})" for m, a, b in zip(gap[0], low, high, strict=True)]


def judged(data, answers, scoring):
    with tempfile.TemporaryDirectory() as folder:
        lines = [json.dumps(a) + "\n" for a in answers]
        (Path(folder) / "predictions_ours.jsonl").write_text("".join(lines), newline="\n")
        return judge_run(data, Path(folder), scoring)["ours"]


if __name__ == "__main__":
    print("Ours on development rooms, each room decided by values fitted on the other rooms.\n")
    print(
        "| Rooms | Limit | Question | Answered | Right | Correct 'unknown' | Needless 'unknown' |"
    )
    print("| --- " * 7 + "|")
    against = []
    for tier in sys.argv[1:] or ("3rscan", "synthetic"):
        config, data = read_config(Path(f"configs/{tier}_dev.yaml")), Path(f"data/{tier}/dev")
        raw = read_jsonl(Path(f"runs/v3_clean_raw_{tier}/predictions_ours.jsonl"))
        queries = read_jsonl(data / "queries.jsonl")
        right = {r.query_id: r.correct for r in judged(data, raw, config["scoring"])}
        kind = {q["query_id"]: q["type"] for q in queries}
        own = []
        for t in TYPES:
            answers = [a for a in raw if kind[a["query_id"]] == t]
            own += left_out(answers, [q for q in queries if q["type"] == t], right)[0]
        present = judged(data, left_out(raw, queries, right)[0], config["scoring"])
        first = judge_run(data, Path(FIRST.format(tier)), config["scoring"])["ours"]
        for limit, rows in (
            ("one for all", present),
            ("one per type", judged(data, own, config["scoring"])),
            ("as many as the first gave", surest(present, sum(r.answered for r in first))),
        ):
            if limit.startswith("as many"):
                against.append((tier, *gaps(rows, first, config["scoring"]["seed"])))
            for t, name in {"": "all", **TYPES}.items():
                m = metrics([r for r in rows if not t or r.type == t])
                keys = ("coverage", "selective_accuracy", "correct_abstention", "missed_answers")
                cells = ["-" if m[k] is None else f"{100 * m[k]:.1f}%" for k in keys]
                print(f"| {tier} | {limit} | {name} | " + " | ".join(cells) + " |")
    print(
        "\nAs many answers as the first version gave: present minus first, points, 95% intervals\n"
    )
    print("| Tier | Right | Correct 'unknown' | Needless 'unknown' |\n| --- | --- | --- | --- |")
    for cells in against:
        print("| " + " | ".join(cells) + " |")
