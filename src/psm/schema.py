"""The one frame format every dataset is converted to, plus queries and answers."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, get_args

import numpy as np
import numpy.typing as npt

Array = npt.NDArray[np.float64]
Images = tuple[npt.NDArray[np.uint8], npt.NDArray[np.float32]]
QuestionType = Literal["same_object", "left_right", "last_seen"]
QUESTION_TYPES: tuple[QuestionType, ...] = get_args(QuestionType)


class FrameError(ValueError):
    """A frame that cannot be used; the message says which frame and why."""


@dataclass(frozen=True)
class Box:
    """An approximate box in colour-image pixels. The ID means nothing outside its frame."""

    box_id: str
    xyxy: tuple[float, float, float, float]
    name: str = ""  # what a detector calls it; empty if the boxes come without names


@dataclass(frozen=True)
class BoxRef:
    frame_id: str
    box_id: str


@dataclass(frozen=True, eq=False)
class Frame:
    """One RGB-D frame. `t` orders frames; it is in seconds only if the dataset has a clock."""

    frame_id: str
    t: float
    visit: int
    k_color: Array
    k_depth: Array
    world_from_camera: Array
    boxes: tuple[Box, ...]
    load: Callable[[], Images] = field(repr=False)

    def images(self) -> Images:
        """Colour (H, W, 3) and depth in metres (h, w), 0 where there is no reading."""
        color, depth = self.load()
        if color.ndim != 3 or color.shape[2] != 3:
            raise FrameError(f"{self.frame_id}: colour image has shape {color.shape}")
        if depth.ndim != 2 or not np.isfinite(depth).all() or (depth < 0).any():
            raise FrameError(f"{self.frame_id}: depth must be a finite, non-negative 2D image")
        if not (depth > 0).any():
            raise FrameError(f"{self.frame_id}: depth image has no readings")
        return color, depth


def check_frame(frame: Frame) -> None:
    """Reject bad poses, calibration and boxes. Images are checked when they are loaded."""
    name, pose = frame.frame_id, frame.world_from_camera
    if not np.isfinite(frame.t):
        raise FrameError(f"{name}: time is not finite")
    if pose.shape != (4, 4) or not np.isfinite(pose).all():
        raise FrameError(f"{name}: pose is missing or not finite")
    rotation = pose[:3, :3]
    rigid = np.allclose(rotation @ rotation.T, np.eye(3), atol=1e-2)
    if not rigid or np.linalg.det(rotation) < 0 or not np.allclose(pose[3], [0, 0, 0, 1]):
        raise FrameError(f"{name}: pose is not a rigid transform")
    for label, k in (("colour", frame.k_color), ("depth", frame.k_depth)):
        if k.shape != (3, 3) or not np.isfinite(k).all() or k[0, 0] <= 0 or k[1, 1] <= 0:
            raise FrameError(f"{name}: {label} calibration is invalid")
    if len({b.box_id for b in frame.boxes}) != len(frame.boxes):
        raise FrameError(f"{name}: duplicate box IDs")
    for box in frame.boxes:
        x0, y0, x1, y1 = box.xyxy
        if not np.isfinite(box.xyxy).all() or x1 <= x0 or y1 <= y0:
            raise FrameError(f"{name}: box {box.box_id} is empty or not finite")


@dataclass(frozen=True)
class Question:
    """What a system is allowed to see of a query: no case tags, no labels."""

    query_id: str
    room: str
    t: float
    type: QuestionType
    box_a: BoxRef
    box_b: BoxRef | None = None


@dataclass(frozen=True)
class Answer:
    """`value` is the answer given, or "unknown". `guess` is the best guess either way, so that
    systems can be compared at equal coverage. Every guess carries its evidence."""

    query_id: str
    value: Any
    confidence: float
    evidence: tuple[str, ...]
    guess: Any
    reason: str
    location_status: dict[str, str] = field(default_factory=dict)

    def record(self) -> str:
        """One canonical JSON line. Two answers are 'identical' when these bytes are equal."""
        return json.dumps(rounded(asdict(self)), sort_keys=True, separators=(",", ":"))


def rounded(value: Any) -> Any:
    if isinstance(value, float | np.floating):
        return round(float(value), 6) + 0.0
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list | tuple | np.ndarray):
        return [rounded(v) for v in value]
    return value


def parse_question(record: dict[str, Any]) -> Question:
    """Build a Question from a query line, dropping everything a system must not see."""
    b = record.get("box_b")
    return Question(
        query_id=record["query_id"],
        room=record["room"],
        t=float(record["t"]),
        type=record["type"],
        box_a=BoxRef(**record["box_a"]),
        box_b=BoxRef(**b) if b else None,
    )
