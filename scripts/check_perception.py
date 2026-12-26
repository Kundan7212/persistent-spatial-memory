"""Development check of box perception and of the matching gate. Reads ground truth.

Usage: python scripts/check_perception.py DATA_DIR CONFIG_YAML
"""

import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import yaml

from psm.eval.truth import load_truth
from psm.io import read_room
from psm.perception import appearance_distance, detect_box
from psm.store import AsOfStore

STEP = 4  # every 4th frame is enough for these statistics


def one(job):
    data, room = job
    truth = load_truth(data / "truth" / f"{room}.json")
    frames = AsOfStore(read_room(data / "obs" / room)[0]).view(np.inf).frames[::STEP]
    why, errors, sizes, looks, moved, last = Counter(), [], [], {"next": [], "other": []}, [], {}
    for f in frames:
        if not f.boxes:
            continue
        color, depth = f.images()
        now = {}
        for b in f.boxes:
            o = truth.boxes[f.frame_id][b.box_id]
            d = detect_box(f, b, color, depth)
            why["read" if d else "nothing"] += 1
            if d is None:
                kc, kd = f.k_color, f.k_depth
                x = (np.array(b.xyxy)[[0, 2]] - kc[0, 2]) / kc[0, 0] * kd[0, 0] + kd[0, 2]
                y = (np.array(b.xyxy)[[1, 3]] - kc[1, 2]) / kc[1, 1] * kd[1, 1] + kd[1, 2]
                x0, x1 = np.clip(np.round(x).astype(int), 0, depth.shape[1])
                y0, y1 = np.clip(np.round(y).astype(int), 0, depth.shape[0])
                share = float((depth[y0:y1, x0:x1] > 0).mean())
                why["nothing, box %s depth" % ("under 20%" if share < 0.2 else "has")] += 1
                continue
            thing = truth.objects[o]
            k = thing.at(f.t)
            if k is None:
                continue
            p = np.array(thing.placements[k].points)
            errors.append(float(np.linalg.norm(d.position - (p.min(0) + p.max(0)) / 2)))
            sizes.append(float(np.linalg.norm(p.max(0) - p.min(0))))
            now[o] = d
        for o, d in now.items():
            if o in last:
                looks["next"].append((appearance_distance(last[o], d), last[o].visit == d.visit))
                moved.append(float(np.linalg.norm(last[o].position - d.position)))
            looks["other"] += [appearance_distance(d, e) for q, e in now.items() if q != o]
        last.update(now)
    return why, errors, sizes, looks, moved


def line(name, x, cuts=(10, 25, 50, 75, 90)):
    print(f"{name:46s} n={len(x):5d}  " + " ".join(f"p{c} {np.percentile(x, c):.2f}" for c in cuts))


if __name__ == "__main__":
    data, cfg = Path(sys.argv[1]), yaml.safe_load(Path(sys.argv[2]).read_text())["matching"]
    rooms = sorted(p.name for p in (data / "obs").iterdir())
    with ProcessPoolExecutor(4) as pool:
        out = list(pool.map(one, [(data, r) for r in rooms]))
    why = sum((o[0] for o in out), Counter())
    print({k: f"{v} ({100 * v / (why['read'] + why['nothing']):.1f}%)" for k, v in why.items()})
    errors, sizes = (np.array([x for o in out for x in o[i]]) for i in (1, 2))
    line("object diagonal, m", sizes)
    line("box position to object centre, m", errors)
    for a, b in ((0, 0.5), (0.5, 1), (1, 2), (2, 9)):
        pick = errors[(sizes >= a) & (sizes < b)]
        if len(pick):
            line(f"  objects with diagonal {a}-{b} m", pick)
    line("same object, shift between its sightings, m", [x for o in out for x in o[4]])
    near = [v for o in out for v, same in o[3]["next"] if same]
    far = [v for o in out for v, same in o[3]["next"] if not same]
    other = [v for o in out for v in o[3]["other"]]
    line("looks: same object, next sighting in the visit", near)
    line("looks: same object, across visits", far)
    line("looks: different objects in one frame", other)
    gate = cfg["appearance_gate"]
    for name, x in (("same in visit", near), ("across visits", far), ("different", other)):
        print(f"  within the gate of {gate}: {name} {100 * np.mean(np.array(x) <= gate):.0f}%")
