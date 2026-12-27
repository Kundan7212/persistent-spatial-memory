"""Pick cases to explain by written rules, never by hand (EVAL_PROTOCOL section 8)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from psm.eval.score import Row

Answers = dict[str, dict[str, Any]]  # query -> saved answer


def right(r: Row) -> bool:
    """A correct answer, or "unknown" to a question the frames cannot settle."""
    return r.correct if r.answered else not r.supported


def disagreements(
    ours: list[Row], other: list[Row], mine: Answers, theirs: Answers
) -> dict[str, list[Row]]:
    """Queries where two systems answer differently, sorted by query ID and split by who is right.

    The cases to explain are the first entries of "ours right" and "ours wrong".
    """
    out: dict[str, list[Row]] = {"ours right": [], "ours wrong": []}
    by_id = {r.query_id: r for r in other}
    if set(by_id) != {r.query_id for r in ours}:
        raise ValueError("the two systems did not answer the same queries")
    for r in sorted(ours, key=lambda r: r.query_id):
        if mine[r.query_id]["value"] != theirs[r.query_id]["value"]:
            out["ours right" if right(r) else "ours wrong"].append(r)
    return out


def failures(rows: list[Row], answers: Answers) -> dict[str, list[Row]]:
    """Every failure of each kind, most confident first. A query is listed under one kind only."""

    def swapped(r: Row) -> bool:
        said = answers[r.query_id]["value"]
        return r.type == "same_object" and said == "same" and not r.correct

    kinds: list[tuple[str, Callable[[Row], bool]]] = [
        ("identity swap", swapped),
        ("stale location", lambda r: r.stale),
        ("wrong answer to an unanswerable question", lambda r: r.answered and not r.supported),
        ("needless unknown", lambda r: not r.answered and r.supported),
        ("other wrong answer", lambda r: r.answered),
    ]
    out: dict[str, list[Row]] = {name: [] for name, _ in kinds}
    for r in sorted(rows, key=lambda r: (-r.confidence, r.query_id)):
        if r.answered and r.correct:
            continue
        name = next((n for n, test in kinds if test(r)), None)
        if name:
            out[name].append(r)
    return out
