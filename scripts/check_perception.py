"""Development check: how good are the shared detections? Reads ground truth; no system uses it.

Usage: python scripts/check_perception.py data/synthetic/dev
"""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from psm.eval.truth import load_truth
from psm.io import read_room
from psm.perception import Perceiver, appearance_distance
from psm.store import AsOfStore
from psm.systems import Settings

ROOMS, PAIRS = 6, 6000

data, gate = Path(sys.argv[1]), Settings().appearance_gate
rng = np.random.default_rng(0)
looks, errors = defaultdict(list), defaultdict(list)
missing = total = 0
for folder in sorted((data / "obs").iterdir())[:ROOMS]:
    log, _ = read_room(folder)
    truth, perceive, found = load_truth(data / "truth" / f"{folder.name}.json"), Perceiver(), []
    for frame in AsOfStore(log).view(float("inf")).frames:
        got = {d.box_id: d for d in perceive(frame)}
        for box, oid in truth.boxes[frame.frame_id].items():
            total += 1
            if box not in got:
                missing += 1
                continue
            found.append((oid, got[box]))
            true = truth.objects[oid]
            errors[true.label].append(np.linalg.norm(got[box].position - true.center(frame.t)))
    for i, j in rng.integers(len(found), size=(PAIRS, 2)):
        (a, x), (b, y) = found[i], found[j]
        same_look = truth.objects[a].look == truth.objects[b].look
        kind = "same object" if a == b else "look-alike" if same_look else "different look"
        looks[kind].append(appearance_distance(x, y))
print(f"{ROOMS} rooms; boxes with no usable depth: {missing} of {total}")
print(f"Appearance distance between random pairs (matching gate {gate}):")
for kind, v in sorted(looks.items()):
    inside = np.mean(np.array(v) <= gate)
    print(f"  {kind:15s} n={len(v):6d}  median {np.median(v):.2f}  inside gate {100 * inside:.0f}%")
print("Distance from reported position to true object centre (m):")
for kind, v in sorted(errors.items()):
    print(
        f"  {kind:5s} n={len(v):5d}  median {np.median(v):.2f}  90th pct {np.percentile(v, 90):.2f}"
    )
