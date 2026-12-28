"""Two extra comparison methods, built from the matching and memory rules of published systems.

GreedyMap       ConceptGraphs, arXiv 2309.16650, section II-A
PersistenceMap  HiPer, arXiv 2611.07662, sections III-D and III-E

They are those rules on our boxes, not the original systems: colour histograms stand in for CLIP and
DINOv2 features. Both papers build maps and do not answer questions, so confidence, evidence frames
and "unknown" are added here, in the same way for both. No learned weights; CPU only.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass, field
from math import erf, exp, sqrt

import numpy as np

from psm.memory.stays import Stay, StayBook
from psm.memory.system import blur
from psm.perception import Perceiver, same_name
from psm.schema import Answer, Array, Frame, Question
from psm.store import View
from psm.systems import Settings, assign, finish, margin_confidence
from psm.visibility import EMPTY_FRAMES

STAYS_PUT = 0.9  # greedy map: confidence kept per visit, as in the last-sighting baseline
FAR = 11.34  # 99% point of chi-square with 3 degrees of freedom: beyond it an object has moved


def cosine(a: Array, b: Array) -> float:
    return float(a @ b / np.sqrt((a @ a) * (b @ b)))


def looks(a: Stay, b: Stay) -> float:
    """Colour stands in for the papers' learned features. If a detector named the boxes, the names
    count as much: both papers' features also tell what a thing is."""
    color, named = cosine(a.color, b.color), same_name(a.names, b.names)
    return color if named is None else (color + named) / 2


class ObjectMap(ABC):
    """Answers the three questions from a list of mapped objects."""

    name: str

    def __init__(self, settings: Settings, perceive: Perceiver) -> None:
        self.s, self.perceive = settings, perceive
        self.read, self.t = 0, float("-inf")

    @abstractmethod
    def add(self, frame: Frame) -> None: ...

    @abstractmethod
    def ready(self, view: View) -> None:
        """Called once per question, after all its frames were added."""

    @abstractmethod
    def find(self, box: tuple[str, str]) -> tuple[int, float] | None:
        """The mapped object in a box, and how clearly the box belongs to it."""

    @abstractmethod
    def followed(self, thing: int, t0: float, t1: float) -> float:
        """Confidence that the object was followed correctly between two times."""

    @abstractmethod
    def last(self, thing: int) -> Stay:
        """Where and when the object was last seen."""

    @abstractmethod
    def there(self, thing: int, visit: int) -> float:
        """Belief that the object is still at its last place."""

    @abstractmethod
    def apart(self, a: int, b: int) -> float:
        """Belief, at least 0.5, that two mapped objects are really two."""

    def answer(self, view: View, question: Question) -> Answer:
        if view.t < self.t:
            raise RuntimeError("queries must arrive in time order; start a new system instead")
        self.t = view.t
        for frame in view.frames[self.read :]:
            self.add(frame)
        self.read = len(view.frames)
        self.ready(view)
        q = question
        refs = [q.box_a] + ([q.box_b] if q.box_b else [])
        for ref in refs:
            view.box(ref)  # raises if the question itself points past t
        found = [f for r in refs if (f := self.find((r.frame_id, r.box_id)))]
        if len(found) < len(refs):
            return finish(q, self.s, None, 0.0, [], "box_not_placed")
        things, trust = [i for i, _ in found], float(np.prod([p for _, p in found]))
        frames = [r.frame_id for r in refs]
        if q.type == "same_object":
            if things[0] == things[1]:
                trust *= self.followed(things[0], *sorted(view.frame(f).t for f in frames))
                return finish(q, self.s, "same", trust, frames, "same_mapped_object")
            p = self.apart(*things)
            return finish(q, self.s, "different", p, frames, "different_mapped_objects")

        last, newest = [self.last(i) for i in things], view.frames[-1]
        for ref, i in zip(refs, things, strict=True):
            trust *= self.followed(i, view.frame(ref.frame_id).t, view.t)
        frames += [s.last_frame for s in last]
        status = {
            k: "observed_now" if s.last_frame == newest.frame_id else "remembered"
            for k, s in zip("ab", last, strict=False)
        }
        if q.type == "last_seen":
            s = last[0]
            value = {
                "frame_id": s.last_frame,
                "t": s.end,
                "position": [float(x) for x in s.center],
            }
            return finish(q, self.s, value, trust, frames, "last_mapped_place", status)
        if things[0] == things[1]:
            return finish(q, self.s, None, 0.0, [], "both_boxes_on_one_object", status)
        gap = float(last[1].center[0] - last[0].center[0])
        p = 0.5 * (1 + erf(gap / sqrt(blur(last[0]) ** 2 + blur(last[1]) ** 2) / sqrt(2)))
        guess, p = ("left", p) if p >= 0.5 else ("right", 1 - p)
        still = self.there(things[0], newest.visit) * self.there(things[1], newest.visit)
        return finish(q, self.s, guess, p * trust * still, frames, "mapped_places", status)


@dataclass(frozen=True)
class GreedySettings:
    near: float = 0.05  # metres, at most 0.10; the paper's 0.025 is for much denser clouds
    similar: float = 1.1  # the paper's threshold


class GreedyMap(ObjectMap):
    """Each box goes to the mapped object with the highest score, or starts a new one.

    Score = share of the box's points that have a neighbour in the object + colour similarity
    scaled to 0..1. Objects without any overlap are not considered. Nothing is ever removed.
    """

    name = "greedy_map"

    def __init__(self, settings: Settings, perceive: Perceiver) -> None:
        super().__init__(settings, perceive)
        self.g = GreedySettings(**settings.rivals.get(self.name, {}))
        self.things: list[Stay] = []  # used as a merged surface with colour and frames
        self.visit: list[int] = []  # of the last sighting
        self.of: dict[tuple[str, str], tuple[int, float]] = {}

    def add(self, frame: Frame) -> None:
        for d in self.perceive(frame):
            low, high = d.points.min(axis=0) - self.g.near, d.points.max(axis=0) + self.g.near
            scores, alone = {}, Stay(-1, frame.visit)
            alone.add(d)
            for s in self.things:
                if (s.low > high).any() or (s.high < low).any():
                    continue
                shared = float((s.distance(d.points) <= self.g.near).mean())
                if shared > 0:
                    scores[s.index] = shared + looks(alone, s) / 2 + 0.5
            # The runner-up is the next object, or "a new one", which scores the threshold.
            ranked = sorted(scores, key=lambda i: (-scores[i], i))
            best = scores[ranked[0]] if ranked else 0.0
            second = max([scores[i] for i in ranked[1:2]] + [self.g.similar])
            if best > self.g.similar:
                i, sure = ranked[0], margin_confidence(2 - best, max(2 - second, 2 - best))
            else:
                i, sure = len(self.things), margin_confidence(0.0, self.g.similar - best)
                self.things.append(Stay(i, frame.visit))
                self.visit.append(frame.visit)
            self.things[i].add(d)
            self.visit[i] = frame.visit
            self.of[(d.frame_id, d.box_id)] = (i, sure)

    def ready(self, view: View) -> None:
        pass

    def find(self, box: tuple[str, str]) -> tuple[int, float] | None:
        return self.of.get(box)

    def followed(self, thing: int, t0: float, t1: float) -> float:
        return 1.0  # every box is matched to the map, not to the box before it

    def last(self, thing: int) -> Stay:
        return self.things[thing]

    def there(self, thing: int, visit: int) -> float:
        return float(STAYS_PUT ** (visit - self.visit[thing]))

    def apart(self, a: int, b: int) -> float:
        x, y = self.things[a], self.things[b]
        shared = max(
            float((x.distance(y.points) <= self.g.near).mean()),
            float((y.distance(x.points) <= self.g.near).mean()),
        )
        score = shared + looks(x, y) / 2 + 0.5
        return margin_confidence(0.0, 2 - score)


@dataclass(frozen=True)
class PersistenceSettings:
    place: float = 0.25  # weight of place against looks; the paper's value
    similar: float = 0.5  # the paper's threshold, chosen there for DINOv2 features
    survive: float = 0.9  # chance to stay put until the next visit; the paper learns it per object
    miss: float = 0.2  # chance to overlook a present object; the paper's value
    false_alarm: float = 0.001  # the paper's value
    keep: float = 0.5  # objects believed in less than this leave the map; the paper's value


@dataclass
class Thing:
    stays: list[Stay]
    links: list[tuple[float, float]] = field(default_factory=list)  # (time, confidence)


class PersistenceMap(ObjectMap):
    """Visit by visit, tracks are matched one-to-one to mapped objects by looks and place.

    A match far from the old place is a move. An unmatched object loses belief only if a frame
    looked through its place, and leaves the map when the belief falls below one half.

    The paper assumes tracks within a visit. Here they are our method's stays, and visibility is
    tested by our code, so this rival differs from our method only in linking and reasoning.
    """

    name = "persistence_map"

    def __init__(self, settings: Settings, perceive: Perceiver) -> None:
        super().__init__(settings, perceive)
        self.p = PersistenceSettings(**settings.rivals.get(self.name, {}))
        self.book = StayBook(repeats=bool(settings.memory.get("repeats", False)))
        self.visit_of: dict[str, int] = {}
        self.things: list[Thing] = []
        self.owner: dict[int, int] = {}  # stay -> object
        self.places: dict[int, tuple[int, Array, float]] = {}
        self.compared: dict[tuple[int, int], tuple[tuple[int, int], float, float]] = {}

    def add(self, frame: Frame) -> None:
        self.visit_of[frame.frame_id] = frame.visit
        self.book.add(frame, self.perceive(frame), self.perceive.look(frame))

    def ready(self, view: View) -> None:
        """Rebuilt from the tracks seen so far; earlier visits always come out the same way."""
        self.things, self.owner = [], {}
        for visit in sorted({s.visit for s in self.book.stays}):
            self._match(visit, [s for s in self.book.stays if s.visit == visit])

    def _place(self, s: Stay) -> tuple[Array, float]:
        n, center, spread = self.places.get(s.index, (0, np.zeros(3), 0.0))
        if n != len(s.frames):
            center, spread = s.center, blur(s)
            self.places[s.index] = (len(s.frames), center, spread)
        return center, spread

    def _score(self, a: Stay, b: Stay) -> tuple[float, float]:
        """Similarity, and squared distance in units of uncertainty."""
        key, size = (a.index, b.index), (len(a.frames), len(b.frames))
        if key not in self.compared or self.compared[key][0] != size:
            (ca, sa), (cb, sb) = self._place(a), self._place(b)
            away = float(((ca - cb) ** 2).sum()) / (sa**2 + sb**2)
            self.compared[key] = (size, looks(a, b), away)
        _, alike, away = self.compared[key]
        return alike + self.p.place * exp(-away / 2), away

    def _match(self, visit: int, tracks: list[Stay]) -> None:
        old = [i for i in range(len(self.things)) if self.there(i, visit) >= self.p.keep]
        scores = np.array([[self._score(t, self.last(i))[0] for i in old] for t in tracks])
        scores = scores.reshape(len(tracks), len(old))
        costs = np.where(scores >= self.p.similar, 1 + self.p.place - scores, np.inf)
        for r, c in assign(costs):
            self._join(tracks[r], old[c], scores[r, c], np.delete(scores[r], c))
        # Tracks left over: another piece of an object of this visit, or a move during the visit.
        for t in tracks:
            if t.index in self.owner:
                continue
            options = {}
            for i, thing in enumerate(self.things):
                if any(s.index in t.together for s in thing.stays) or self.last(i).visit != visit:
                    continue
                score, away = self._score(t, self.last(i))
                left = self._missed(self.last(i), visit) and self.last(i).end < t.start
                if score >= self.p.similar and (away <= FAR or left):
                    options[i] = score
            if options:
                best = max(options, key=lambda i: (options[i], -i))
                rest = [v for i, v in options.items() if i != best]
                self._join(t, best, options[best], np.array(rest))
            else:
                self.owner[t.index] = len(self.things)
                self.things.append(Thing([t]))

    def _join(self, t: Stay, thing: int, score: float, others: Array) -> None:
        top = 1 + self.p.place
        second = max(float(others.max(initial=0.0)), self.p.similar)
        sure = margin_confidence(top - score, max(top - second, top - score))
        self.things[thing].stays.append(t)
        self.things[thing].links.append((t.start, sure))
        self.owner[t.index] = thing

    def _missed(self, s: Stay, visit: int) -> bool:
        """Did at least two frames of this visit look through the place after the last sighting?"""
        seen = Counter(self.visit_of[f] for t, f in s.empty if t > s.end)
        return seen[visit] >= EMPTY_FRAMES

    def find(self, box: tuple[str, str]) -> tuple[int, float] | None:
        if box not in self.book.of:
            return None
        best, second = self.book.fit[box]
        sure = margin_confidence(2 - best, 2 - min(second, best))
        return self.owner[self.book.of[box]], sure

    def followed(self, thing: int, t0: float, t1: float) -> float:
        return min((c for t, c in self.things[thing].links if t0 < t <= t1), default=1.0)

    def last(self, thing: int) -> Stay:
        return max(self.things[thing].stays, key=lambda s: (s.end, s.index))

    def there(self, thing: int, visit: int) -> float:
        """The persistence filter: belief drops with every visit and with every seen absence."""
        s, belief = self.last(thing), 1.0
        for v in range(s.visit, visit + 1):
            missed = self._missed(s, v)
            if v > s.visit or missed:
                belief *= self.p.survive
            if missed:
                here = belief * self.p.miss
                belief = here / (here + (1 - belief) * (1 - self.p.false_alarm))
        return belief

    def apart(self, a: int, b: int) -> float:
        x, y = self.things[a].stays, self.things[b].stays
        if any(s.index in t.together for s in x for t in y):
            return 1.0
        score = max(self._score(s, t)[0] for s in x for t in y)
        return margin_confidence(0.0, 1 + self.p.place - score)
