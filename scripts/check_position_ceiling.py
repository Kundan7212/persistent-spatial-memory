"""If identity were perfect, how often would a 'last seen' answer be within tolerance?

Takes the box of the right object in the frame where it was truly last seen and compares the
position every system would read from it with the true one. Reads ground truth; development only.
Usage: python scripts/check_position_ceiling.py DATA_DIR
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
    frames = {
        f.frame_id: f for f in AsOfStore(read_room(data / "obs" / room)[0]).view(np.inf).frames
    }
    out = []
    for q, label in asked:
        a, want = q["box_a"], label["truth"]
        oid = truth.boxes[a["frame_id"]][a["box_id"]]
        frame = frames[want["frame_id"]]
        name = {o: b for b, o in truth.boxes[frame.frame_id].items()}.get(oid)
        if name is None:
            out.append((np.nan, 0.0))
            continue
        found = detect_box(frame, next(b for b in frame.boxes if b.box_id == name), *frame.images())
        k = truth.objects[oid].at(want["t"])
        p = np.array(truth.objects[oid].placements[k].points)
        size = float(np.linalg.norm(np.ptp(p, axis=0)))
        error = np.inf if found is None else np.linalg.norm(found.position - want["position"])
        out.append((float(error), size))
    return out


if __name__ == "__main__":
    data = Path(sys.argv[1])
    labels = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
    rooms = {}
    for q in read_jsonl(data / "queries.jsonl"):
        if q["type"] == "last_seen" and labels[q["query_id"]]["supported"]:
            rooms.setdefault(q["room"], []).append((q, labels[q["query_id"]]))
    with ProcessPoolExecutor(4) as pool:
        rows = np.array(
            [x for r in pool.map(one, [(data, r, v) for r, v in rooms.items()]) for x in r]
        )
    print(
        f"{len(rows)} answerable 'last seen' queries; box not found: {np.isnan(rows[:, 0]).sum()}"
    )
    rows = rows[~np.isnan(rows[:, 0])]
    for low, high in ((0, 99), (0, 0.5), (0.5, 1), (1, 2), (2, 99)):
        e = rows[(rows[:, 1] >= low) & (rows[:, 1] < high), 0]
        if len(e):
            print(
                f"object diagonal {low}-{high} m: n={len(e):3d}  median {np.median(e):.2f} m  "
                + "  ".join(f"within {t} m {100 * np.mean(e <= t):.0f}%" for t in (0.1, 0.25, 0.5))
            )
