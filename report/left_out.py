"""Matching weights fitted without each development room, from a start that never saw it (D48).

scripts/fit_identity.py starts these fits at the weights of all rooms, to save time. Where the
search stopped at once, the room had not been left out. Here every fit starts from the simple first
fit on the other rooms and gets as many steps as the fit on all rooms. Development tables only: the
weights of the submitted method are those of all development rooms and stay as they are.
Usage: python report/left_out.py DATA_DIR OUT_JSON [sizes_as_measured]
"""

import json
import multiprocessing
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import fit_identity as fi

STEPS = 300  # as for the fit on all rooms


def fit_without(job):
    """Weights from the examples of all rooms but one."""
    found, i = job
    rest = [room for j, room in enumerate(found) if j != i]
    first = fi.fit_pairs([pairs for pairs, _ in rest])
    start = np.r_[np.concatenate([first[k] for k in fi.FEATURES]), 0.0]
    theta = fi.fit_choices([fi.Choices(c) for _, c in rest], start, start, STEPS)
    return theta, first["box"]


def fit_left_out(found, pool):
    return list(pool.map(fit_without, [(found, i) for i in range(len(found))]))


if __name__ == "__main__":
    data, out = Path(sys.argv[1]), Path(sys.argv[2])
    rooms = sorted(p.name for p in (data / "obs").iterdir())
    jobs = [(data, r, "sizes_as_measured" not in sys.argv) for r in rooms]
    with ProcessPoolExecutor(4, multiprocessing.get_context("spawn")) as pool:
        found = list(pool.map(fi.room_examples, jobs))
        weights = {r: fi.as_json(*w) for r, w in zip(rooms, fit_left_out(found, pool), strict=True)}
    out.write_text(json.dumps(weights, indent=1) + "\n", newline="\n")
