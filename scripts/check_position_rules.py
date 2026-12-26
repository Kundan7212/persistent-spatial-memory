"""Evidence for decision D19: how should a 'last seen' position be judged?

For every answerable query, take the frame where the object was truly last seen. Which boxes in it
would be accepted as the answer: the right object, and wrongly, other objects?
Reads ground truth; development rooms only.
Usage: python scripts/check_position_rules.py DATA_DIR
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room
from psm.perception import detect_box
from psm.store import AsOfStore


def one(job):
    data, room, asked = job
    truth = load_truth(data / "truth" / f"{room}.json")
    view = AsOfStore(read_room(data / "obs" / room)[0]).view(np.inf)
    out = []
    for q, label in asked:
        want, a = label["truth"], q["box_a"]
        thing = truth.objects[truth.boxes[a["frame_id"]][a["box_id"]]]
        points = np.array(thing.placements[thing.at(want["t"])].points)
        low, high = points.min(axis=0), points.max(axis=0)
        frame = view.frame(want["frame_id"])
        images = frame.images()
        for b in frame.boxes:
            right = truth.boxes[frame.frame_id][b.box_id] == truth.boxes[a["frame_id"]][a["box_id"]]
            found = detect_box(frame, b, *images)
            to_center = to_box = np.inf
            if found is not None:
                x = found.position
                to_center = np.linalg.norm(x - np.array(want["position"]))
                to_box = np.linalg.norm(np.maximum(0, np.maximum(low - x, x - high)))
            out.append((right, np.linalg.norm(high - low), to_center, to_box))
    return out


if __name__ == "__main__":
    data = Path(sys.argv[1])
    labels = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
    rooms = {}
    for q in read_jsonl(data / "queries.jsonl"):
        if q["type"] == "last_seen" and labels[q["query_id"]]["supported"]:
            rooms.setdefault(q["room"], []).append((q, labels[q["query_id"]]))
    with ProcessPoolExecutor(4) as pool:
        done = pool.map(one, [(data, r, v) for r, v in rooms.items()])
        rows = np.array([x for part in done for x in part], dtype=float)
    right, other = rows[rows[:, 0] == 1], rows[rows[:, 0] == 0]
    print(f"{len(right)} answerable 'last seen' queries, {len(other)} other boxes in those frames")
    for low, high in ((0, 99), (0, 0.5), (0.5, 1), (1, 2), (2, 99)):
        r, w = (x[(x[:, 1] >= low) & (x[:, 1] < high)] for x in (right, other))
        if not len(r) or not len(w):
            continue
        print(f"object diagonal {low}-{high} m, {len(r)} queries: accepted if")
        for column, name, limits in (
            (2, "of the centre", (0.1, 0.25, 0.5)),
            (3, "of the true box", (0.0, 0.05, 0.1, 0.25)),
        ):
            for limit in limits:
                yes, no = (100 * np.mean(x[:, column] <= limit) for x in (r, w))
                print(
                    f"  within {limit:<4} m {name:15s}  right {yes:3.0f}%   other object {no:3.0f}%"
                )
