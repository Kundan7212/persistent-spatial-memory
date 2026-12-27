"""Bonus B1: how often do two look-alike bins exchange identities across a gap?

A pair is two objects that look the same, both boxed before a gap, neither boxed during it, and both
boxed after it. Four "same object?" questions are asked when both have been seen again: each bin
before against each bin after. Definitions: docs/EVAL_PROTOCOL.md section 9.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, pairwise
from typing import Any

import numpy as np

from psm.eval.evidence import SAME_PLACE
from psm.eval.truth import RoomTruth

SHORT = (2.0, 10.0)  # seconds, within one visit
Sight = tuple[float, str, str]  # time, frame, box


@dataclass(frozen=True)
class Pair:
    name: str
    room: str
    gap: str  # "short" or "long"
    moved: bool  # did either bin move while unseen?


def find_pairs(
    truth: RoomTruth, times: dict[str, tuple[float, int]], short: bool
) -> list[tuple[Pair, list[dict[str, Any]]]]:
    """Each pair with its four questions: (first, second) before x (first, second) after.

    `times`: frame -> (time, visit). At most one short gap per pair and visit, the longest.
    """
    seen: dict[str, list[tuple[Sight, int]]] = {}
    for frame, (t, visit) in sorted(times.items(), key=lambda x: x[1]):
        for box, thing in truth.boxes.get(frame, {}).items():
            seen.setdefault(thing, []).append(((t, frame, box), visit))
    out = []
    visits = sorted({v for _, v in times.values()})
    for a, b in combinations(sorted(seen), 2):
        if truth.objects[a].look != truth.objects[b].look:
            continue
        cuts: list[tuple[str, float, float, int, int]] = []
        if short:
            for v in visits:
                both = sorted(s[0] for x in (a, b) for s, w in seen[x] if w == v)
                gaps = [(q - p, p, q) for p, q in pairwise(both) if SHORT[0] <= q - p <= SHORT[1]]
                gaps = [g for g in gaps if _around(seen, a, b, g[1], g[2], v, v)]
                if gaps:
                    _, p, q = max(gaps)
                    cuts.append(("short", p, q, v, v))
        for v, w in pairwise(visits):
            end = max(t for t, x in times.values() if x == v)
            start = min(t for t, x in times.values() if x == w)
            if _around(seen, a, b, end, start, v, w):
                cuts.append(("long", end, start, v, w))
        for gap, p, q, v, w in cuts:
            found = _around(seen, a, b, p, q, v, w)
            assert found
            before, after = found
            moved = False
            for x, old, new in zip((a, b), before, after, strict=True):
                was, now = truth.objects[x].center(old[0]), truth.objects[x].center(new[0])
                assert was is not None and now is not None
                moved |= bool(np.linalg.norm(was - now) > SAME_PLACE)
            name = f"{truth.room}_{a}_{b}_{gap}{v}"
            asked = [
                {
                    "query_id": f"{name}_{i}{j}",
                    "tier": truth.tier,
                    "room": truth.room,
                    "t": max(s[0] for s in after),
                    "type": "same_object",
                    "box_a": {"frame_id": before[i][1], "box_id": before[i][2]},
                    "box_b": {"frame_id": after[j][1], "box_id": after[j][2]},
                    "case_tags": ["look_alike"],
                }
                for i in (0, 1)
                for j in (0, 1)
            ]
            out.append((Pair(name, truth.room, gap, moved), asked))
    return out


def _around(
    seen: dict[str, list[tuple[Sight, int]]], a: str, b: str, p: float, q: float, v: int, w: int
) -> tuple[list[Sight], list[Sight]] | None:
    """Last sighting of each object up to p in visit v, and first from q in visit w."""
    before = [[s for s, x in seen[o] if x == v and s[0] <= p] for o in (a, b)]
    after = [[s for s, x in seen[o] if x == w and s[0] >= q] for o in (a, b)]
    if not all(before) or not all(after):
        return None
    return [s[-1] for s in before], [s[0] for s in after]


@dataclass(frozen=True)
class Links:
    """What a system made of one pair. `wrong`: bins linked to the other bin, 0 to 2."""

    wrong: int
    confidence: float  # 0 when for some bin both links look equally good: no preference
    answered: bool  # did it answer "same" for both bins?
    answered_wrong: int


def links(answers: list[dict[str, Any]]) -> Links:
    """`answers` to the four questions, in the order of find_pairs."""
    same = np.array(
        [
            0.5
            if a["guess"] is None
            else (a["confidence"] if a["guess"] == "same" else 1 - a["confidence"])
            for a in answers
        ]
    ).reshape(2, 2)
    said = np.array([a["value"] == "same" for a in answers]).reshape(2, 2)
    right, other = same[[0, 1], [0, 1]], same[[0, 1], [1, 0]]
    given = np.where(said, same, -1.0)
    given_right, given_other = given[[0, 1], [0, 1]], given[[0, 1], [1, 0]]
    return Links(
        int((other > right).sum()),
        float(abs(right - other).min()),
        bool(said.any(axis=1).all()),
        int((given_other > given_right).sum()),
    )


def rates(found: list[Links], coverage: float) -> tuple[float, float]:
    """Share of swaps and half swaps among the most confident `coverage` of all pairs.

    Ties at the cut count at their average. Pairs without a preference may not be used.
    """
    need, taken = coverage * len(found), 0.0
    swaps = halves = 0.0
    for level in sorted({x.confidence for x in found if x.confidence > 0}, reverse=True):
        tied = [x.wrong for x in found if x.confidence == level]
        take = min(len(tied), need - taken)
        swaps += take * sum(w == 2 for w in tied) / len(tied)
        halves += take * sum(w == 1 for w in tied) / len(tied)
        taken += take
        if taken >= need - 1e-9:
            return swaps / need, halves / need
    return float("nan"), float("nan")
