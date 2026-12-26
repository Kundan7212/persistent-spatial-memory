"""Turn exact object outlines into the approximate, sometimes missing boxes a system receives."""

from __future__ import annotations

from collections.abc import Hashable
from typing import Any

import numpy as np

Rng = np.random.Generator


def drop_rate(miss_rate: float) -> float:
    """Chance of starting a miss so that `miss_rate` of boxes are lost overall."""
    mean_length = 0.5 * 1 + 0.5 * 4.5
    return float(miss_rate / (miss_rate + mean_length * (1 - miss_rate)))


class Misses:
    """Half of the misses last one frame, half last 3 to 6 frames."""

    def __init__(self, miss_rate: float, rng: Rng) -> None:
        self.rate, self.rng = drop_rate(miss_rate), rng
        self.until: dict[Hashable, int] = {}

    def lost(self, key: Hashable, frame: int) -> bool:
        if frame >= self.until.get(key, -1) and self.rng.random() < self.rate:
            burst = self.rng.random() < 0.5
            self.until[key] = frame + (int(self.rng.integers(3, 7)) if burst else 1)
        return frame < self.until.get(key, -1)


def loosen(
    edges: tuple[float, float, float, float], shape: tuple[int, int], jitter: float, rng: Rng
) -> list[float]:
    """Shift every edge (x0, y0, x1, y1) by a random share of the box side, inside the image."""
    x0, y0, x1, y1 = edges
    dx, dy = np.clip(rng.normal(0, jitter, (2, 2)), -0.2, 0.2) * [[x1 - x0], [y1 - y0]]
    h, w = shape
    out = [max(0, x0 + dx[0]), max(0, y0 + dy[0]), min(w, x1 + dx[1]), min(h, y1 + dy[1])]
    return [round(float(e), 2) for e in out]


def name_boxes(
    found: list[tuple[str, list[float]]], rng: Rng
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Random order and random IDs, new in every frame. Returns public boxes and the key to them."""
    order = rng.permutation(len(found))
    ids = rng.choice(np.arange(100, 1000), len(found), replace=False)
    boxes = [{"box_id": f"b{ids[a]}", "xyxy": found[b][1]} for a, b in enumerate(order)]
    return boxes, {f"b{ids[a]}": found[b][0] for a, b in enumerate(order)}
