"""What do the observations up to time t support? Written rules: docs/EVAL_PROTOCOL.md section 6.

Principle: two different worlds that would produce the same frames up to t must get the same label.
So these rules use only things visible in the frames: which boxes were seen, unbroken chains,
places, and spots seen empty. The true identity is used only inside an unbroken chain.

Assumption S, stated in the report: an object found where one with the same look was left is the
same object, and it stayed there in between.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from psm.eval.truth import RoomTruth
from psm.schema import Array, Frame
from psm.visibility import EMPTY_FRAMES as EMPTY_FRAMES
from psm.visibility import PAST_MARGIN as PAST_MARGIN
from psm.visibility import seen_past as through

Depth = npt.NDArray[np.float32]

SAME_PLACE = 0.15  # metres between centres
TOO_CLOSE = 0.10  # metres along x, between the places last seen
FLIPS = {
    "stay": "an object with a look-alike is not proven to be the same just by standing there still",
    "elimination": "an object without a look-alike is the same one, though its old spot was not "
    "rechecked",
    "stale": "a place seen only in an earlier visit still counts as known now",
}


@dataclass
class Anchor:
    """One object of one look staying at one place, from its first to its last sighting there."""

    look: str
    center: Array
    start: float
    end: float
    truth: list[str]
    maybe: set[int] = field(default_factory=set)  # earlier anchors it might continue
    before: int | None = None  # earlier anchor it certainly continues


class RoomEvidence:
    """Everything about a room that does not depend on the query time."""

    def __init__(self, truth: RoomTruth, frames: tuple[Frame, ...]) -> None:
        self.truth = truth
        self.t = {f.frame_id: f.t for f in frames}
        self.visit = {f.frame_id: f.visit for f in frames}
        self.frames = frames
        self.times = [f.t for f in frames]
        self.visits = [f.visit for f in frames]
        self.empty: dict[tuple[str, int], list[float]] = {}  # times a spot was seen empty
        self._find_empty()
        self.sightings: list[tuple[float, str, int]] = []
        for frame in frames:
            for oid in truth.boxes.get(frame.frame_id, {}).values():
                k = truth.objects[oid].at(frame.t)
                if k is None:
                    raise ValueError(f"{frame.frame_id}: box on {oid}, which is not in the room")
                self.sightings.append((frame.t, oid, k))

    def _find_empty(self) -> None:
        keys = [(o, k) for o, v in self.truth.objects.items() for k in range(len(v.placements))]
        self.empty = {key: [] for key in keys}
        if not keys:
            return
        clouds = [np.array(self.truth.objects[o].placements[k].points) for o, k in keys]
        for frame in self.frames:
            _, depth = frame.images()
            for i in np.flatnonzero(seen_past(frame, depth, clouds)):
                self.empty[keys[i]].append(frame.t)

    def at(self, t: float, flips: frozenset[str] = frozenset()) -> AsOfEvidence:
        return AsOfEvidence(self, t, flips)


def seen_past(frame: Frame, depth: Depth, clouds: list[Array]) -> npt.NDArray[np.bool_]:
    """The shared geometry test, applied here to the object's true surface points."""
    return through(frame.world_from_camera, frame.k_depth, depth, clouds)


class AsOfEvidence:
    """Links between sightings that the frames up to t can justify."""

    def __init__(self, room: RoomEvidence, t: float, flips: frozenset[str] = frozenset()) -> None:
        """`flips` names judgement calls to reverse, for the sensitivity table only (FLIPS)."""
        self.room, self.t, self.flips = room, t, flips
        self.anchors: list[Anchor] = []
        self.of: dict[tuple[float, str], int] = {}  # (time, object) -> anchor
        self._stay_links()
        self._elimination_links()
        self.part = self._components()

    # -- building the links ------------------------------------------------------------------

    def _seen_empty(self, oid: str, k: int, after: float, before: float) -> bool:
        times = [x for x in self.room.empty[(oid, k)] if after < x < before]
        return len(times) >= EMPTY_FRAMES

    def _stay_links(self) -> None:
        """Join sightings into chains (rule I1), then chains at one place (assumption S)."""
        truth = self.room.truth
        latest: dict[tuple[str, int], int] = {}  # open chain per object and placement
        spot: list[tuple[str, int]] = []  # placement used to test an anchor's spot for emptiness
        for t, oid, k in self.room.sightings:
            if t > self.t:
                break
            i = latest.get((oid, k))
            if i is not None and t - self.anchors[i].end > truth.chain_gap:
                i = None
            if i is None:
                look = truth.objects[oid].look
                center = np.array(truth.objects[oid].placements[k].center)
                for j, a in enumerate(self.anchors):
                    near = a.look == look and np.linalg.norm(a.center - center) < SAME_PLACE
                    if near and "stay" in self.flips and self._twin_exists(oid):
                        near = False
                    if near and not self._seen_empty(*spot[j], a.end, t):
                        i = j
                if i is None:
                    i = len(self.anchors)
                    self.anchors.append(Anchor(look, center, t, t, []))
                    spot.append((oid, k))
            a = self.anchors[i]
            a.end = t
            if oid not in a.truth:
                a.truth.append(oid)
            latest[(oid, k)] = i
            self.of[(t, oid)] = i
        self.spot = spot

    def _twin_exists(self, oid: str) -> bool:
        """Does the room ever hold a second object with this look? (True identities.)"""
        objects = self.room.truth.objects
        return sum(o.look == objects[oid].look for o in objects.values()) > 1

    def _elimination_links(self) -> None:
        """An object at a new place continues an old one only if that is the sole possibility."""
        order = sorted(range(len(self.anchors)), key=lambda i: self.anchors[i].start)
        heads: dict[str, set[int]] = {}
        for i in order:
            a = self.anchors[i]
            group = heads.setdefault(a.look, set())
            candidates = {c for c in group if self.anchors[c].end < a.start}
            if self.room.truth.still_during_visit:
                candidates = {c for c in candidates if not self._same_visit(c, i)}
            rivals = [
                r
                for r in order
                if r != i
                and self.anchors[r].look == a.look
                and self._overlap(i, r)
                and any(self.anchors[r].start > self.anchors[c].end for c in candidates)
            ]
            sole = next(iter(candidates)) if len(candidates) == 1 else None
            if (
                sole is not None
                and not rivals
                and (
                    self._seen_empty(*self.spot[sole], self.anchors[sole].end, self.t + 1e-9)
                    or ("elimination" in self.flips and not self._twin_exists(self.spot[sole][0]))
                )
            ):
                a.before = sole
                group.discard(sole)
            else:
                a.maybe = candidates
            group.add(i)

    def _overlap(self, i: int, j: int) -> bool:
        a, b = self.anchors[i], self.anchors[j]
        return a.start <= b.end and b.start <= a.end

    def _same_visit(self, i: int, j: int) -> bool:
        a, b = self.anchors[i], self.anchors[j]
        return self._visit(a.end) == self._visit(b.start)

    def _visit(self, t: float) -> int:
        return self.room.visits[bisect_right(self.room.times, t) - 1]

    def _components(self) -> list[int]:
        part = list(range(len(self.anchors)))
        for i in sorted(part, key=lambda i: self.anchors[i].start):
            before = self.anchors[i].before
            if before is not None:
                part[i] = part[before]
        return part

    # -- questions ---------------------------------------------------------------------------

    def members(self, component: int) -> list[int]:
        return [i for i, p in enumerate(self.part) if p == component]

    def identity(self, t_a: float, a: str, t_b: float, b: str) -> str | None:
        """'same', 'different', or None when the frames leave both possible."""
        i, j = self.of[(t_a, a)], self.of[(t_b, b)]
        if self.anchors[i].look != self.anchors[j].look:
            return "different"
        if self.part[i] == self.part[j]:
            return "same"
        left, right = self.members(self.part[i]), self.members(self.part[j])
        if any(self._overlap(x, y) for x in left for y in right):
            return "different"
        if self.room.truth.still_during_visit and any(
            self._visits(x) & self._visits(y) for x in left for y in right
        ):
            return "different"
        return None

    def _visits(self, i: int) -> set[int]:
        a = self.anchors[i]
        return set(range(self._visit(a.start), self._visit(a.end) + 1))

    def last_anchor(self, t_a: float, a: str) -> tuple[int, bool]:
        """Latest anchor of A's component, and whether nothing later might also be A."""
        component = self.part[self.of[(t_a, a)]]
        mine = set(self.members(component))
        last = max(mine, key=lambda i: self.anchors[i].end)
        clear = not any(v.maybe & mine for i, v in enumerate(self.anchors) if i not in mine)
        return last, clear

    def last_place(self, t_a: float, a: str) -> Array:
        """Where the frames last showed A. A may have moved since without anyone seeing it."""
        last, _ = self.last_anchor(t_a, a)
        end = self.anchors[last].end
        shown = next(o for (t, o), i in self.of.items() if i == last and t == end)
        center = self.room.truth.objects[shown].center(end)
        assert center is not None
        return center

    def location_now(self, t_a: float, a: str) -> str:
        """'ok', or the reason the present location is not supported."""
        last, clear = self.last_anchor(t_a, a)
        if not clear:
            return "identity_ambiguous"
        anchor = self.anchors[last]
        if self._seen_empty(*self.spot[last], anchor.end, self.t + 1e-9):
            return "seen_empty"
        if "stale" not in self.flips and self._visit(anchor.end) != self._visit(self.t):
            return "stale_not_rechecked"
        return "ok"

    def alike_seen(self, a: str) -> bool:
        """Have at least two objects with A's look been seen by t? (True identities.)"""
        look = self.room.truth.objects[a].look
        return len({o for (_, o) in self.of if self.room.truth.objects[o].look == look}) > 1
