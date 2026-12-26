"""Baseline 2: match every new box to the nearest stored object and keep its last position.

It never notices that a remembered spot has been seen empty, and never revises a match.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from psm.perception import Detection, Perceiver
from psm.schema import Answer, Question
from psm.store import View
from psm.systems import (
    Settings,
    assign,
    cost,
    finish,
    last_seen_value,
    left_right,
    margin_confidence,
    separation,
)

VISIT_DECAY = 0.9  # confidence kept for each visit since the object was last seen


@dataclass
class Track:
    last: Detection
    links: list[tuple[float, float]]  # (time, confidence) of each match after the first

    def sure(self, t0: float, t1: float) -> float:
        """Confidence that the track followed one object between two times: its weakest link."""
        return min((c for t, c in self.links if t0 < t <= t1), default=1.0)


class LastSighting:
    name = "last_sighting"

    def __init__(self, settings: Settings, perceive: Perceiver) -> None:
        self.s, self.perceive = settings, perceive
        self.tracks: list[Track] = []
        self.owner: dict[tuple[str, str], int] = {}
        self.detections: dict[tuple[str, str], Detection] = {}
        self.read = 0
        self.t = float("-inf")

    def answer(self, view: View, question: Question) -> Answer:
        if view.t < self.t:
            raise RuntimeError("queries must arrive in time order; start a new system instead")
        self.t = view.t
        for frame in view.frames[self.read :]:
            self._ingest(self.perceive(frame))
        self.read = len(view.frames)
        return self._answer(view, question)

    def _ingest(self, detections: tuple[Detection, ...]) -> None:
        old = len(self.tracks)
        costs = np.array([[cost(d, tr.last, self.s) for tr in self.tracks] for d in detections])
        pairs = dict(assign(costs.reshape(len(detections), old)))
        for i, d in enumerate(detections):
            key = (d.frame_id, d.box_id)
            self.detections[key] = d
            if i in pairs:
                j = pairs[i]
                others = np.delete(costs[i], j)
                second = float(others.min()) if others.size else float("inf")
                sure = margin_confidence(float(costs[i, j]), max(second, float(costs[i, j])))
                self.tracks[j].links.append((d.t, sure))
                self.tracks[j].last = d
                self.owner[key] = j
            else:
                self.owner[key] = len(self.tracks)
                self.tracks.append(Track(d, []))

    def _answer(self, view: View, q: Question) -> Answer:
        refs = [q.box_a] + ([q.box_b] if q.box_b else [])
        keys = [(r.frame_id, r.box_id) for r in refs]
        for ref in refs:
            view.box(ref)  # raises if the question itself points past t
        if any(k not in self.owner for k in keys):
            return finish(q, self.s, None, 0.0, [], "no_depth_in_box")
        ids = [self.owner[k] for k in keys]
        tracks = [self.tracks[i] for i in ids]
        boxes = [self.detections[k] for k in keys]
        asked = [k[0] for k in keys]
        if q.type == "same_object":
            t0, t1 = sorted(d.t for d in boxes)
            if ids[0] == ids[1]:
                sure = tracks[0].sure(t0, t1)
                return finish(q, self.s, "same", sure, asked, "same_track")
            sure = 1.0 - 0.5 * float(np.exp(-separation(boxes[0], boxes[1], self.s)))
            return finish(q, self.s, "different", sure, asked, "different_tracks")

        visit = view.frames[-1].visit
        sure = 1.0
        for track, box in zip(tracks, boxes, strict=True):
            sure *= track.sure(box.t, view.t) * VISIT_DECAY ** (visit - track.last.visit)
        last = [tr.last for tr in tracks]
        now = view.frames[-1].frame_id
        status = {
            k: "observed_now" if d.frame_id == now else "remembered"
            for k, d in zip("ab", last, strict=False)
        }
        evidence = asked + [d.frame_id for d in last]
        if q.type == "left_right":
            if ids[0] == ids[1]:
                return finish(q, self.s, None, 0.0, [], "both_boxes_in_one_track", status)
            guess, p = left_right(*last)
            return finish(q, self.s, guess, p * sure, evidence, "last_positions", status)
        value = last_seen_value(last[0])
        return finish(q, self.s, value, sure, evidence, "last_position", status)
