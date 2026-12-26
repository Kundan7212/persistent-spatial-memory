"""Fit the small logistic models of our method on development rooms: three for whether two stays
are one object (psm.memory.identity), and one for whether a box joined the right stay.

Reads ground truth, so it is a training script and not part of the system. Writes the weights to a
JSON file that the config names. Also prints how well each model does on rooms left out of the fit.
With a third argument, also saves the weights fitted without each room, for
scripts/leave_one_room_out.py.
Usage: python scripts/fit_identity.py DATA_DIR OUTPUT_JSON [LEFT_OUT_JSON]
"""

import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from psm.eval.truth import load_truth
from psm.io import read_room
from psm.memory.identity import FEATURES, features, summary, was_left
from psm.memory.stays import StayBook
from psm.perception import Perceiver
from psm.store import AsOfStore

SAME_PLACE = 0.15  # metres, as in the evaluation protocol
NAMES = {**FEATURES, "box": ("fit", "runner_up")}
NEAR = 1.0  # "piece" and "still" are only fitted on stays this close


def room_pairs(job):
    """Labelled examples per model: features, same object or not, and how many boxes it rests on."""
    data, room = job
    truth = load_truth(data / "truth" / f"{room}.json")
    book, perceive = StayBook(), Perceiver()
    for frame in AsOfStore(read_room(data / "obs" / room)[0]).view(np.inf).frames:
        book.add(frame, perceive(frame), perceive.look(frame))
    owners = defaultdict(Counter)
    for (frame, box), stay in book.of.items():
        owners[stay][truth.boxes[frame][box]] += 1
    owner = {s: truth.objects[c.most_common(1)[0][0]] for s, c in owners.items()}
    about = [summary(s) for s in book.stays]
    out = {k: [] for k in NAMES}
    for key, stay in book.of.items():
        right = truth.objects[truth.boxes[key[0]][key[1]]] is owner[stay]
        out["box"].append((list(book.fit[key]), float(right), 1.0))
    for b in book.stays:
        for a in book.stays[: b.index]:
            if b.index in a.together:
                continue
            f = features(a, b, about[a.index], about[b.index])
            f["left"] = float(was_left(a))
            same = owner[a.index] is owner[b.index]
            there, here = owner[a.index].center(a.end), owner[b.index].center(b.end)
            still = same and np.linalg.norm(there - here) < SAME_PLACE
            weight = float(np.sqrt(min(len(a.frames), 20) * min(len(b.frames), 20)))
            if a.visit == b.visit:
                kind, label = "piece", same
                if f["gap"] >= NEAR:
                    continue
            elif f["center"] < NEAR and not (same and not still):
                kind, label = "still", still
            else:
                kind, label = "moved", same and not still
            out[kind].append(([f[n] for n in FEATURES[kind]], float(label), weight))
    return {
        k: (
            np.array([x for x, _, _ in v]).reshape(-1, len(NAMES[k])),
            np.array([y for _, y, _ in v]),
            np.array([w for _, _, w in v]),
        )
        for k, v in out.items()
    }


def fit(x, y, w):
    z = np.c_[x, np.ones(len(x))]
    w = w / w.mean()

    def loss(b):
        s = z @ b
        return (w * (np.logaddexp(0, s) - y * s)).sum() + (b[:-1] ** 2).sum()

    def slope(b):
        return z.T @ (w * (1 / (1 + np.exp(-z @ b)) - y)) + 2 * np.r_[b[:-1], 0]

    return minimize(loss, np.zeros(z.shape[1]), jac=slope, method="L-BFGS-B").x


def auc(score, y, w):
    order = np.argsort(score, kind="stable")
    y, w = y[order], w[order]
    below = np.cumsum(w * (1 - y))
    return float((below * w * y).sum() / (below[-1] * (w * y).sum()))


if __name__ == "__main__":
    data, out = Path(sys.argv[1]), Path(sys.argv[2])
    rooms = sorted(p.name for p in (data / "obs").iterdir())
    with ProcessPoolExecutor(4) as pool:
        found = list(pool.map(room_pairs, [(data, r) for r in rooms]))
    weights, left_out = {}, {r: {} for r in rooms}
    for kind, names in NAMES.items():
        parts = [f[kind] for f in found]
        scores = []
        for i, (x, _, _) in enumerate(parts):
            rest = [
                np.concatenate(c)
                for c in zip(*(p for j, p in enumerate(parts) if j != i), strict=True)
            ]
            b = fit(*rest)
            left_out[rooms[i]][kind] = [round(float(v), 3) for v in b]
            scores.append(x @ b[:-1] + b[-1])
        x, y, w = (np.concatenate(c) for c in zip(*parts, strict=True))
        b = fit(x, y, w)
        weights[kind] = [round(float(v), 3) for v in b]
        shown = ", ".join(f"{n} {v:+.2f}" for n, v in zip([*names, "bias"], b, strict=True))
        print(
            f"{kind}: {int(y.sum())} of {len(y)} cases are positive; "
            f"AUC on left-out rooms {auc(np.concatenate(scores), y, w):.3f}"
        )
        print(f"  {shown}")
    out.write_text(json.dumps(weights, indent=1) + "\n", newline="\n")
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(json.dumps(left_out, indent=1) + "\n", newline="\n")
