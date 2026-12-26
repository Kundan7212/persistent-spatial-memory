"""Append-only observation log, and the only door through which reasoning code may read it."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable

from psm.schema import Box, BoxRef, Frame, FrameError, check_frame


class FutureReadError(RuntimeError):
    """Something asked for an observation made after the query time."""


class ObservationLog:
    """Frames in time order. Frames can be added at the end, never changed or removed."""

    def __init__(self, frames: Iterable[Frame] = ()) -> None:
        self._frames: list[Frame] = []
        self._ids: set[str] = set()
        for frame in frames:
            self.append(frame)

    def append(self, frame: Frame) -> None:
        check_frame(frame)
        if frame.frame_id in self._ids:
            raise FrameError(f"{frame.frame_id}: duplicate frame ID")
        if self._frames and frame.t <= self._frames[-1].t:
            raise FrameError(f"{frame.frame_id}: time does not increase")
        if self._frames and frame.visit < self._frames[-1].visit:
            raise FrameError(f"{frame.frame_id}: visit number goes backwards")
        self._frames.append(frame)
        self._ids.add(frame.frame_id)

    def __len__(self) -> int:
        return len(self._frames)


class View:
    """What had been observed by time `t`. Holds no reference to anything later."""

    def __init__(self, t: float, frames: tuple[Frame, ...]) -> None:
        self.t = t
        self.frames = frames
        self._index = {f.frame_id: f for f in frames}

    def frame(self, frame_id: str) -> Frame:
        if frame_id not in self._index:
            raise FutureReadError(f"{frame_id} is unknown or was not observed by t={self.t}")
        return self._index[frame_id]

    def box(self, ref: BoxRef) -> Box:
        for box in self.frame(ref.frame_id).boxes:
            if box.box_id == ref.box_id:
                return box
        raise KeyError(f"no box {ref.box_id} in frame {ref.frame_id}")


class AsOfStore:
    def __init__(self, log: ObservationLog) -> None:
        self.__log = log

    def view(self, t: float) -> View:
        frames = self.__log._frames
        return View(t, tuple(frames[: bisect_right(frames, t, key=lambda f: f.t)]))
