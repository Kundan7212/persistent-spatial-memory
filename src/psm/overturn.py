"""Bonus B2: replay a clip in which new frames overturn an earlier match.

Asks one "same object?" question again after every new frame. Then asks the old question once more
with the whole clip on record, to show that the old answer has not changed.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path

from psm.explain import evidence_sheet
from psm.io import read_jsonl, read_room
from psm.perception import Perceiver
from psm.runner import answer_all, answer_one
from psm.schema import Answer, Frame, Question, parse_question
from psm.store import AsOfStore, ObservationLog
from psm.systems import UNKNOWN, Settings


@dataclass(frozen=True)
class Step:
    """The answer to the question right after one frame arrived."""

    frame: Frame
    question: Question
    answer: Answer


def steps(log: ObservationLog, question: Question, settings: Settings) -> list[Step]:
    """One step per frame from the moment both boxes have been seen."""
    frames = AsOfStore(log).view(float("inf")).frames
    asked = {question.box_a.frame_id} | ({question.box_b.frame_id} if question.box_b else set())
    start = max(f.t for f in frames if f.frame_id in asked)
    later = [f for f in frames if f.t >= start]
    questions = [replace(question, query_id=f"at_{f.frame_id}", t=f.t) for f in later]
    answers = answer_all("ours", log, questions, settings, Perceiver())
    return [Step(*x) for x in zip(later, questions, answers, strict=True)]


def find_turn(found: list[Step]) -> tuple[Step, Step] | None:
    """The most confident answer before the last change of a given answer, and the new answer."""
    given = [s for s in found if s.answer.value != UNKNOWN]
    if not given or all(s.answer.value == given[-1].answer.value for s in given):
        return None
    last_old = max(i for i, s in enumerate(given) if s.answer.value != given[-1].answer.value)
    old = [s for s in given[: last_old + 1] if s.answer.value == given[last_old].answer.value]
    return max(old, key=lambda s: s.answer.confidence), given[last_old + 1]


def replay(data: Path, settings: Settings, out: Path) -> Iterator[str]:
    question = parse_question(read_jsonl(data / "queries.jsonl")[0])
    log, _ = read_room(data / "obs" / question.room)
    found = steps(log, question, settings)
    yield f"Do these boxes show the same object?\n  A = {question.box_a}\n  B = {question.box_b}\n"
    yield "After frame                answer      confidence  reason"
    for s in found:
        a = s.answer
        yield f"{s.frame.frame_id:26s} {a.value:11s} {a.confidence:.2f}        {a.reason}"
    turn = find_turn(found)
    if turn is None:
        raise SystemExit("FAILED: no answer was overturned in this clip")
    old, new = turn
    for title, s in (("first match", old), ("revised match", new)):
        picture = out / f"overturn_{title.replace(' ', '_')}.png"
        view = AsOfStore(log).view(s.frame.t)
        shown = replace(s.answer, evidence=(*s.answer.evidence, s.frame.frame_id))
        evidence_sheet(view, s.question, shown, picture)
        yield f"\n{title}: {s.answer.value}, confidence {s.answer.confidence:.2f}, t={s.frame.t:g}"
        yield f"  evidence {list(s.answer.evidence)}\n  newest frame {s.frame.frame_id}"
        yield f"  frames drawn in {picture}"
    frames = AsOfStore(log).view(old.frame.t).frames
    then = answer_one("ours", ObservationLog(frames), old.question, settings).record()
    now = answer_one("ours", log, old.question, settings).record()
    yield f"\nThe old question at t={old.frame.t:g}, asked when only {len(frames)} frames existed:"
    yield f"  {then}\nThe same question asked again after all {len(log)} frames:\n  {now}"
    if then != now:
        raise SystemExit("FAILED: the old answer changed")
    given = [json.loads(s.answer.record()) for s in turn]
    if json.loads((data / "expected.json").read_text()) != given:
        raise SystemExit("FAILED: the two answers differ from the committed ones")
    yield "The old answer is byte-identical."
