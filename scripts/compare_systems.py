"""One system against every other: differences with 95% intervals, resampling whole rooms.

Covers accuracy at 80% coverage and AURC, which the results tables give without intervals.
Usage: python scripts/compare_systems.py CONFIG DATA_DIR RUN_DIR SYSTEM
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from psm.cli import read_config
from psm.eval.report import judge_run
from psm.eval.score import accuracy_at, aurc

SAMPLES = 10_000  # EVAL_PROTOCOL section 7


def scores(job):
    rooms, draws = job
    out = []
    for draw in draws:
        rows = [r for i in draw for r in rooms[i]]
        at_80 = accuracy_at(rows, 0.8)
        out.append((np.nan if at_80 is None else at_80, aurc(rows)))
    return np.array(out, dtype=float)


if __name__ == "__main__":
    config, data, run, ours = read_config(Path(sys.argv[1])), *map(Path, sys.argv[2:4]), sys.argv[4]
    judged = judge_run(data, run, config["scoring"])
    names = sorted({r.room for r in judged[ours]})
    rooms = {n: [[r for r in rows if r.room == k] for k in names] for n, rows in judged.items()}
    rng = np.random.default_rng(config["scoring"]["seed"])
    draws = [np.arange(len(names)), *rng.integers(len(names), size=(SAMPLES, len(names)))]
    with ProcessPoolExecutor(4) as pool:
        found = dict(
            zip(rooms, pool.map(scores, [(r, draws) for r in rooms.values()]), strict=True)
        )
    print(f"{ours} minus the other system, {len(names)} rooms, {SAMPLES} resamples, 95% intervals")
    print("| Other system | Its accuracy at 80% | Difference, points | Its AURC | Difference |")
    print("| --- | --- | --- | --- | --- |")
    for name, v in found.items():
        gap = found[ours] - v
        if name == ours or np.isnan(v[0]).any():
            continue
        (a, c), (d, e) = np.nanpercentile(gap[1:], [2.5, 97.5], axis=0).T
        print(
            f"| {name} | {100 * v[0, 0]:.1f}% | {100 * gap[0, 0]:+.1f} ({100 * a:+.1f} to "
            f"{100 * c:+.1f}) | {v[0, 1]:.3f} | {gap[0, 1]:+.3f} ({d:+.3f} to {e:+.3f}) |"
        )
