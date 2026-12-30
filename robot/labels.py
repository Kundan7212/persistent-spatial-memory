"""Which questions can the pictures of the robot settle? (docs/DECISIONS.md D52, rule 18)

    python robot/labels.py DATA            writes DATA/truth/labels.jsonl again, keeps the old one
    python robot/labels.py check DATA      how often is a place called empty, by margin?

The labels of all other rooms call an old place "seen empty" if the depth lies 10 cm behind the old
surface. That was made for bins and furniture. Where a mug stood on a counter, the counter is only a
few centimetres behind it, so its empty place would never be noticed, although every picture shows
it. Here the depth is good to a few millimetres, and the scorer may use the camera as fitted to the
labelled surfaces. So for this data a place counts as empty from MARGIN on. Nothing else changes:
the questions, the other label rules, and what the method itself calls empty stay as they are.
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

MARGIN = 0.02  # metres


def looks_past(poses, margin=MARGIN):
    """The usual test, from the fitted camera poses and with a finer margin."""

    def seen_past(frame, depth, clouds):
        with patch.object(visibility, "PAST_MARGIN", margin):
            pose = np.array(poses[frame.frame_id]["pose"]) if poses else frame.world_from_camera
            return visibility.seen_past(pose, frame.k_depth, depth, clouds)

    return seen_past


def evidence_of(truth, frames, exact):
    with patch.object(evidence, "seen_past", looks_past(exact)):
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
    """For every place an object ever had, and every picture that shows it."""
    for name in sorted(p.stem for p in (data / "exact").glob("*.json")):
        truth, frames, exact = room_of(data, name)
        places = [(o, p) for o in truth.objects.values() for p in o.placements]
        clouds = [np.array(p.points) for _, p in places]
        print(
            f"{name}\n| Camera pose | Margin | Called empty while the thing is there | "
            "Called empty when it is not |\n|---|---|---|---|"
        )
        for words, poses in (("fitted", exact), ("the robot's own", None)):
            for margin in (0.01, 0.02, 0.03, 0.05, 0.1):
                past, hit = looks_past(poses, margin), np.zeros((2, 2), int)
                for f in frames[::3]:
                    depth = f.images()[1]
                    empty = past(f, depth, clouds)
                    with patch.object(visibility, "PAST_MARGIN", -9.0):  # any reading counts
                        pose = np.array(exact[f.frame_id]["pose"])
                        shown = visibility.seen_past(pose, f.k_depth, depth, clouds)
                    for (o, p), e, s in zip(places, empty, shown, strict=True):
                        there = o.at(f.t) is not None and o.placements[o.at(f.t)] is p
                        near = [q for q in o.placements if q is not p and q.t0 <= f.t <= q.t1]
                        gap = min(
                            [np.linalg.norm(np.subtract(p.center, q.center)) for q in near] or [9]
                        )
                        if s and (there or gap > 0.15):
                            hit[int(not there)] += (int(e), 1)
                a, b = (f"{x[0]} of {x[1]} ({x[0] / max(1, x[1]):.1%})" for x in hit)
                print(f"| {words} | {100 * margin:.0f} cm | {a} | {b} |")


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check(Path(sys.argv[2]))
    else:
        for room, changed in main(Path(sys.argv[1])).items():
            print(room, *(f"{a} -> {b}: {n}" for (a, b), n in sorted(changed.items())), sep="\n   ")
