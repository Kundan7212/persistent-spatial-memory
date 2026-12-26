"""Ground truth for one room, in the same form for synthetic and real data."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from psm.schema import Array


@dataclass
class Placement:
    """Where an object stood from t0 to t1 (inclusive). `points` lie on its surface."""

    t0: float
    t1: float
    center: list[float]
    points: list[list[float]]


@dataclass
class TrueObject:
    label: str
    look: str  # objects with the same `look` cannot be told apart by appearance
    placements: list[Placement]
    unknown: list[list[float]] = field(default_factory=list)  # [t0, t1]: the data does not say

    def at(self, t: float) -> int | None:
        """Index of the placement in force at time t; None when the object is not in the room."""
        return next((i for i, p in enumerate(self.placements) if p.t0 <= t <= p.t1), None)

    def uncertain(self, t: float) -> bool:
        """True when nobody recorded whether, or where, the object was at time t."""
        return any(a <= t <= b for a, b in self.unknown)

    def center(self, t: float) -> Array | None:
        i = self.at(t)
        return None if i is None else np.array(self.placements[i].center)


@dataclass
class RoomTruth:
    room: str
    tier: str
    chain_gap: float  # sightings at most this far apart in time form an unbroken chain
    time_tolerance: float  # allowed error on "when was it last seen"
    still_during_visit: bool  # rule I5: the data itself treats a visit as one still moment
    objects: dict[str, TrueObject]
    boxes: dict[str, dict[str, str]]  # frame -> box -> object
    dropped: dict[str, list[str]] = field(default_factory=dict)  # visible, but box withheld

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), separators=(",", ":")), newline="\n")


def load_truth(path: Path) -> RoomTruth:
    raw = json.loads(path.read_text())
    raw["objects"] = {
        k: TrueObject(**{**o, "placements": [Placement(**p) for p in o["placements"]]})
        for k, o in raw["objects"].items()
    }
    return RoomTruth(**raw)
