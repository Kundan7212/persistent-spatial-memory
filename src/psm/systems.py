"""The interface every system implements, and helpers they share."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from math import erf, sqrt
from typing import Any, Protocol

import numpy as np
from scipy.optimize import linear_sum_assignment

from psm.calibrate import Curve, calibrated, decide
from psm.perception import Detection, Perceiver, appearance_distance
from psm.schema import Answer, BoxRef, Question
from psm.store import View

UNKNOWN = "unknown"
# Put before the reason of a guess that was not given as an answer
UNSURE = "low_confidence: "
UNSETTLED = "not_settled: "  # sure enough, but the frames probably cannot settle the question


@dataclass(frozen=True)
class Settings:
    """Matching settings shared by all systems. Values come from a config file."""

    appearance_gate: float = 0.35  # two boxes further apart than this cannot match
    distance_scale: float = 1.0  # metres that cost as much as a full appearance gate
    distance_cap: float = 2.0  # beyond this many scales, distance stops mattering
    threshold: float = 0.5  # answer only at or above this confidence
    memory: dict[str, Any] = field(default_factory=dict)  # settings of our method only
    rivals: dict[str, dict[str, Any]] = field(default_factory=dict)  # of rivals.py, by system
    curves: dict[str, Curve] = field(default_factory=dict)  # calibration, by question type
    settled: float = 0.0  # answer only if the frames can settle the question with this chance
    settled_curves: dict[str, Curve] = field(default_factory=dict)  # for that chance
    decision: dict[str, dict[str, Any]] = field(default_factory=dict)  # limits, curves by system

    def of(self, system: str) -> Settings:
        """The same settings with this system's own threshold and calibration."""
        return replace(self, **self.decision.get(system, {}))


def cause(reason: str) -> str:
    """The reason of a guess, whether it was given as an answer or not."""
    return reason.removeprefix(UNSURE).removeprefix(UNSETTLED)


class System(Protocol):
    name: str

    def __init__(self, settings: Settings, perceive: Perceiver) -> None: ...

    def answer(self, view: View, question: Question) -> Answer:
        """Answer from `view` alone. Queries must arrive in time order."""
        ...


def separation(a: Detection, b: Detection, s: Settings) -> float:
    """How far apart two boxes are in looks and place. 0 is a perfect match."""
    away = float(np.linalg.norm(a.position - b.position)) / s.distance_scale
    return appearance_distance(a, b) / s.appearance_gate + min(away, s.distance_cap)


def cost(a: Detection, b: Detection, s: Settings) -> float:
    """Separation, or infinity when the two look too different to be matched."""
    if appearance_distance(a, b) > s.appearance_gate:
        return float("inf")
    return separation(a, b, s)


def assign(costs: np.ndarray[Any, np.dtype[np.float64]]) -> list[tuple[int, int]]:
    """Best one-to-one pairs; pairs with infinite cost are never made."""
    if costs.size == 0:
        return []
    rows, cols = linear_sum_assignment(np.where(np.isfinite(costs), costs, 1e6))
    pairs = zip(rows.tolist(), cols.tolist(), strict=True)
    return [(r, c) for r, c in pairs if np.isfinite(costs[r, c])]


def margin_confidence(best: float, second: float) -> float:
    """Near 1 when the best match is cheap and clearly better than the runner-up, 0.5 on a tie."""
    clear = 1.0 if not np.isfinite(second) else 1.0 - 0.5 * float(np.exp(-2.0 * (second - best)))
    return clear * float(np.exp(-0.25 * best))


def left_probability(a: Detection, b: Detection) -> float:
    """P(x_a < x_b) from the position uncertainties."""
    spread = sqrt(a.sigma**2 + b.sigma**2)
    return 0.5 * (1 + erf(float(b.position[0] - a.position[0]) / spread / sqrt(2)))


def left_right(a: Detection, b: Detection) -> tuple[str, float]:
    p = left_probability(a, b)
    return ("left", p) if p >= 0.5 else ("right", 1 - p)


def last_seen_value(d: Detection) -> dict[str, Any]:
    return {"frame_id": d.frame_id, "t": d.t, "position": [float(x) for x in d.position]}


def finish(
    q: Question,
    s: Settings,
    guess: Any,
    confidence: float,
    evidence: list[str],
    reason: str,
    status: dict[str, str] | None = None,
) -> Answer:
    """Calibrate, then apply the two limits. With no guess, the answer is always unknown."""
    if guess is None:
        return Answer(q.query_id, UNKNOWN, 0.0, (), None, reason, status or {})
    settled = calibrated(s.settled_curves, q.type, reason, float(confidence))
    guess, confidence, said = decide(
        s.curves, q.type, reason, guess, float(confidence), s.threshold
    )
    if not said:
        reason = f"{UNSURE}{reason}"
    elif q.type in s.settled_curves and settled < s.settled:
        reason, said = f"{UNSETTLED}{reason}", False
    return Answer(
        query_id=q.query_id,
        value=guess if said else UNKNOWN,
        confidence=float(confidence),
        evidence=tuple(dict.fromkeys(evidence)),
        guess=guess,
        reason=reason,
        location_status=status or {},
    )


def find(detections: tuple[Detection, ...], ref: BoxRef) -> Detection | None:
    return next((d for d in detections if d.box_id == ref.box_id), None)
