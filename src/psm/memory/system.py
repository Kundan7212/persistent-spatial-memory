"""Our method: stays, kept explanations, and three question handlers that may say "unknown".

An answer needs two things: the identity must be settled by the kept hypotheses, and the location
must still be backed by evidence. When either fails, the reason says which.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass, replace
from math import erf, exp, sqrt

from psm.memory.identity import Hypothesis, Linker, MemorySettings, hypotheses, was_left
from psm.memory.stays import Stay, StayBook
from psm.perception import Perceiver
from psm.schema import Answer, BoxRef, Question
from psm.store import View
from psm.systems import Settings, finish

STALE = 0.4  # confidence kept for "now" when the object was not seen during this visit
REFUTED = 0.1  # ... when its last known place has been seen empty
UNPROVEN = 0.45  # ... when something unlinked could still be the same object
ALIKE = -2.5  # below this score two stays look too different to be one object that moved


@dataclass(frozen=True)
class Whereabouts:
    """Where an object was last seen, over all kept hypotheses."""

    stay: Stay
    sure: float  # share of the hypotheses that agree
    status: str  # observed_now, remembered or refuted
    rival: Stay | None  # seen later, unlinked, and possibly the same object


class Memory:
    name = "ours"

    def __init__(self, settings: Settings, perceive: Perceiver) -> None:
        self.s, self.perceive = settings, perceive
        self.m = MemorySettings(**settings.memory)
        self.book = StayBook(self.m.visibility, self.m.repeats)
        self.linker = Linker(self.m)
        # What the current question uses. These differ from the above only if an asked box had to be
        # added to the book for this question; what was worked out with it must not be kept.
        self.now, self.link = self.book, self.linker
        self.found: list[Whereabouts] = []  # where the asked objects were last, as answered
        self.read, self.t = 0, float("-inf")

    def answer(self, view: View, question: Question) -> Answer:
        if view.t < self.t:
            raise RuntimeError("queries must arrive in time order; start a new system instead")
        self.t = view.t
        for frame in view.frames[self.read :]:
            self.book.add(frame, self.perceive(frame), self.perceive.look(frame))
        self.read = len(view.frames)

        refs = [question.box_a] + ([question.box_b] if question.box_b else [])
        boxes = [view.box(ref) for ref in refs]  # raises if the question points past t
        keys, self.now, self.found = [(r.frame_id, r.box_id) for r in refs], self.book, []
        for (name, box_id), box in zip(keys, boxes, strict=True):
            if self.m.outlines and (name, box_id) not in self.now.of:
                frame = view.frame(name)
                self.now = self.now.with_outline(frame, box, self.perceive.look(frame))
        self.link = self.linker if self.now is self.book else Linker(self.m)
        if any(k not in self.now.of for k in keys):
            return finish(question, self.s, None, 0.0, [], "box_not_placed")
        asked = [self.now.stays[self.now.of[k]] for k in keys]
        sure = [self._box_sure(r) for r in refs]
        kept = hypotheses(self.now.stays, [s.index for s in asked], self.link)
        if question.type == "same_object":
            return self._same(question, asked, sure, kept)
        if question.type == "last_seen":
            return self._last_seen(view, question, asked[0], sure[0], kept)
        return self._left_right(view, question, asked, sure, kept)

    def _box_sure(self, ref: BoxRef) -> float:
        """Chance that this box was put in the right stay, from its fit and the runner-up's."""
        best, second = self.now.fit[(ref.frame_id, ref.box_id)]
        w = self.m.weights["box"]
        return 1 / (1 + exp(-(w[0] * best + w[1] * second + w[2])))

    # -- same object? ------------------------------------------------------------------------

    def _same(
        self, q: Question, asked: list[Stay], sure: list[float], kept: list[Hypothesis]
    ) -> Answer:
        a, b = sorted(asked, key=lambda s: (s.start, s.index))
        frames = [r.frame_id for r in (q.box_a, q.box_b) if r]
        trust = sure[0] * sure[1]
        if a is b:
            return finish(q, self.s, "same", 0.5 + trust / 2, frames, "same_stay")
        p = sum(h.weight for h in kept if b.index in h.group(a.index))
        if p >= 0.5:
            best = next(h for h in kept if b.index in h.group(a.index))
            frames += self._chain(best.group(a.index), a, b)
            return finish(q, self.s, "same", 0.5 + trust * (p - 0.5), frames, "linked_stays")
        why, proof = self._apart(a, b, kept[0])
        p_apart = 0.5 + trust * (0.5 - p)
        if why is None and self.m.answerability:
            return finish(q, self.s, "different", UNPROVEN * p_apart, frames, "could_have_moved")
        return finish(q, self.s, "different", p_apart, frames + proof, why or "not_linked")

    def _chain(self, group: tuple[int, ...], a: Stay, b: Stay) -> list[str]:
        """Frames on both sides of each link between two stays, and any that saw a place empty."""
        stays = [self.now.stays[i] for i in group]
        ends = sorted((stays.index(a), stays.index(b)))
        stays = stays[ends[0] : ends[1] + 1]
        out = []
        for x, y in itertools.pairwise(stays):
            out += [x.last_frame, y.first_frame]
            if was_left(x):
                out += [f for _, f in x.empty_since()[:2]]
        return out

    def _apart(self, a: Stay, b: Stay, best: Hypothesis) -> tuple[str | None, list[str]]:
        """Evidence that two stays are different objects, beyond not having been linked.

        The proof may lie between other stays of the two objects. It is then only as good as the
        links to them, so it gets a reason of its own, and with it its own calibration. The frames
        also show how each asked stay is linked to the stay in the proof.
        """
        ours, theirs = best.group(a.index), best.group(b.index)
        why, proof, pair = self._groups_apart(ours, theirs)
        if pair is None:
            return why, proof
        i, j = (self.now.stays[x] for x in pair)
        if set(pair) != {a.index, b.index}:
            why = f"{why}_by_links"
        return why, self._chain(ours, a, i) + self._chain(theirs, b, j) + proof

    def _groups_apart(
        self, ours: tuple[int, ...], theirs: tuple[int, ...]
    ) -> tuple[str | None, list[str], tuple[int, int] | None]:
        """Reason, frames, and the two stays that give the proof, one of each object."""
        for i in ours:
            for j in theirs:
                if j in self.now.stays[i].together:
                    return "seen_together", [self.now.stays[i].together[j]], (i, j)
        visits = {self.now.stays[i].visit: i for i in ours}
        shared = [(visits[v], j) for j in theirs if (v := self.now.stays[j].visit) in visits]
        if shared and not self.m.moves_within_visit:
            i, j = shared[0]
            proof = [self.now.stays[i].last_frame, self.now.stays[j].last_frame]
            return "two_places_in_one_visit", proof, (i, j)
        stays = self.now.stays
        if max(self.link.alike(stays[i], stays[j]) for i in ours for j in theirs) < ALIKE:
            return "looks_different", [], None
        return None, [], None

    # -- where? ------------------------------------------------------------------------------

    def _last(self, h: Hypothesis, stay: Stay) -> int:
        """Where this explanation says that the object was last."""
        return max(h.group(stay.index), key=lambda i: (self.now.stays[i].end, i))

    def _where(self, view: View, stay: Stay, kept: list[Hypothesis]) -> Whereabouts:
        share: dict[int, float] = defaultdict(float)
        for h in kept:
            share[self._last(h, stay)] += h.weight
        top = max(share, key=lambda i: (share[i], -i))
        return self._at(view, stay, top, share[top] / sum(share.values()), kept)

    def _at(
        self, view: View, stay: Stay, top: int, sure: float, kept: list[Hypothesis]
    ) -> Whereabouts:
        """What is known about the place `top`, taken as the object's last one."""
        last_stay = self.now.stays[top]
        if last_stay.last_frame == view.frames[-1].frame_id:
            status = "observed_now"
        else:
            status = "refuted" if was_left(last_stay) else "remembered"
        group = next(h.group(stay.index) for h in kept if self._last(h, stay) == top)
        settled = status == "observed_now" or not self.m.answerability
        rival = None if settled else self._rival(group, last_stay)
        return Whereabouts(last_stay, sure, status, rival)

    def _rival(self, group: tuple[int, ...], last: Stay) -> Stay | None:
        """The best-looking stay seen after `last` that nothing proves to be another object."""
        later = [s for s in self.now.stays if s.end > last.end and s.index not in group]
        open_ = [s for s in later if self._groups_apart(group, (s.index,))[0] is None]
        return max(open_, key=lambda s: (self.link.alike(last, s), -s.index), default=None)

    def _evidence(self, first: BoxRef, w: Whereabouts) -> list[str]:
        frames = [first.frame_id, w.stay.last_frame]
        if w.status == "refuted":
            frames += [f for _, f in w.stay.empty_since()[:2]]
        if w.rival:
            frames.append(w.rival.first_frame)
        return frames

    def _last_seen(
        self, view: View, q: Question, stay: Stay, sure: float, kept: list[Hypothesis]
    ) -> Answer:
        w = self._where(view, stay, kept)
        self.found = [w]
        value = {
            "frame_id": w.stay.last_frame,
            "t": w.stay.end,
            "position": [float(x) for x in w.stay.center],
        }
        frames, confidence, reason = self._evidence(q.box_a, w), sure * w.sure, "last_stay"
        if w.rival:
            confidence, reason = confidence * UNPROVEN, "later_lookalike"
        return finish(q, self.s, value, confidence, frames, reason, {"a": w.status})

    def _left(self, i: int, j: int) -> float:
        """Chance that the first place is left of the second, given the error of both."""
        first, second = self.now.stays[i], self.now.stays[j]
        gap = float(second.center[0] - first.center[0])
        if not self.m.position_spread:
            return float(gap >= 0)
        return 0.5 * (1 + erf(gap / sqrt(blur(first) ** 2 + blur(second) ** 2) / sqrt(2)))

    def _left_right(
        self,
        view: View,
        q: Question,
        asked: list[Stay],
        sure: list[float],
        kept: list[Hypothesis],
    ) -> Answer:
        a, b = asked
        apart = [h for h in kept if b.index not in h.group(a.index)]
        if a is b or not apart:
            return finish(q, self.s, None, 0.0, [], "both_boxes_on_one_object")
        # Each explanation places both, never at one spot. The likeliest pair of places is used.
        share: dict[tuple[int, int], float] = defaultdict(float)
        for h in apart:
            share[(self._last(h, a), self._last(h, b))] += h.weight
        whole = sum(share.values())
        top = max(share, key=lambda k: (share[k], -k[0], -k[1]))
        p, trust = self._left(*top), sure[0] * sure[1] * share[top] / whole
        self.found = found = [
            self._at(view, s, i, share[top] / whole, apart) for s, i in zip(asked, top, strict=True)
        ]
        guess, p = ("left", p) if p >= 0.5 else ("right", 1 - p)
        confidence, reason = 0.5 + trust * (p - 0.5), "current_places"
        visit = view.frames[-1].visit
        if any(w.status == "refuted" for w in found):
            confidence, reason = confidence * REFUTED, "place_seen_empty"
        elif self.m.answerability and any(w.stay.visit != visit for w in found):
            confidence, reason = confidence * STALE, "not_rechecked_this_visit"
        elif any(w.rival for w in found):
            confidence, reason = confidence * UNPROVEN, "later_lookalike"
        assert q.box_b is not None
        frames = self._evidence(q.box_a, found[0]) + self._evidence(q.box_b, found[1])
        status = {k: w.status for k, w in zip("ab", found, strict=True)}
        return finish(q, self.s, guess, confidence, frames, reason, status)


def blur(s: Stay) -> float:
    """Rough 1-sigma error of a stay's centre along x: larger for big, briefly seen objects."""
    low, high = s.corners()
    return float(0.04 + 0.25 * (high[0] - low[0]) / sqrt(min(len(s.frames), 6)))


class SingleHypothesis(Memory):
    """The same method, but only the single best explanation is ever kept."""

    name = "single_hypothesis"

    def __init__(self, settings: Settings, perceive: Perceiver) -> None:
        super().__init__(settings, perceive)
        self.m = replace(self.m, beam=1)
        self.linker = Linker(self.m)
