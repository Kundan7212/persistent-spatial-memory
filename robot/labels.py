"""Which questions can the pictures of the robot settle? (docs/DECISIONS.md D52, rule 18)

    python robot/labels.py DATA            writes DATA/truth/labels.jsonl again, keeps the old one
    python robot/labels.py check DATA      how often is an empty place noticed, old rule and new?

The labels of all other rooms call an old place "seen empty" if the depth lies 10 cm behind the old
surface. That was made for bins and furniture. Where a mug stood on a counter, the counter is only a
few centimetres behind it, so its empty place would never be noticed, although every picture shows
it. For this data the labels ask what a viewer can see: the place is in the picture, nothing hides
it, and the thing is not there. The camera is the one fitted to the labelled surfaces. Nothing else
changes: the questions, the other label rules, whether an answer is right, and what the method
itself calls empty stay as they are.
"""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np

from psm import visibility
from psm.eval import evidence
from psm.eval.make_queries import label
from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room, write_jsonl
from psm.store import AsOfStore

HIDDEN = 0.05  # metres: what lies further than this in front of a place hides it


def in_view(frame, depth, clouds, poses):
    """Which places does this picture show, with nothing in front of them? The shares of points in
    the picture and with a reading are those of the usual test."""
    with patch.object(visibility, "PAST_MARGIN", -HIDDEN):
        pose = np.array(poses[frame.frame_id]["pose"])
        return visibility.seen_past(pose, frame.k_depth, depth, clouds)


def left(truth, t):
    """For every place that a thing ever had, in the order of the evidence: is the thing away?"""
    return np.array(
        [o.at(t) != k for o in truth.objects.values() for k in range(len(o.placements))]
    )


def evidence_of(truth, frames, exact):
    def seen_empty(frame, depth, clouds):
        return left(truth, frame.t) & in_view(frame, depth, clouds, exact)

    with patch.object(evidence, "seen_past", seen_empty):
        return evidence.RoomEvidence(truth, frames)


def room_of(data, name):
    frames = AsOfStore(read_room(data / "obs" / name)[0]).view(float("inf")).frames
    exact = json.loads((data / "exact" / f"{name}.json").read_text())
    return load_truth(data / "truth" / f"{name}.json"), frames, exact


def main(data):
    """Write the labels again. Returns how many went from which reason to which, by room."""
    questions, file = read_jsonl(data / "queries.jsonl"), data / "truth" / "labels.jsonl"
    old, new, steps = {x["query_id"]: x for x in read_jsonl(file)}, [], {}
    for name in sorted({q["room"] for q in questions}):
        truth, frames, exact = room_of(data, name)
        known, at = evidence_of(truth, frames, exact), {f.frame_id: f.t for f in frames}
        changed = steps.setdefault(name, {})
        for q in [q for q in questions if q["room"] == name]:
            sight = [
                b
                and (
                    at[b["frame_id"]],
                    b["frame_id"],
                    b["box_id"],
                    truth.boxes[b["frame_id"]][b["box_id"]],
                )
                for b in (q["box_a"], q["box_b"])
            ]
            new.append({"query_id": q["query_id"], **label(known.at(q["t"]), q["type"], *sight)})
            was = old[q["query_id"]]
            if was["truth"] != new[-1]["truth"]:
                raise SystemExit(f"{q['query_id']}: the truth itself may not change")
            step = tuple(x["reason"] or "settled" for x in (was, new[-1]))
            changed[step] = changed.get(step, 0) + 1
    file.with_name("labels_10cm.jsonl").write_bytes(file.read_bytes())
    write_jsonl(file, new)
    return steps


def check(data):
    """The old rule against what can be seen, over every place and picture."""
    print(
        "| Room | Places in view, the thing still there | called empty by the old rule | "
        "Places in view, the thing gone | called empty by the old rule |\n|---|---|---|---|---|"
    )
    for name in sorted(p.stem for p in (data / "exact").glob("*.json")):
        truth, frames, exact = room_of(data, name)
        clouds = [np.array(p.points) for o in truth.objects.values() for p in o.placements]
        hit = np.zeros((2, 2), int)
        for f in frames:
            depth = f.images()[1]
            shown, away = in_view(f, depth, clouds, exact), left(truth, f.t)
            old = evidence.seen_past(f, depth, clouds)
            for n, here in enumerate((shown & ~away, shown & away)):
                hit[n] += here.sum(), (here & old).sum()
        print(f"| {name} | " + " | ".join(f"{a} | {b}" for a, b in hit.tolist()) + " |")


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check(Path(sys.argv[2]))
    else:
        for room, changed in main(Path(sys.argv[1])).items():
            print(room, *(f"{a} -> {b}: {n}" for (a, b), n in sorted(changed.items())), sep="\n   ")
