"""Judge saved answers by world truth and support labels (EVAL_PROTOCOL section 7)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from psm.schema import Array

EPS = 1e-12
SMALL = 1.0  # metres: objects with a shorter diagonal are also reported on their own


@dataclass(frozen=True)
class Row:
    """One query answered by one system, judged."""

    query_id: str
    room: str
    type: str
    answered: bool
    has_guess: bool
    correct: bool  # is the guess right about the world?
    confidence: float
    supported: bool
    ambiguous: bool
    position_error: float | None = None  # to the object's centre
    box_error: float | None = None  # to the object's true box, 0 inside it
    correct_by_centre: bool = False  # the rule used before D19, still reported
    small: bool = False
    when_right: bool | None = None
    stale: bool = False


def judge(
    query: dict[str, Any],
    label: dict[str, Any],
    answer: dict[str, Any],
    scoring: dict[str, Any],
    when: float,
) -> Row:
    """`label["box"]` holds the low and high corner of A's true box when it was last seen."""
    guess, truth = answer["guess"], label["truth"]
    error, outside, on_time, small = None, None, None, False
    correct = by_centre = guess is not None and guess == truth
    if query["type"] == "last_seen":
        correct = by_centre = False
        low, high = np.array(label["box"], dtype=float)
        small = bool(np.linalg.norm(high - low) < SMALL)
        if guess is not None:
            x = np.array(guess["position"], dtype=float)
            error = float(np.linalg.norm(x - np.array(truth["position"])))
            outside = float(np.linalg.norm(np.maximum(0, np.maximum(low - x, x - high))))
            on_time = abs(guess["t"] - truth["t"]) <= when + EPS
            correct = bool(on_time and outside <= scoring["box_margin"] + EPS)
            by_centre = bool(on_time and error <= scoring["position_tolerance"] + EPS)
    answered = answer["value"] != "unknown"
    return Row(
        query_id=query["query_id"],
        room=query["room"],
        type=query["type"],
        answered=answered,
        has_guess=guess is not None,
        correct=bool(correct),
        confidence=float(answer["confidence"]),
        supported=bool(label["supported"]),
        ambiguous=bool(label["ambiguous_look"]),
        position_error=error,
        box_error=outside,
        correct_by_centre=bool(by_centre),
        small=small,
        when_right=on_time,
        stale=bool(answered and query["type"] == "left_right" and label["reason"] in STALE),
    )


STALE = ("seen_empty",)


def by_centre(rows: list[Row]) -> list[Row]:
    """The same answers judged by the rule used before D19: distance to the centre only."""
    return [replace(r, correct=r.correct_by_centre) for r in rows]


def ratio(top: float, bottom: float) -> float | None:
    return None if bottom <= 0 else float(top / bottom)


def accuracy_at(rows: list[Row], coverage: float) -> float | None:
    """Accuracy over the most confident `coverage` share of all queries.

    Ties at the cut count at their average, so file order cannot matter. None if the system has
    guesses for fewer queries than that.
    """
    need = coverage * len(rows)
    ranked = [r for r in rows if r.has_guess]
    if not rows or len(ranked) + 1e-9 < need:
        return None
    confidence = np.array([r.confidence for r in ranked])
    correct = np.array([r.correct for r in ranked], dtype=float)
    total, filled = 0.0, 0.0
    for level in np.unique(confidence)[::-1]:
        tied = correct[confidence == level]
        take = min(len(tied), need - filled)
        total += take * tied.mean()
        filled += take
        if filled >= need - 1e-9:
            break
    return float(total / need)


def aurc(rows: list[Row]) -> float | None:
    """Mean error over coverages 1/n .. 1. Queries without a guess come last and count as wrong."""
    n = len(rows)
    if n == 0:
        return None
    confidence = np.array([r.confidence if r.has_guess else -1.0 for r in rows])
    wrong = np.array([not (r.correct and r.has_guess) for r in rows], dtype=float)
    smooth = np.empty(n)
    start = 0
    for level in np.unique(confidence)[::-1]:
        tied = wrong[confidence == level]
        smooth[start : start + len(tied)] = tied.mean()
        start += len(tied)
    return float((np.cumsum(smooth) / np.arange(1, n + 1)).mean())


def calibration(rows: list[Row], bins: int = 10) -> tuple[float | None, float | None]:
    """ECE with equal-count bins, and Brier score, over queries with a guess."""
    pairs = sorted((r.confidence, r.correct) for r in rows if r.has_guess)
    if not pairs:
        return None, None
    data = np.array(pairs, dtype=float)
    # Tied confidences are averaged first, so sorting by outcome cannot create false structure.
    for level in np.unique(data[:, 0]):
        same = data[:, 0] == level
        data[same, 1] = data[same, 1].mean()
    parts = np.array_split(data, min(bins, len(data)))
    ece = sum(len(p) * abs(p[:, 0].mean() - p[:, 1].mean()) for p in parts) / len(data)
    brier = float(np.mean([(c - ok) ** 2 for c, ok in pairs]))
    return float(ece), brier


def metrics(rows: list[Row]) -> dict[str, float | None]:
    said = [r for r in rows if r.answered]
    yes, no = [r for r in rows if r.supported], [r for r in rows if not r.supported]
    errors = [r.position_error for r in rows if r.answered and r.position_error is not None]
    ece, brier = calibration(rows)
    lucky = sum(r.answered and r.correct for r in no)
    wrong = sum(r.answered and not r.correct for r in no)
    moved = [r for r in said if r.type == "left_right"]
    return {
        "queries": len(rows),
        "coverage": ratio(len(said), len(rows)),
        "selective_accuracy": ratio(sum(r.correct for r in said), len(said)),
        "correct_abstention": ratio(sum(not r.answered for r in no), len(no)),
        "unsupported_lucky": ratio(lucky, len(no)),
        "unsupported_wrong": ratio(wrong, len(no)),
        "missed_answers": ratio(sum(not r.answered for r in yes), len(yes)),
        "unanswerable_share": ratio(len(no), len(rows)),
        "max_coverage": ratio(sum(r.has_guess for r in rows), len(rows)),
        "accuracy_at_80": accuracy_at(rows, 0.8),
        "aurc": aurc(rows),
        "ece": ece,
        "brier": brier,
        "stale_location": ratio(sum(r.stale for r in moved), len(moved)),
        "position_median": float(np.median(errors)) if errors else None,
        "position_p90": float(np.percentile(errors, 90)) if errors else None,
        "position_p95": float(np.percentile(errors, 95)) if errors else None,
    }


def bootstrap(
    groups: dict[str, list[list[Row]]], keys: list[str], samples: int, seed: int
) -> dict[str, dict[str, tuple[float, float]]]:
    """95% intervals from resampling rooms. All systems use the same resamples, so they are paired.

    `groups[system]` lists rows per room, in the same room order for every system.
    """
    names = list(groups)
    rooms = len(groups[names[0]])
    if rooms < 6:
        return {}
    rng = np.random.default_rng(seed)
    draws = rng.integers(rooms, size=(samples, rooms))
    out: dict[str, dict[str, tuple[float, float]]] = {}
    values: dict[str, dict[str, Array]] = {}
    for name in names:
        tops, bottoms = _sums(groups[name])
        values[name] = {}
        for key in keys:
            with np.errstate(invalid="ignore", divide="ignore"):
                values[name][key] = tops[key][draws].sum(1) / bottoms[key][draws].sum(1)
        out[name] = {k: _interval(v) for k, v in values[name].items()}
    for other in names[1:]:
        out[f"{other} minus {names[0]}"] = {
            k: _interval(values[other][k] - values[names[0]][k]) for k in keys
        }
    return out


def _interval(v: Array) -> tuple[float, float]:
    low, high = np.nanpercentile(v, [2.5, 97.5])
    return float(low), float(high)


RATIOS = ("coverage", "selective_accuracy", "correct_abstention", "missed_answers")


def _sums(rooms: list[list[Row]]) -> tuple[dict[str, Array], dict[str, Array]]:
    """Numerator and denominator per room for the ratio metrics."""
    tests = {
        "coverage": (lambda r: r.answered, lambda r: True),
        "selective_accuracy": (lambda r: r.answered and r.correct, lambda r: r.answered),
        "correct_abstention": (
            lambda r: not r.supported and not r.answered,
            lambda r: not r.supported,
        ),
        "missed_answers": (lambda r: r.supported and not r.answered, lambda r: r.supported),
    }
    tops = {k: np.array([sum(map(a, rs)) for rs in rooms], float) for k, (a, _) in tests.items()}
    bottoms = {k: np.array([sum(map(b, rs)) for rs in rooms], float) for k, (_, b) in tests.items()}
    return tops, bottoms
