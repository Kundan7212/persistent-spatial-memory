"""Which stays are the same object? Several answers are kept while the evidence allows several.

Every pair of stays gets a log-odds of being one object. It comes from one of three small linear
models:

  piece   two stays of one visit: two views of one thing, never boxed side by side; with a
          detector's boxes also a thing boxed twice, or a part of it ("inside")
  still   stays of different visits at the same place, not seen empty in between
  moved   stays at different places: looks, size, how far, and whether the old place was seen empty

A hypothesis groups stays into objects. Stays are added in time order; each one joins an object or
starts a new one, and the best `beam` hypotheses survive. A new object in a later visit has a cost:
most things found there have been in the room before. The weights and this cost are fitted together
on development rooms, on whole choices between all known objects and a new one
(scripts/fit_identity.py), because that is the choice made here.

Nothing is stored between queries: the hypotheses are rebuilt from the stays known at time t, so
later evidence can overturn an earlier match without touching the answers already given.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from psm.memory.stays import Stay
from psm.perception import same_name
from psm.schema import Array
from psm.visibility import EMPTY_FRAMES

NEVER = -30.0  # log-odds that rule a link out
FAINT = -3.0  # links weaker than this are not followed
NEAR = 0.1  # metres: moves shorter than this all count the same
HOPS = 2  # the asked stays, what could be the same as they are, and what else those could be
LIKELY = 0.0  # the second hop follows only links stronger than this
FEATURES = {
    "piece": ("cover_most", "cover_least", "gap", "base", "color", "inside", "name"),
    "still": (
        "cover_most",
        "cover_least",
        "center",
        "base",
        "color",
        "height",
        "footprint",
        "name",
    ),
    "moved": ("color", "height", "footprint", "base", "name", "left", "away"),
}
LOOKS = 5  # the first inputs of "moved" describe the object itself, not where it is


@dataclass(frozen=True)
class MemorySettings:
    weights: dict[str, list[float]]  # one weight per feature, then the bias; and the cost "new"
    beam: int = 100
    moves_within_visit: bool = True  # False for 3RScan, whose visits are single still scans
    repeats: bool = False  # True for a detector, which may box one thing twice in a frame
    # Switches for the ablations (docs/EVAL_PROTOCOL.md section 8). All on in our method.
    visibility: bool = True  # notice that a remembered place was seen empty
    answerability: bool = True  # doubt an answer that nothing seen has settled
    position_spread: bool = True  # allow for error in the two positions of a left/right question
    hops: int = HOPS  # 1: do not ask what else a possible match could be
    cut_sizes: bool = True  # do not hold it against an object that it was only seen in part
    outlines: bool = True  # recognise an asked box without depth by the outline of known places


def summary(s: Stay) -> tuple[Array, Array, Array]:
    low, high = s.corners()
    return low, high, s.color / s.color.sum()


def features(
    a: Stay, b: Stay, sa: tuple[Array, ...], sb: tuple[Array, ...], cut_sizes: bool = True
) -> dict[str, float]:
    """What can be compared between two stays; `a` is the earlier one.

    A stay whose boxes all touch the image border was never seen whole: it may be larger than
    measured. Being smaller than the other is then no difference.
    """
    (la, ha, ca), (lb, hb, cb) = sa, sb
    gap = float(np.linalg.norm(np.maximum(0, np.maximum(la - hb, lb - ha))))
    one = two = 0.0
    if gap < 0.3:
        one = float(np.average(np.isfinite(b.distance(a.points)), weights=a.hits))
        two = float(np.average(np.isfinite(a.distance(b.points)), weights=b.hits))
    da, db = np.maximum(ha - la, 0.05), np.maximum(hb - lb, 0.05)
    larger = np.log(np.r_[np.sort(da[:2]), da[2]] / np.r_[np.sort(db[:2]), db[2]])
    if cut_sizes and not a.whole:
        larger = np.maximum(larger, 0)
    if cut_sizes and not b.whole:
        larger = np.minimum(larger, 0)
    away = float(np.linalg.norm(la + ha - lb - hb)) / 2
    named = same_name(a.names, b.names)
    return {
        "cover_most": max(one, two),
        "cover_least": min(one, two),
        "gap": min(gap, 1.0),
        "center": min(away, 2.0),
        "away": float(np.log(max(away, NEAR) / NEAR)),
        "base": min(abs(float(la[2] - lb[2])), 1.0),
        "color": float(np.sqrt(max(0.0, 1.0 - np.sqrt(ca * cb).sum()))),
        "height": min(abs(float(larger[2])), 2.0),
        "footprint": min(float(np.abs(larger[:2]).sum()), 3.0),
        "inside": float(b.index in a.inside),
        "name": 0.0 if named is None else 1.0 - named,  # no names, no evidence
    }


def left_at(a: Stay) -> float:
    """When this place was confirmed empty after the last sighting there, or infinity."""
    empty = a.empty_since()
    return empty[EMPTY_FRAMES - 1][0] if len(empty) >= EMPTY_FRAMES else float("inf")


def was_left(a: Stay) -> bool:
    return left_at(a) < float("inf")


class Linker:
    """Log-odds that two stays are one object, given everything seen so far."""

    def __init__(self, settings: MemorySettings) -> None:
        self.s = settings
        self._odds: dict[tuple[int, int], tuple[tuple[int, int, float], float]] = {}
        self._features: dict[tuple[int, int], tuple[tuple[int, int], dict[str, float]]] = {}
        self._summary: dict[int, tuple[int, tuple[Array, Array, Array]]] = {}

    def _about(self, s: Stay) -> tuple[Array, Array, Array]:
        n, known = self._summary.get(s.index, (0, None))
        if known is None or n != len(s.frames):
            known = summary(s)
            self._summary[s.index] = (len(s.frames), known)
        return known

    def compare(self, a: Stay, b: Stay) -> dict[str, float]:
        key, size = (a.index, b.index), (len(a.frames), len(b.frames))
        if key not in self._features or self._features[key][0] != size:
            found = features(a, b, self._about(a), self._about(b), self.s.cut_sizes)
            self._features[key] = (size, found)
        return self._features[key][1]

    def _score(self, kind: str, f: dict[str, float]) -> float:
        *w, bias = self.s.weights[kind]
        return bias + sum(x * f[n] for x, n in zip(w, FEATURES[kind], strict=True))

    def alike(self, a: Stay, b: Stay) -> float:
        """How well looks, size and height above the floor agree, wherever the two stand. 0 is
        perfect; the score is that part of the "moved" model."""
        f = self.compare(a, b)
        w = self.s.weights["moved"]
        return sum(w[i] * f[n] for i, n in enumerate(FEATURES["moved"][:LOOKS]))

    def odds(self, a: Stay, b: Stay, left: float) -> float:
        """`a` starts before `b`; `left` says when a's place was found empty."""
        if b.index in a.together:
            return NEVER
        key, state = (a.index, b.index), (len(a.frames), len(b.frames), left)
        if key not in self._odds or self._odds[key][0] != state:
            self._odds[key] = (state, self._link(a, b, left))
        return self._odds[key][1]

    def _link(self, a: Stay, b: Stay, left: float) -> float:
        f = self.compare(a, b)
        moved = self._score("moved", {**f, "left": float(left < float("inf"))})
        if a.visit == b.visit:
            piece = self._score("piece", f)
            if self.s.moves_within_visit and a.end < b.start and left < float("inf"):
                return float(np.logaddexp(piece, moved))
            return piece
        still = NEVER if left < b.start else self._score("still", f)
        return float(np.logaddexp(still, moved))


@dataclass(frozen=True)
class Hypothesis:
    weight: float
    groups: tuple[tuple[int, ...], ...]  # stays by object, in time order

    def group(self, stay: int) -> tuple[int, ...]:
        return next(g for g in self.groups if stay in g)


def hypotheses(stays: list[Stay], asked: list[int], linker: Linker) -> list[Hypothesis]:
    """The best groupings of the stays that matter to the asked ones; weights sum to 1."""
    odds = _nearby(stays, asked, linker)
    order = sorted(
        {i for pair in odds for i in pair} | set(asked), key=lambda i: (stays[i].start, i)
    )
    first, cost = min(s.visit for s in stays), linker.s.weights["new"][0]
    beam: list[tuple[float, tuple[int, ...]]] = [(0.0, ())]  # score, object number per stay
    for n, b in enumerate(order):
        rows = [
            (k, odds[(a, b)], stays[a].visit == stays[b].visit) for k, a in enumerate(order[:n])
        ]
        links = [r for r in rows if r[1] > FAINT]
        clashes = [(k, o) for k, o, together in rows if together and o < 0]
        grown = []
        birth = 0.0 if stays[b].visit == first else cost
        for score, labels in beam:
            grown.append((score - birth, (*labels, max(labels, default=-1) + 1)))
            best: dict[int, tuple[float, int]] = {}
            for k, o, _ in links:
                best[labels[k]] = max(best.get(labels[k], (NEVER, -1)), (o, k))
            # Every stay of the same visit must fit the object too, not only the best one.
            total = {g: o for g, (o, _) in best.items()}
            for k, o in clashes:
                g = labels[k]
                if g in best and best[g][1] != k:
                    total[g] += o
            grown += [(score + o, (*labels, g)) for g, o in total.items() if o > FAINT]
        grown.sort(key=lambda x: (-x[0], x[1]))
        beam = grown[: linker.s.beam]
    scores = np.array([s for s, _ in beam])
    weights = np.exp(scores - scores.max())
    weights /= weights.sum()
    out = []
    for w, (_, labels) in zip(weights, beam, strict=True):
        groups: dict[int, list[int]] = {}
        for i, g in zip(order, labels, strict=True):
            groups.setdefault(g, []).append(i)
        out.append(Hypothesis(float(w), tuple(tuple(g) for g in groups.values())))
    return out


def _nearby(stays: list[Stay], asked: list[int], linker: Linker) -> dict[tuple[int, int], float]:
    """Log-odds, earlier stay first, between the stays that matter: the asked ones, those that
    could be the same object, and those that could in turn be the same as these. Without the last,
    a bottle could only be taken for the laptop that stood there, not for the bottle it is."""
    left = [left_at(s) for s in stays]

    def odds(i: int, j: int) -> tuple[tuple[int, int], float]:
        a, b = sorted((i, j), key=lambda k: (stays[k].start, k))
        return (a, b), linker.odds(stays[a], stays[b], left[a])

    found = set(asked)
    edge, limit = found, FAINT
    for _ in range(linker.s.hops):
        edge = {
            j for i in edge for j in range(len(stays)) if j not in found and odds(i, j)[1] > limit
        }
        found, limit = found | edge, LIKELY
    return dict(odds(i, j) for i in found for j in found if i < j)
