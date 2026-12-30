"""Read the parts of a ROS bag (format 2.0) that we need. Nothing in it is executed."""

from __future__ import annotations

import struct
from collections.abc import Iterator
from typing import NamedTuple

import numpy as np

MESSAGE, BAG, INDEX, CHUNK, CHUNK_INFO, CONNECTION = 2, 3, 4, 5, 6, 7


def fields(raw: bytes) -> dict[str, bytes]:
    out, at = {}, 0
    while at < len(raw):
        size = struct.unpack_from("<I", raw, at)[0]
        name, _, value = raw[at + 4 : at + 4 + size].partition(b"=")
        out[name.decode()] = value
        at += 4 + size
    return out


def seconds(raw: bytes) -> float:
    s, ns = struct.unpack("<II", raw)
    return float(s + ns * 1e-9)


def records(data: bytes, at: int, end: int) -> Iterator[tuple[int, dict[str, bytes], int, int]]:
    """(kind, header, start of the content, its end) of each whole record between `at` and `end`."""
    while at + 8 <= end:
        size = struct.unpack_from("<I", data, at)[0]
        if at + 8 + size > end:
            return
        header = fields(data[at + 4 : at + 4 + size])
        begin = at + 8 + size
        at = begin + struct.unpack_from("<I", data, at + 4 + size)[0]
        if at > end:
            return
        yield header["op"][0], header, begin, at


class Chunk(NamedTuple):
    """One block of messages, as the list at the end of the bag describes it."""

    place: int
    begin: float
    end: float
    counts: dict[int, int]  # messages per connection


def contents(data: bytes) -> tuple[dict[int, str], list[Chunk]]:
    """The topics and the blocks, from the records at the end of the bag."""
    topics, chunks = {}, []
    for kind, h, a, b in records(data, 0, len(data)):
        if kind == CONNECTION:
            topics[int.from_bytes(h["conn"], "little")] = h["topic"].decode()
        elif kind == CHUNK_INFO:
            pairs = np.frombuffer(data[a:b], "<u4").reshape(-1, 2)
            counts = {int(c): int(n) for c, n in pairs}
            place = int.from_bytes(h["chunk_pos"], "little")
            chunks.append(Chunk(place, seconds(h["start_time"]), seconds(h["end_time"]), counts))
    return topics, chunks


def text(data: bytes, at: int) -> tuple[str, int]:
    size = struct.unpack_from("<I", data, at)[0]
    return data[at + 4 : at + 4 + size].decode(), at + 4 + size


def stamp(data: bytes, at: int) -> tuple[float, str, int]:
    """Time and frame of a message header, and where the header ends."""
    frame, end = text(data, at + 12)
    return seconds(data[at + 4 : at + 12]), frame.lstrip("/"), end


def image(data: bytes) -> tuple[float, np.ndarray]:
    """Colour as height x width x 3, or depth in millimetres."""
    t, _, at = stamp(data, 0)
    high, wide = struct.unpack_from("<II", data, at)
    code, at = text(data, at + 8)
    step = struct.unpack_from("<I", data, at + 1)[0]
    if code == "rgb8":
        rows = np.frombuffer(data, np.uint8, high * step, at + 9).reshape(high, step)
        return t, rows[:, : 3 * wide].reshape(high, wide, 3)
    if code == "16UC1":
        rows = np.frombuffer(data, "<u2", high * step // 2, at + 9).reshape(high, step // 2)
        return t, rows[:, :wide]
    raise ValueError(f"picture format {code}")


def camera(data: bytes) -> dict[str, object]:
    _, frame, at = stamp(data, 0)
    high, wide = struct.unpack_from("<II", data, at)
    model, at = text(data, at + 8)
    n = struct.unpack_from("<I", data, at)[0]
    lens = np.frombuffer(data, "<f8", n, at + 4)
    k = np.frombuffer(data, "<f8", 9, at + 4 + 8 * n)
    size = [int(wide), int(high)]
    return {"frame": frame, "size": size, "model": model, "lens": lens.tolist(), "k": k.tolist()}


def transforms(data: bytes) -> Iterator[tuple[float, str, str, tuple[float, ...]]]:
    """(time, parent, child, x y z and the rotation as x y z w)"""
    at = 4
    for _ in range(struct.unpack_from("<I", data, 0)[0]):
        t, parent, at = stamp(data, at)
        child, at = text(data, at)
        yield t, parent, child.lstrip("/"), struct.unpack_from("<7d", data, at)
        at += 56
