"""From a system's own confidence to the chance that its answer is right, and to "unknown".

One small curve per question type: logit(p) = slope * logit(confidence) + bias + offset[reason].
Fitted by scripts/fit_decision.py on development rooms, in the same way for every system.

A second curve of the same form gives the chance that the frames can settle the question at all. A
guess can be right by luck where they cannot, so both chances have their own limit.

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


SLIP = 1e-9  # allowance for rounding when a share is compared with its target


def choose_limits(
    rows: Sequence[tuple[float, bool, float, bool]], declined: int, right: float, unknown: float
) -> tuple[float, float, bool]:
    """Lowest chance of being right, and lowest chance that the frames can settle the question, at
    which a guess is given as an answer.

    `rows`: (chance right, right?, chance settled, settled?) of every guess that may be given;
    `declined`: how many unanswerable questions have no such guess. Both targets must be met: this
    share of the answers right, and this share of the unanswerable questions declined. Among the
    pairs that do, the one that answers the most answerable questions. If none does, the pair with
    the best (correct - 2 x wrong), and False.
    """
    p, ok, q, settled = (np.array(c, dtype=float) for c in zip(*rows, strict=True))
    order = np.argsort(-p, kind="stable")
    p, ok, q, settled = p[order], ok[order], q[order], settled[order]
    last = np.r_[np.flatnonzero(np.diff(p)), len(p) - 1]  # answers of equal chance go together
    open_ = declined + float((1 - settled).sum())
    best, spare = (-1.0, 1.0, 1.0), (-np.inf, 1.0, 1.0)
    for level in np.unique(q):
        may = q >= level
        given, good = np.cumsum(may)[last], np.cumsum(may * ok)[last]
        useful, wasted = np.cumsum(may * settled)[last], np.cumsum(may * (1 - settled))[last]
        fine = (
            (given > 0) & (good >= right * given - SLIP) & (wasted <= (1 - unknown) * open_ + SLIP)
        )
        for score, name in (
            (np.where(fine, useful, -1.0), "best"),
            (3 * good - 2 * given, "spare"),
        ):
            k = int(np.argmax(score))
            found = (float(score[k]), float(p[last[k]]), float(level))
            if name == "best" and found[0] > max(best[0], 0):
                best = found
            if name == "spare" and found[0] > spare[0]:
                spare = found
    reached = best[0] > 0
    _, a, b = best if reached else spare
    return float(np.floor(a * 1e4) / 1e4), float(np.floor(b * 1e4) / 1e4), reached
