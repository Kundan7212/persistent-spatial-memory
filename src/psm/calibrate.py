"""From a system's own confidence to the chance that its answer is right, and to "unknown".

One small curve per question type: logit(p) = slope * logit(confidence) + bias + offset[reason].
Fitted by scripts/fit_decision.py on development rooms, in the same way for every system.

A same/different guess that is more likely wrong than right is turned around. A turned guess is
only a best guess, for comparing systems at equal coverage: nothing seen supports it, so it is never
given as an answer.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

Curve = dict[str, Any]
EDGE = 0.001  # confidences are kept this far from 0 and 1
PULL = 1.0  # strength of the pull towards slope 1 and no offsets; larger is more cautious


def calibrated(curves: dict[str, Curve], kind: str, reason: str, confidence: float) -> float:
    if kind not in curves:
        return confidence
    c = curves[kind]
    x = float(logit(min(max(confidence, EDGE), 1 - EDGE)))
    return float(expit(c["slope"] * x + c["bias"] + c["reasons"].get(reason, 0.0)))


TURN = {"same": "different", "different": "same"}


def decide(
    curves: dict[str, Curve], kind: str, reason: str, guess: Any, confidence: float, limit: float
) -> tuple[Any, float, bool]:
    """Best guess, its confidence, and whether it may be given as the answer."""
    p = calibrated(curves, kind, reason, confidence)
    if kind in curves and p < 0.5 and isinstance(guess, str) and guess in TURN:
        return TURN[guess], 1 - p, False
    return guess, p, p >= limit


def fit_curve(rows: Sequence[tuple[float, str, bool]], use_reasons: bool = True) -> Curve:
    """`rows`: (confidence, reason, was the guess right?) for one question type."""
    reasons = sorted({r for _, r, _ in rows}) if use_reasons else []
    x = logit(np.clip([c for c, _, _ in rows], EDGE, 1 - EDGE))
    marks = np.array([[r == name for name in reasons] for _, r, _ in rows], dtype=float)
    z = np.column_stack([x, np.ones(len(rows)), marks.reshape(len(rows), len(reasons))])
    y = np.array([ok for _, _, ok in rows], dtype=float)
    start = np.r_[1.0, np.zeros(z.shape[1] - 1)]
    pull = PULL * np.r_[1.0, 0.01, np.ones(len(reasons))]

    def loss(b: Any) -> tuple[float, Any]:
        s = z @ b
        value = (np.logaddexp(0, s) - y * s).sum() + (pull * (b - start) ** 2).sum()
        return float(value), z.T @ (expit(s) - y) + 2 * pull * (b - start)

    # The slope may not be negative: more confidence must never mean less.
    limits = [(0.0, None)] + [(None, None)] * (z.shape[1] - 1)
    b = minimize(loss, start, jac=True, method="L-BFGS-B", bounds=limits).x
    offsets = {n: round(float(v), 4) for n, v in zip(reasons, b[2:], strict=True)}
    return {"slope": round(float(b[0]), 4), "bias": round(float(b[1]), 4), "reasons": offsets}


def choose_threshold(rows: Sequence[tuple[float, bool]], target: float) -> tuple[float, bool]:
    """Lowest confidence at which the answers given reach the target accuracy.

    If none does, the threshold with the best (correct - 2 x wrong), and False.
    """
    c = np.array([x for x, _ in rows])
    ok = np.array([y for _, y in rows], dtype=float)
    levels = np.unique(c)
    right = np.array([ok[c >= t].sum() for t in levels])
    given = np.array([(c >= t).sum() for t in levels])
    good = np.flatnonzero(right >= target * given)
    best = int(good[0]) if len(good) else int(np.argmax(right - 2 * (given - right)))
    return float(np.floor(levels[best] * 1e4) / 1e4), bool(len(good))
