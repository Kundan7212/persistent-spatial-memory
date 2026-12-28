"""Boxes -> stays. A stay is one object standing at one place during one visit.

A box joins a stay when its surface lands on the stay's surface and the stay, projected into the
frame, fills the same box. Two boxes in one frame never join the same stay. A stay whose place has
been seen empty is closed, so whatever turns up there later starts a new one.

Two boxes in one frame are two things, if the boxes come from labels. A detector may box one thing
twice, or a thing and a part of it. With `repeats`, two boxes of which one lies mostly inside the
other are therefore no proof, only noted.

Everything here is fed one frame at a time and never revised, so it cannot depend on the future.
Whether two stays are the same object is a separate question: see identity.py.
"""

from __future__ import annotations

from collections import Counter
from copy import copy
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree

from psm.perception import Detection, Look, same_name
from psm.schema import Array, Box, Frame
from psm.visibility import EMPTY_FRAMES, seen_past

REACH = 0.10  # metres: a surface point this close to a stay may belong to it
VOXEL = 0.05  # metres: resolution of the remembered surface
MIN_OUTLINE = 0.5  # overlap needed to recognise a box that has no usable depth
MIN_FIT = 0.2  # weakest fit (votes + outline overlap, at most 2) that can join a box to a stay
OUTLINE_POINTS = 300  # surface points used to draw a stay's outline
PLACE_POINTS = 150  # surface points used to test whether a place is empty
NAMED = 0.5  # what a box's name counts for a stay whose boxes all have it; the fit adds up to 2
NEARBY = 1.0  # metres: stays further than this from a box are not compared with it
BORDER = 4  # pixels: a box this close to the edge of the colour image may be cut off
INSIDE = 0.6  # share of the smaller box that must lie in the larger one to count as inside it
SURE_PLACE = 3  # boxes needed before "seen empty" is believed; see docs/DECISIONS.md D23


@dataclass(eq=False)
class Stay:
    index: int
    visit: int
    points: Array = field(default_factory=lambda: np.zeros((0, 3)))
    hits: Array = field(default_factory=lambda: np.zeros(0))
    color: Array = field(default_factory=lambda: np.zeros(0))  # sum of histograms
    names: Counter[str] = field(default_factory=Counter)  # what a detector called it, how often
    frames: list[tuple[float, str]] = field(default_factory=list)
    together: dict[int, str] = field(default_factory=dict)  # stay boxed beside it -> a frame
    inside: set[int] = field(default_factory=set)  # stays only boxed inside, or around, this one
    empty: list[tuple[float, str]] = field(default_factory=list)  # frames that saw it empty
    whole: bool = False  # at least one box with depth did not touch the image border
    tree: cKDTree | None = None
    low: Array = field(default_factory=lambda: np.full(3, np.inf))
    high: Array = field(default_factory=lambda: np.full(3, -np.inf))

    def add(self, d: Detection) -> None:
        points = np.concatenate([self.points, d.points])
        hits = np.concatenate([self.hits, np.ones(len(d.points))])
        keys = np.floor(points / VOXEL).astype(np.int64)
        _, group = np.unique(keys, axis=0, return_inverse=True)
        group = group.ravel()
        self.hits = np.bincount(group, weights=hits)
        self.points = np.stack(
            [np.bincount(group, weights=points[:, i] * hits) / self.hits for i in range(3)], axis=1
        )
        self.color = d.color.copy() if not len(self.color) else self.color + d.color
        if d.name:
            self.names[d.name] += 1
        self.low = np.minimum(self.low, d.points.min(axis=0))
        self.high = np.maximum(self.high, d.points.max(axis=0))
        self.frames.append((d.t, d.frame_id))
        self.tree = None

    def distance(self, points: Array) -> Array:
        if self.tree is None:
            self.tree = cKDTree(self.points)
        return np.asarray(self.tree.query(points, distance_upper_bound=REACH)[0])

    @property
    def start(self) -> float:
        return self.frames[0][0]

    @property
    def end(self) -> float:
        return self.frames[-1][0]

    @property
    def first_frame(self) -> str:
        return self.frames[0][1]

    @property
    def last_frame(self) -> str:
        return self.frames[-1][1]

    def empty_since(self) -> list[tuple[float, str]]:
        """Frames after the last sighting that looked through this place. One or two boxes often
        have their depth on something else, so places known only from those are not judged."""
        if len(self.frames) < SURE_PLACE:
            return []
        return [e for e in self.empty if e[0] > self.end]

    def corners(self) -> tuple[Array, Array]:
        """Low and high corner of the remembered surface, ignoring rarely hit stray points."""
        low, high = np.zeros(3), np.zeros(3)
        for i in range(3):
            order = np.argsort(self.points[:, i])
            share = np.cumsum(self.hits[order]) / self.hits.sum()
            value = self.points[order, i]
            low[i] = value[int(np.searchsorted(share, 0.02))]
            high[i] = value[min(int(np.searchsorted(share, 0.98)), len(share) - 1)]
        return low, high

    @property
    def center(self) -> Array:
        low, high = self.corners()
        return np.asarray((low + high) / 2)


def outline(stay: Stay, frame: Frame, look: Look) -> Array | None:
    """The box this stay would fill in the frame, or None when most of it is behind the camera."""
    pose, k = frame.world_from_camera, frame.k_color
    c = (stay.points[:: 1 + len(stay.points) // OUTLINE_POINTS] - pose[:3, 3]) @ pose[:3, :3]
    front = c[:, 2] > 0.2
    if front.sum() < 0.5 * len(c):
        return None
    c = c[front]
    u = k[0, 0] * c[:, 0] / c[:, 2] + k[0, 2]
    v = k[1, 1] * c[:, 1] / c[:, 2] + k[1, 2]
    u.sort()
    v.sort()
    cut = int(0.02 * len(u))  # a few stray points are ignored on every side
    w, h = look.size
    box = np.array([u[cut], v[cut], u[-1 - cut], v[-1 - cut]])
    return np.asarray(np.clip(box, 0, [w, h, w, h]))


def overlap(a: Array, b: Array) -> float:
    """Intersection over union of two boxes."""
    w, h = np.minimum(a[2:], b[2:]) - np.maximum(a[:2], b[:2])
    if w <= 0 or h <= 0:
        return 0.0
    area = float((a[2:] - a[:2]).prod() + (b[2:] - b[:2]).prod()) - w * h
    return float(w * h / area)


def shared(a: Array, b: Array) -> float:
    """Share of the smaller box that both boxes cover."""
    w, h = np.maximum(0, np.minimum(a[2:], b[2:]) - np.maximum(a[:2], b[:2]))
    return float(w * h / max(min((a[2:] - a[:2]).prod(), (b[2:] - b[:2]).prod()), 1e-9))


class StayBook:
    """All stays so far, updated one frame at a time."""

    def __init__(self, visibility: bool = True, repeats: bool = False) -> None:
        self.visibility, self.repeats = visibility, repeats
        self.stays: list[Stay] = []
        self.of: dict[tuple[str, str], int] = {}  # (frame, box) -> stay
        self.outline_only: set[tuple[str, str]] = set()  # boxes joined without depth
        self.fit: dict[tuple[str, str], tuple[float, float]] = {}  # its fit, and the runner-up's

    def add(self, frame: Frame, found: tuple[Detection, ...], look: Look) -> None:
        if self.visibility:
            self._look_at_places(frame, look)
        here = [
            s for s in self.stays if s.visit == frame.visit and len(s.empty_since()) < EMPTY_FRAMES
        ]
        fits = self._fits(frame, found, look, here)
        rows, cols = linear_sum_assignment(-np.where(fits > MIN_FIT, fits, 0.0))
        joined = {r: c for r, c in zip(rows, cols, strict=True) if fits[r, c] > MIN_FIT}
        seen, boxes = [], [d.xyxy for d in found]
        for i, d in enumerate(found):
            key = (d.frame_id, d.box_id)
            if i in joined:
                stay = here[joined[i]]
                best, others = float(fits[i, joined[i]]), np.delete(fits[i], joined[i])
                self.fit[key] = (best, float(others.max(initial=0.0)))
            else:
                stay = Stay(len(self.stays), frame.visit)
                self.stays.append(stay)
                self.fit[key] = (2.0, float(fits[i].max(initial=0.0)))
            stay.add(d)
            w, h = look.size
            stay.whole |= bool(
                d.xyxy[:2].min() >= BORDER and (d.xyxy[2:] <= [w - BORDER, h - BORDER]).all()
            )
            self.of[key] = stay.index
            seen.append(stay)
        for stay, box in self._without_depth(frame, look, [s for s in here if s not in seen]):
            seen.append(stay)
            boxes.append(box)
        for i, s in enumerate(seen):
            for j, o in enumerate(seen):
                if i != j and self.repeats and shared(boxes[i], boxes[j]) > INSIDE:
                    s.inside.add(o.index)
                elif i != j:
                    s.together[o.index] = frame.frame_id

    def _without_depth(
        self, frame: Frame, look: Look, free: list[Stay]
    ) -> list[tuple[Stay, Array]]:
        """Recognise boxes that hold no usable depth by their outline alone.

        This tells who is in the box and when, but not where, so the stay's surface is unchanged.
        """
        boxes = [b for b in frame.boxes if (frame.frame_id, b.box_id) not in self.of]
        if not boxes or not free:
            return []
        shapes = [outline(s, frame, look) for s in free]
        fits = np.array(
            [[0.0 if o is None else overlap(np.array(b.xyxy), o) for o in shapes] for b in boxes]
        )
        seen = []
        rows, cols = linear_sum_assignment(-np.where(fits > MIN_OUTLINE, fits, 0.0))
        for r, c in zip(rows.tolist(), cols.tolist(), strict=True):
            if fits[r, c] > MIN_OUTLINE:
                key, stay = (frame.frame_id, boxes[r].box_id), free[c]
                self.of[key] = stay.index
                self.fit[key] = (float(fits[r, c]), float(np.delete(fits[r], c).max(initial=0.0)))
                self.outline_only.add(key)
                stay.frames.append((frame.t, frame.frame_id))
                seen.append((stay, np.array(boxes[r].xyxy)))
        return seen

    def with_outline(self, frame: Frame, box: Box, look: Look) -> StayBook:
        """The same book with one more box in it: an asked one that holds no usable depth.

        The places of its visit known by now are drawn into its frame, and the best fit is taken.
        A copy, so that what is remembered never depends on which questions were asked.
        """
        key = (frame.frame_id, box.box_id)
        taken = {self.of.get((frame.frame_id, b.box_id)) for b in frame.boxes}
        fits = []
        for s in self.stays:
            if s.visit == frame.visit and s.index not in taken:
                shape = outline(s, frame, look)
                fits.append((0.0 if shape is None else overlap(np.array(box.xyxy), shape), s.index))
        fits.sort(key=lambda x: (-x[0], x[1]))
        if not fits or fits[0][0] <= 0:
            return self
        book, stay = copy(self), copy(self.stays[fits[0][1]])
        stay.frames = sorted([*stay.frames, (frame.t, frame.frame_id)])
        book.stays = [stay if s.index == stay.index else s for s in self.stays]
        book.of = {**self.of, key: stay.index}
        book.fit = {**self.fit, key: (fits[0][0], fits[1][0] if len(fits) > 1 else 0.0)}
        return book

    def _fits(
        self, frame: Frame, found: tuple[Detection, ...], look: Look, here: list[Stay]
    ) -> Array:
        """Votes (share of the box's surface nearest to the stay) plus outline overlap, and more or
        less if the box has a name that the stay's boxes often, or never, had."""
        fits = np.zeros((len(found), len(here)))
        if not len(found) or not len(here):
            return fits
        lows, highs = np.stack([s.low for s in here]), np.stack([s.high for s in here])
        outlines: dict[int, Array | None] = {}
        for i, d in enumerate(found):
            low, high = d.points.min(axis=0), d.points.max(axis=0)
            apart = np.linalg.norm(np.maximum(0, np.maximum(lows - high, low - highs)), axis=1)
            close = np.flatnonzero(apart < REACH)
            if len(close):
                away = np.stack([here[j].distance(d.points) for j in close])
                near = np.isfinite(away.min(axis=0))
                votes = np.bincount(away.argmin(axis=0)[near], minlength=len(close))
                fits[i, close] = votes / len(d.points)
            for j in np.flatnonzero(apart < NEARBY).tolist():
                if j not in outlines:
                    outlines[j] = outline(here[j], frame, look)
                box = outlines[j]
                fits[i, j] += 0.0 if box is None else overlap(d.xyxy, box)
                alike = same_name({d.name: 1} if d.name else {}, here[j].names)
                if alike is not None and fits[i, j] > 0:
                    fits[i, j] += NAMED * (2 * alike - 1)
        return fits

    def _look_at_places(self, frame: Frame, look: Look) -> None:
        if not self.stays:
            return
        clouds = [
            s.points[:: max(1, len(s.points) // PLACE_POINTS)][:PLACE_POINTS] for s in self.stays
        ]
        through = seen_past(frame.world_from_camera, look.k, look.depth, clouds)
        for i in np.flatnonzero(through):
            self.stays[i].empty.append((frame.t, frame.frame_id))
