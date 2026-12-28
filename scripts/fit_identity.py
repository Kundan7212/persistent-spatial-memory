"""Fit the small models of our method on development rooms: three for whether two stays are one
object, the cost of a new object (psm.memory.identity), and whether a box joined the right stay.

The matching models are fitted twice. First each on its own, on single pairs of stays. That is only
a start: most pairs are different objects, so such a model finds nearly every move unlikely. Then
all three and the cost together, on the choice the method really makes: is this stay one of the
objects known by then, or a new one? The score of an option is the one the method uses.

Reads ground truth, so it is a training script and not part of the system. Writes the weights to a
JSON file that the config names, and prints how good they are on rooms left out of the fit.
With the boxes of a detector ("repeats"), many show nothing that the truth knows, or only a part. A
stay then belongs to the object on whose true surface it lies. If there is none, its owner is
unknown: another thing than every tracked object, but perhaps the same as another unknown one.

With a third argument, also saves the weights fitted without each room, for
scripts/leave_one_room_out.py. For the ablations, "pairs" keeps the first fit, and
"sizes_as_measured" does not allow for objects that the picture cuts off.
Usage: python scripts/fit_identity.py DATA_DIR OUTPUT_JSON [LEFT_OUT_JSON]
           [pairs] [sizes_as_measured] [repeats]
"""

import json
import os
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(name, "1")  # one core per process: the rooms already run side by side

import numpy as np  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

from psm.eval.truth import load_truth  # noqa: E402
from psm.io import read_room  # noqa: E402
from psm.memory.identity import FEATURES, NEVER, features, left_at, summary, was_left  # noqa: E402
from psm.memory.stays import StayBook  # noqa: E402
from psm.perception import Perceiver  # noqa: E402
from psm.store import AsOfStore  # noqa: E402

SAME_PLACE = 0.15  # metres, as in the evaluation protocol
NAMES = {**FEATURES, "box": ("fit", "runner_up")}
NEAR = 1.0  # "piece" and "still" are first fitted only on stays this close
MOMENTS = 4  # the choices are taken as they stand at this many moments, evenly spaced
PULL = 0.002  # strength of the pull towards the first fit
SIZE = {k: len(v) + 1 for k, v in FEATURES.items()}  # weights per model, with the bias
DIM = sum(SIZE.values())
WORKERS = 6
ON_IT = 0.6  # share of a stay's surface that must lie on an object's true one


def weight_of(*stays):
    """Places known from many boxes count more, up to 20."""
    return float(np.sqrt(np.prod([min(len(s.frames), 20) for s in stays])))


def owner_of(stay, seen, truth, shapes):
    """The object this stay shows: by its matched boxes, or else by its surface. May be unknown."""
    if seen:
        return seen.most_common(1)[0][0]
    best = (ON_IT, f"unknown {stay.index}")
    for name, thing in truth.objects.items():
        k = thing.at(stay.end)
        if k is not None:
            if (name, k) not in shapes:
                points = np.array(thing.placements[k].points)
                tree = cKDTree(points)
                gap = float(np.median(tree.query(points, k=2)[0][:, 1]))
                shapes[name, k] = tree, max(0.1, 2 * gap)
            tree, reach = shapes[name, k]
            on = tree.query(stay.points, distance_upper_bound=reach)[0] < np.inf
            best = max(best, (float(np.average(on, weights=stay.hits)), name))
    return best[1]


def is_known(owner):
    return not owner.startswith("unknown")


def room_examples(job):
    data, room, cut_sizes, repeats = job
    truth = load_truth(data / "truth" / f"{room}.json")
    frames = AsOfStore(read_room(data / "obs" / room)[0]).view(np.inf).frames
    book, perceive, owners = StayBook(repeats=repeats), Perceiver(), defaultdict(Counter)
    known, shapes = {}, {}
    ends = {round(len(frames) * (k + 1) / MOMENTS) for k in range(MOMENTS)}
    choices = []
    for n, frame in enumerate(frames, 1):
        book.add(frame, perceive(frame), perceive.look(frame))
        for box, thing in truth.boxes[frame.frame_id].items():
            if (frame.frame_id, box) in book.of:
                owners[book.of[(frame.frame_id, box)]][thing] += 1
        if n in ends:
            owner = [owner_of(s, owners[s.index], truth, shapes) for s in book.stays]
            table = compare_all(book.stays, known, cut_sizes)
            choices += choices_now(book.stays, owner, table, not truth.still_during_visit)
    return pairs_of(book, truth, owner, table), choices


def compare_all(stays, known, cut_sizes=True):
    """Features of every pair, earlier stay first."""
    about, out = [summary(s) for s in stays], {}
    for i, a in enumerate(stays):
        for j, b in enumerate(stays):
            if (a.start, i) < (b.start, j):
                key = (i, j, len(a.frames), len(b.frames))
                if key not in known:
                    known[key] = features(a, b, about[i], about[j], cut_sizes)
                out[(i, j)] = {**known[key], "left": float(was_left(a))}
    return out


def pairs_of(book, truth, owner, table):
    """For the first fit: features, same object or not, and how many boxes it rests on."""
    out = {k: [] for k in NAMES}
    for key, stay in book.of.items():
        if key[1] in truth.boxes[key[0]]:
            right = truth.boxes[key[0]][key[1]] == owner[stay]
            out["box"].append((list(book.fit[key]), float(right), 1.0))
    for (i, j), f in table.items():
        a, b = book.stays[i], book.stays[j]
        if j in a.together or not (is_known(owner[i]) or is_known(owner[j])):
            continue
        same = owner[i] == owner[j]
        still = same
        if same:
            there, here = (truth.objects[owner[i]].center(s.end) for s in (a, b))
            still = there is not None and here is not None
            still = still and np.linalg.norm(there - here) < SAME_PLACE
        if a.visit == b.visit:
            kind, label = "piece", same
            if f["gap"] >= NEAR:
                continue
        elif f["center"] < NEAR and not (same and not still):
            kind, label = "still", still
        else:
            kind, label = "moved", same and not still
        out[kind].append(([f[n] for n in FEATURES[kind]], float(label), weight_of(a, b)))
    return {
        k: (
            np.array([x for x, _, _ in v]).reshape(-1, len(NAMES[k])),
            np.array([y for _, y, _ in v]),
            np.array([w for _, _, w in v]),
        )
        for k, v in out.items()
    }


def choices_now(stays, owner, table, moves_within_visit):
    """For every stay: the pairs with all earlier stays, grouped by the object these really are."""
    order = sorted(range(len(stays)), key=lambda i: (stays[i].start, i))
    first, out = min(s.visit for s in stays), []
    at = dict(zip(FEATURES, np.cumsum([0, *SIZE.values()])[:-1], strict=True))
    for n, j in enumerate(order):
        b, options = stays[j], defaultdict(list)
        for i in order[:n]:
            options[owner[i]].append(i)
        beside = {g for g, m in options.items() if any(j in stays[i].together for i in m)}
        if not is_known(owner[j]) or owner[j] in beside or not set(options) - beside:
            continue  # no truth, or a wrong box rules it out, or there is nothing to choose from
        pairs = []
        for g in sorted(set(options) - beside):
            for i in options[g]:
                a, f, here, moved = stays[i], table[(i, j)], np.zeros(DIM), np.zeros(DIM)
                together = a.visit == b.visit
                kind = "piece" if together else "still"
                left = left_at(a)
                here[at[kind] : at[kind] + SIZE[kind]] = [*(f[k] for k in FEATURES[kind]), 1.0]
                moved[at["moved"] :] = [*(f[k] for k in FEATURES["moved"]), 1.0]
                may_stay = together or left >= b.start
                may_move = not together or (
                    moves_within_visit and a.end < b.start and left < np.inf
                )
                pairs.append((g, here, moved, together, may_stay, may_move))
        out.append((weight_of(b), b.visit > first, owner[j], pairs))
    return out


class Choices:
    """Many choices as flat arrays, with the average log-loss and its slope."""

    def __init__(self, choices):
        rows, option, chooser, self.true = [], [], [], []
        for n, (_, _, truth, pairs) in enumerate(choices):
            groups = list(dict.fromkeys(p[0] for p in pairs))
            start = len(chooser)
            self.true.append(start + groups.index(truth) if truth in groups else -1)
            option += [start + groups.index(p[0]) for p in pairs]
            chooser += [n] * len(groups)
            rows += pairs
        self.true, self.option = np.array(self.true), np.array(option)
        self.chooser = np.array(chooser)
        self.here, self.moved = (np.array([r[k] for r in rows]) for k in (1, 2))
        self.together, self.may_stay, self.may_move = (
            np.array([r[k] for r in rows]) for k in (3, 4, 5)
        )
        self.weight = np.array([c[0] for c in choices])
        self.later = np.array([float(c[1]) for c in choices])
        self.first = np.r_[0, np.flatnonzero(np.diff(self.option)) + 1]

    def loss(self, theta):
        w, cost = theta[:DIM], theta[DIM] * self.later
        stay = np.where(self.may_stay, self.here @ w, NEVER)
        move = np.where(self.may_move, self.moved @ w, NEVER)
        odds = np.logaddexp(stay, move)
        # An option counts its best pair, and every pair of the same visit that speaks against it.
        best = np.maximum.reduceat(odds, self.first)
        order = np.lexsort((-odds, self.option))
        used = np.zeros(len(odds), bool)
        used[order[self.first]] = True
        against = self.together & (odds < 0) & ~used
        total = best + np.bincount(
            self.option, np.where(against, odds, 0.0), minlength=len(self.chooser)
        )
        top = -cost.copy()
        np.maximum.at(top, self.chooser, total)
        share, new = np.exp(total - top[self.chooser]), np.exp(-cost - top)
        whole = new + np.bincount(self.chooser, share, minlength=len(cost))
        known = self.true >= 0
        chosen = np.where(known, total[np.maximum(self.true, 0)], -cost)
        fit = chosen - top - np.log(whole)
        pull = -self.weight[self.chooser] * share / whole[self.chooser]
        np.add.at(pull, self.true[known], self.weight[known])
        part = np.exp(stay - odds)[:, None]
        slope = (part * self.here + (1 - part) * self.moved) * (
            (used | against) * pull[self.option]
        )[:, None]
        to_new = self.weight * self.later * (~known - new / whole)
        gradient = np.r_[slope.sum(0), -to_new.sum()]
        return -(self.weight * fit).sum(), -gradient, fit


def fit_choices(parts, start, center, steps):
    total = sum(p.weight.sum() for p in parts)
    pull = np.r_[np.full(DIM, PULL), 1e-4]

    def f(theta):
        found = [p.loss(theta) for p in parts]
        d = theta - center
        value = sum(v for v, _, _ in found) / total + (pull * d * d).sum()
        return value, sum(g for _, g, _ in found) / total + 2 * pull * d

    return minimize(f, start, jac=True, method="L-BFGS-B", options={"maxiter": steps}).x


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


def fit_pairs(found):
    parts = {
        k: [np.concatenate(c) for c in zip(*(f[k] for f in found), strict=True)] for k in NAMES
    }
    return {k: fit(*p) for k, p in parts.items()}


def as_json(theta, box):
    """Three decimals are enough, and make the file readable."""
    ends = np.cumsum(list(SIZE.values()))[:-1]
    parts = dict(zip(FEATURES, np.split(theta[:DIM], ends), strict=True))
    parts |= {"new": theta[DIM:], "box": box}
    return {k: [round(float(v), 3) for v in p] for k, p in parts.items()}


def fit_all(found, only_pairs=False):
    """Weights from all rooms, and those fitted without each room in turn."""
    pairs, choices = [p for p, _ in found], [Choices(c) for _, c in found]

    def first(skip=None):
        w = fit_pairs([p for i, p in enumerate(pairs) if i != skip])
        return np.r_[np.concatenate([w[k] for k in FEATURES]), 0.0], w["box"]

    center, box = first()
    theta = center if only_pairs else fit_choices(choices, center, center, 300)
    left_out = []
    for i in range(len(found)):
        own, own_box = first(i)
        if not only_pairs:
            rest = [c for j, c in enumerate(choices) if j != i]
            own = fit_choices(rest, theta, own, 60)
        left_out.append((own, own_box))
    return (theta, box), left_out


if __name__ == "__main__":
    data, out = Path(sys.argv[1]), Path(sys.argv[2])
    only_pairs, cut_sizes = "pairs" in sys.argv, "sizes_as_measured" not in sys.argv
    repeats = "repeats" in sys.argv
    more = [a for a in sys.argv[3:] if a not in ("pairs", "sizes_as_measured", "repeats")]
    rooms = sorted(p.name for p in (data / "obs").iterdir())
    with ProcessPoolExecutor(WORKERS) as pool:
        found = list(pool.map(room_examples, [(data, r, cut_sizes, repeats) for r in rooms]))
    (theta, box), left_out = fit_all(found, only_pairs)
    weights = as_json(theta, box)

    for n, (kind, names) in enumerate(NAMES.items()):
        at = sum(list(SIZE.values())[:n])
        scores = []
        for (own, own_box), (pairs, _) in zip(left_out, found, strict=True):
            b = own_box if kind == "box" else own[at : at + SIZE[kind]]
            scores.append(pairs[kind][0] @ b[:-1] + b[-1])
        _, y, w = (np.concatenate(c) for c in zip(*(p[kind] for p, _ in found), strict=True))
        print(
            f"{kind}: {int(y.sum())} of {len(y)} cases are positive; "
            f"AUC on left-out rooms {auc(np.concatenate(scores), y, w):.3f}"
        )
        shown = zip([*names, "bias"], weights[kind], strict=True)
        print("  " + ", ".join(f"{m} {v:+.2f}" for m, v in shown))
    print(f"a new object in a later visit costs {weights['new'][0]:.2f}")
    fits, w, later = [], [], []
    for (own, _), (_, c) in zip(left_out, found, strict=True):
        part = Choices(c)
        fits.append(part.loss(own)[2])
        w.append(part.weight)
        later.append(part.later > 0)
    fits, w, later = (np.concatenate(v) for v in (fits, w, later))
    print(f"{len(fits)} choices, average log-likelihood on left-out rooms:")
    print(f"  all {np.average(fits, weights=w):.3f}, ", end="")
    print(f"later visits {np.average(fits[later], weights=w[later]):.3f}")
    out.write_text(json.dumps(weights, indent=1) + "\n", newline="\n")
    if more:
        by_room = {r: as_json(*v) for r, v in zip(rooms, left_out, strict=True)}
        Path(more[0]).write_text(json.dumps(by_room, indent=1) + "\n", newline="\n")
