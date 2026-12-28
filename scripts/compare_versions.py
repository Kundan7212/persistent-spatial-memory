"""What a change of the limits did: two sets of decided answers to the same questions.

For every system: the shares under the old and the new limits, and the difference with a 95%
interval, resampling whole rooms. The middle column is the old rule made stricter until it answers
as many questions as the new one, so that "declines better" can be told from "declines more".
Usage: python scripts/compare_versions.py CONFIG DATA_DIR OLD_RUN NEW_RUN
"""

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from psm.cli import read_config
from psm.eval.report import judge_run

SAMPLES = 10_000  # EVAL_PROTOCOL section 7
SHARES = ("answered", "right", "correct 'unknown'", "needless 'unknown'")


def counts(rows, names):
    """Per room: the numerators and denominators of SHARES."""
    out = np.zeros((len(names), len(SHARES), 2))
    for r in rows:
        said = r.answered
        out[names.index(r.room)] += (
            (said, 1),
            (said and r.correct, said),
            (not said and not r.supported, not r.supported),
            (not said and r.supported, r.supported),
        )
    return out


def shares(table, draws):
    top, bottom = np.moveaxis(table[draws].sum(axis=1), -1, 0)
    return 100 * top / np.maximum(bottom, 1)


def stricter(rows, answered):
    """The same answers, only the surest given."""
    usable = sorted((r for r in rows if r.has_guess), key=lambda r: (-r.confidence, r.query_id))
    given = {r.query_id for r in usable[:answered]}
    return [replace(r, answered=r.query_id in given) for r in rows]


if __name__ == "__main__":
    config, data, *runs = read_config(Path(sys.argv[1])), *map(Path, sys.argv[2:5])
    old, new = (judge_run(data, run, config["scoring"]) for run in runs)
    names = sorted({r.room for r in new["ours"]})
    rng = np.random.default_rng(config["scoring"]["seed"])
    draws = np.r_[[np.arange(len(names))], rng.integers(len(names), size=(SAMPLES, len(names)))]
    print(f"{len(names)} rooms, {SAMPLES} resamples, 95% intervals, percent and points")
    print("| System | Share | Old limit | Old, made as strict | New limits | New minus as strict |")
    print("| --- | --- | --- | --- | --- | --- |")
    for name, rows in new.items():
        for a, b in zip(old[name], rows, strict=True):
            assert (a.query_id, a.correct, a.confidence) == (b.query_id, b.correct, b.confidence)
        same = stricter(old[name], sum(r.answered for r in rows))
        before, strict, after = (shares(counts(r, names), draws) for r in (old[name], same, rows))
        for i, share in enumerate(SHARES):
            low, high = np.percentile((after - strict)[1:, i], [2.5, 97.5])
            print(
                f"| {name} | {share} | {before[0, i]:.1f} | {strict[0, i]:.1f} | {after[0, i]:.1f}"
                f" | {(after - strict)[0, i]:+.1f} ({low:+.1f} to {high:+.1f}) |"
            )
