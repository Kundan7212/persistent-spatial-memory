"""How many real boxes do not show their object? Changes nothing.

Boxes are drawn from the scanned model of a room. Something the scan does not contain, such as a
door that stood differently, can hide an object that still gets a box. For every box with depth:
the median distance from the points our perception takes from it to the true surface of its object.
Usage: python report/box_check.py DATA > OUT
"""

import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room
from psm.perception import Perceiver
from psm.store import AsOfStore

LIMITS = (0.25, 0.5, 1.0)  # metres


def room_of(job):
    data, room = job
    truth, look = load_truth(data / "truth" / f"{room}.json"), Perceiver()
    trees, far = {}, {}
    for frame in AsOfStore(read_room(data / "obs" / room)[0]).view(float("inf")).frames:
        for d in look(frame):
            name = truth.boxes[frame.frame_id][d.box_id]
            place = next(p for p in truth.objects[name].placements if p.t0 <= frame.t <= p.t1)
            key = (name, place.t0)
            if key not in trees:
                trees[key] = cKDTree(np.array(place.points))
            far[(frame.frame_id, d.box_id)] = float(np.median(trees[key].query(d.points)[0]))
    return room, far


def main():
    data = Path(sys.argv[1])
    questions = list(read_jsonl(data / "queries.jsonl"))
    rooms = sorted({q["room"] for q in questions})
    with ProcessPoolExecutor(3) as pool:
        far = {
            k: v
            for _, found in pool.map(room_of, [(data, r) for r in rooms])
            for k, v in found.items()
        }
    print(f"{len(rooms)} rooms, {len(far)} boxes with depth\n")
    print("| Median distance to the object's true surface | Boxes | Questions asking about one |")
    print("| --- | --- | --- |")
    for limit in LIMITS:
        bad = {k for k, v in far.items() if v > limit}
        asked = Counter(
            any((q[b]["frame_id"], q[b]["box_id"]) in bad for b in ("box_a", "box_b") if q[b])
            for q in questions
        )
        share = 100 * len(bad) / len(far)
        print(f"| over {limit} m | {len(bad)} ({share:.1f}%) | {asked[True]} of {len(questions)} |")


if __name__ == "__main__":
    main()
