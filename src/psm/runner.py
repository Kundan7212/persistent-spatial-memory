"""Run systems over queries. Sees observations and questions only, never ground truth."""

from __future__ import annotations

import time
import tracemalloc
from pathlib import Path
from typing import Any

from psm.baselines import LastSighting, LatestView
from psm.io import read_jsonl, read_room
from psm.memory.system import Memory, SingleHypothesis
from psm.perception import Perceiver
from psm.rivals import GreedyMap, PersistenceMap
from psm.schema import Answer, Question, parse_question
from psm.store import AsOfStore, ObservationLog
from psm.systems import Settings, System

SYSTEMS: dict[str, type[System]] = {
    c.name: c
    for c in (LatestView, LastSighting, GreedyMap, PersistenceMap, Memory, SingleHypothesis)
}


def answer_all(
    name: str,
    log: ObservationLog,
    questions: list[Question],
    settings: Settings,
    perceive: Perceiver,
) -> list[Answer]:
    """Answer in time order, so a system's memory can never contain a frame later than the query."""
    system, store = SYSTEMS[name](settings.of(name), perceive), AsOfStore(log)
    answers = {q.query_id: system.answer(store.view(q.t), q) for q in sorted(questions, key=_when)}
    return [answers[q.query_id] for q in questions]


def answer_one(name: str, log: ObservationLog, question: Question, settings: Settings) -> Answer:
    """Replay a single query from nothing. Must equal the answer given in a full run."""
    return SYSTEMS[name](settings.of(name), Perceiver()).answer(
        AsOfStore(log).view(question.t), question
    )


def _when(q: Question) -> tuple[float, str]:
    return q.t, q.query_id


def run_room(
    folder: Path, questions: list[Question], names: list[str], settings: Settings
) -> tuple[dict[str, list[Answer]], dict[str, float]]:
    log, _ = read_room(folder)
    perceive = Perceiver()
    tracemalloc.start()
    start = time.perf_counter()
    for frame in AsOfStore(log).view(float("inf")).frames:
        perceive(frame)  # one frame at a time and independent of every other frame
    cost = {"perception_s": time.perf_counter() - start, "frames": float(len(log))}
    out = {}
    for name in names:
        start = time.perf_counter()
        out[name] = answer_all(name, log, questions, settings, perceive)
        cost[f"{name}_s"] = time.perf_counter() - start
    cost["peak_python_mb"] = tracemalloc.get_traced_memory()[1] / 1e6
    tracemalloc.stop()
    return out, cost


def load_questions(path: Path) -> dict[str, list[Question]]:
    """Questions by room, with case tags already stripped."""
    rooms: dict[str, list[Question]] = {}
    for record in read_jsonl(path):
        q = parse_question(record)
        rooms.setdefault(q.room, []).append(q)
    return rooms


def cited_too_late(
    log: ObservationLog, questions: list[Question], answers: list[Answer]
) -> list[str]:
    """Every frame cited in any answer or guess must exist and be no later than the query."""
    when = {f.frame_id: f.t for f in AsOfStore(log).view(float("inf")).frames}
    bad = []
    for q, a in zip(questions, answers, strict=True):
        cited = list(a.evidence)
        if isinstance(a.guess, dict):
            cited.append(a.guess["frame_id"])
        bad += [f"{q.query_id}: {f}" for f in cited if when.get(f, float("inf")) > q.t]
    return bad


def summary(costs: list[dict[str, float]], names: list[str], queries: int) -> dict[str, Any]:
    frames = sum(c["frames"] for c in costs)
    return {
        "perception_ms_per_frame": 1000 * sum(c["perception_s"] for c in costs) / max(frames, 1),
        "query_ms": {n: 1000 * sum(c[f"{n}_s"] for c in costs) / max(queries, 1) for n in names},
        "peak_python_memory_mb": max(c["peak_python_mb"] for c in costs),
        "peak_gpu_memory_mb": 0,
    }
