"""Baseline 1: look only at the newest frame. If the object is not matched there, say unknown."""

from __future__ import annotations

import numpy as np

from psm.perception import Detection, Perceiver
from psm.schema import Answer, BoxRef, Question
from psm.store import View
from psm.systems import (
    Settings,
    assign,
    cost,
    find,
    finish,
    last_seen_value,
    left_right,
    margin_confidence,
)


class LatestView:
    name = "latest_view"

    def __init__(self, settings: Settings, perceive: Perceiver) -> None:
        self.s, self.perceive = settings, perceive

    def answer(self, view: View, question: Question) -> Answer:
        q, newest = question, view.frames[-1]
        refs = [q.box_a] + ([q.box_b] if q.box_b else [])
        seen = self.perceive(newest)
        asked = [find(self.perceive(view.frame(r.frame_id)), r) for r in refs]
        if any(d is None for d in asked):
            return finish(q, self.s, None, 0.0, [], "no_depth_in_box")
        boxes = [d for d in asked if d is not None]
        matches = [
            self._match(r, d, seen, newest.frame_id) for r, d in zip(refs, boxes, strict=True)
        ]
        if q.type != "same_object" and len(refs) == 2 and all(matches):
            matches = self._match_apart(refs, boxes, seen, matches)
        if any(m is None for m in matches):
            return finish(q, self.s, None, 0.0, [], "not_in_latest_view")
        found = [m for m in matches if m is not None]
        sure = float(np.prod([c for _, c in found]))
        evidence = [r.frame_id for r in refs] + [newest.frame_id]
        first = found[0][0]
        if q.type == "same_object":
            same = first.box_id == found[1][0].box_id
            guess = "same" if same else "different"
            return finish(q, self.s, guess, sure, evidence, "matched_in_latest_view")
        status = {k: "observed_now" for k in "ab"[: len(refs)]}
        if q.type == "left_right":
            guess, p = left_right(first, found[1][0])
            return finish(q, self.s, guess, p * sure, evidence, "matched_in_latest_view", status)
        value = last_seen_value(first)
        return finish(q, self.s, value, sure, evidence, "matched_in_latest_view", status)

    def _match(
        self, ref: BoxRef, asked: Detection, seen: tuple[Detection, ...], newest: str
    ) -> tuple[Detection, float] | None:
        if ref.frame_id == newest:
            return asked, 1.0
        ranked = sorted((cost(asked, d, self.s), i) for i, d in enumerate(seen))
        if not ranked or not np.isfinite(ranked[0][0]):
            return None
        second = ranked[1][0] if len(ranked) > 1 else float("inf")
        return seen[ranked[0][1]], margin_confidence(ranked[0][0], second)

    def _match_apart(
        self,
        refs: list[BoxRef],
        boxes: list[Detection],
        seen: tuple[Detection, ...],
        matches: list[tuple[Detection, float] | None],
    ) -> list[tuple[Detection, float] | None]:
        """A left/right question is about two objects, so they may not share one box."""
        a, b = matches
        if a is None or b is None or a[0].box_id != b[0].box_id:
            return matches
        costs = np.array([[cost(d, s, self.s) for s in seen] for d in boxes])
        pairs = dict(assign(costs))
        return [
            (seen[pairs[i]], 0.5 * float(np.exp(-0.25 * costs[i, pairs[i]])))
            if i in pairs
            else None
            for i in range(len(refs))
        ]
