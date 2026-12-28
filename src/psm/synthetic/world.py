"""Random rooms, objects and changes. The families of two splits never overlap.

"heldout" was used once, for the held-out run of freeze-v2. "heldout_v3" is for that of freeze-v3.
"""

from __future__ import annotations

import colorsys
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

from psm.schema import Array

Rng = np.random.Generator


@dataclass(frozen=True)
class Family:
    """What a split may draw from. tests/test_splits.py asserts that no two share anything."""

    rooms: tuple[str, ...]
    shapes: tuple[str, ...]
    bins: tuple[str, ...]  # shapes used for look-alike groups
    hues: tuple[float, ...]
    textures: tuple[str, ...]


FAMILIES = {
    "dev": Family(
        rooms=("rectangle",),
        shapes=("box", "bin", "rack"),
        bins=("bin", "box"),
        hues=(0.0, 0.16, 0.36, 0.62),
        textures=("plain", "bands"),
    ),
    "heldout": Family(
        rooms=("l_shape",),
        shapes=("crate", "stool", "chair", "lamp"),
        bins=("crate", "stool"),
        hues=(0.08, 0.48, 0.76, 0.91),
        textures=("checker", "stripes"),
    ),
    "heldout_v3": Family(
        rooms=("t_shape",),
        shapes=("barrel", "steps", "table", "cone"),
        bins=("barrel", "steps"),
        hues=(0.26, 0.42, 0.55, 0.84),
        textures=("diagonal", "grid"),
    ),
}


@dataclass(frozen=True)
class Part:
    """A box or upright cylinder. `size` is full extents; `at` is its centre in object space."""

    kind: str
    at: tuple[float, float, float]
    size: tuple[float, float, float]


@dataclass(frozen=True)
class Look:
    shape: str
    parts: tuple[Part, ...]
    rgb: tuple[float, float, float]
    texture: str

    @property
    def size(self) -> Array:
        low = np.min([np.array(p.at) - np.array(p.size) / 2 for p in self.parts], axis=0)
        high = np.max([np.array(p.at) + np.array(p.size) / 2 for p in self.parts], axis=0)
        return np.asarray(high - low)

    @property
    def radius(self) -> float:
        return float(np.hypot(*self.size[:2]) / 2)


@dataclass(frozen=True)
class Stay:
    t0: float
    t1: float
    xy: tuple[float, float]
    yaw: float


@dataclass
class Item:
    look: Look
    group: str
    stays: list[Stay] = field(default_factory=list)

    def at(self, t: float) -> Stay | None:
        return next((s for s in self.stays if s.t0 <= t <= s.t1), None)


def make_look(shape: str, rgb: tuple[float, float, float], texture: str, rng: Rng) -> Look:
    s = float(rng.uniform(0.85, 1.2))
    if shape == "box":
        w, d, h = rng.uniform(0.35, 0.6, 3)
        parts = [Part("box", (0, 0, h / 2), (w, d, h))]
    elif shape == "bin":
        w, h = 0.36 * s, 0.5 * s
        parts = [Part("cylinder", (0, 0, h / 2), (w, w, h))]
    elif shape == "rack":
        w, d, h = 0.9 * s, 0.35 * s, 1.3 * s
        parts = [Part("box", (0, 0, z * h), (w, d, 0.05)) for z in (0.03, 0.35, 0.68, 0.98)]
        parts += [
            Part("box", (sx * w / 2, sy * d / 2, h / 2), (0.05, 0.05, h))
            for sx in (-1, 1)
            for sy in (-1, 1)
        ]
    elif shape == "crate":
        w, h = 0.42 * s, 0.4 * s
        parts = [
            Part("box", (0, 0, h / 2), (w, w, h)),
            Part("box", (0, 0, h), (1.2 * w, 1.2 * w, 0.08)),
        ]
    elif shape == "stool":
        w, h = 0.4 * s, 0.5 * s
        parts = [
            Part("cylinder", (0, 0, h), (w, w, 0.1)),
            Part("cylinder", (0, 0, h / 2), (0.18, 0.18, h)),
        ]
        parts += [Part("cylinder", (0, 0, 0.03), (0.8 * w, 0.8 * w, 0.06))]
    elif shape == "chair":
        w, h = 0.45 * s, 0.45 * s
        parts = [
            Part("box", (0, 0, h), (w, w, 0.08)),
            Part("box", (0, -w / 2, 1.5 * h), (w, 0.06, h)),
        ]
        parts += [
            Part("box", (sx * w * 0.45, sy * w * 0.45, h / 2), (0.05, 0.05, h))
            for sx in (-1, 1)
            for sy in (-1, 1)
        ]
    elif shape == "lamp":
        h = 1.2 * s
        parts = [
            Part("cylinder", (0, 0, 0.03), (0.3, 0.3, 0.06)),
            Part("cylinder", (0, 0, h / 2), (0.06, 0.06, h)),
            Part("cylinder", (0, 0, h), (0.4 * s, 0.4 * s, 0.3)),
        ]
    elif shape == "barrel":
        w, h = 0.38 * s, 0.52 * s
        parts = [
            Part("cylinder", (0, 0, h / 2), (w, w, h)),
            Part("cylinder", (0, 0, h / 2), (1.2 * w, 1.2 * w, 0.4 * h)),
        ]
    elif shape == "steps":
        w, h = 0.42 * s, 0.44 * s
        parts = [
            Part("box", (0, -w / 4, h / 2), (w, w / 2, h)),
            Part("box", (0, w / 4, h / 4), (w, w / 2, h / 2)),
        ]
    elif shape == "table":
        w, d, h = 0.75 * s, 0.5 * s, 0.6 * s
        parts = [Part("box", (0, 0, h), (w, d, 0.06))]
        parts += [
            Part("box", (sx * w * 0.45, sy * d * 0.45, h / 2), (0.05, 0.05, h))
            for sx in (-1, 1)
            for sy in (-1, 1)
        ]
    elif shape == "cone":
        w, h = 0.42 * s, 0.7 * s
        parts = [
            Part("cylinder", (0, 0, (k + 0.5) * h / 4), ((1 - k / 5) * w, (1 - k / 5) * w, h / 4))
            for k in range(4)
        ]
    else:
        raise ValueError(shape)
    return Look(shape, tuple(parts), rgb, texture)


def room_corners(kind: str, rng: Rng) -> Array:
    w, d = rng.uniform(4.2, 6.0), rng.uniform(3.8, 5.2)
    if kind == "rectangle":
        return np.array([[0, 0], [w, 0], [w, d], [0, d]])
    if kind == "t_shape":
        a, b = rng.uniform(0.15, 0.25) * w, rng.uniform(0.35, 0.5) * d
        stem = [[w, d - b], [w - a, d - b], [w - a, d], [a, d], [a, d - b], [0, d - b]]
        return np.array([[0, 0], [w, 0], *stem])
    a, b = rng.uniform(0.35, 0.5) * w, rng.uniform(0.35, 0.5) * d
    return np.array([[0, 0], [w, 0], [w, d - b], [w - a, d - b], [w - a, d], [0, d]])


def inside(p: Array, corners: Array, margin: float) -> bool:
    """Is p inside the polygon and at least `margin` from every wall?"""
    a, b = corners, np.roll(corners, -1, axis=0)
    crosses = ((a[:, 1] > p[1]) != (b[:, 1] > p[1])) & (
        p[0] < (b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) / (b[:, 1] - a[:, 1] + 1e-12) + a[:, 0]
    )
    if crosses.sum() % 2 == 0:
        return False
    along = np.clip(((p - a) * (b - a)).sum(1) / ((b - a) ** 2).sum(1), 0, 1)
    return bool(np.linalg.norm(a + along[:, None] * (b - a) - p, axis=1).min() >= margin)


def free_spot(
    corners: Array, radius: float, taken: list[tuple[Array, float]], rng: Rng
) -> Array | None:
    for _ in range(400):
        p = rng.uniform(corners.min(0), corners.max(0))
        clear = all(np.linalg.norm(p - q) > radius + r + 0.15 for q, r in taken)
        if clear and inside(p, corners, radius + 0.05):
            return np.asarray(p)
    return None


def make_items(family: Family, cfg: dict[str, Any], rng: Rng) -> list[tuple[Look, str]]:
    """Look-alike groups first, then single objects, each with its own shape, colour and texture."""
    combos = [(s, h, t) for s in family.shapes for h in family.hues for t in family.textures]
    combos = [combos[i] for i in rng.permutation(len(combos))]
    items: list[tuple[Look, str]] = []
    used: set[tuple[str, float]] = set()

    def take(allowed: tuple[str, ...]) -> Look | None:
        for shape, hue, texture in combos:
            if shape in allowed and (shape, hue) not in used:
                used.add((shape, hue))
                rgb = colorsys.hsv_to_rgb(hue, rng.uniform(0.7, 0.9), rng.uniform(0.6, 0.85))
                return make_look(shape, rgb, texture, rng)
        return None

    for g in range(int(rng.integers(cfg["groups"][0], cfg["groups"][1] + 1))):
        look = take(family.bins)
        size = int(rng.integers(cfg["group_size"][0], cfg["group_size"][1] + 1))
        if look:
            items += [(look, f"look{g}")] * size
    for k in range(int(rng.integers(cfg["singles"][0], cfg["singles"][1] + 1))):
        look = take(family.shapes)
        if look:
            items.append((look, f"single{k}"))
    return items


def place_items(
    looks: list[tuple[Look, str]],
    corners: Array,
    spans: list[tuple[float, float]],
    cfg: dict[str, Any],
    rng: Rng,
) -> tuple[list[Item], list[str]]:
    """Decide which objects are present in each visit and where. Returns a log of changes."""
    items = [Item(look, group) for look, group in looks]
    log: list[str] = []
    here: dict[int, tuple[Array, float]] = {}
    gone: set[int] = set()
    late = (
        {i for i in range(len(items)) if rng.random() < cfg["p_appear"]}
        if len(spans) > 1
        else set()
    )

    def spot(i: int) -> tuple[Array, float] | None:
        taken = [(p, items[j].look.radius) for j, (p, _) in here.items() if j != i]
        p = free_spot(corners, items[i].look.radius, taken, rng)
        return None if p is None else (p, float(rng.uniform(0, 2 * np.pi)))

    for v, (t0, t1) in enumerate(spans):
        if v:
            for i in list(here):
                r = rng.random()
                if r < cfg["p_remove"]:
                    del here[i]
                    gone.add(i)
                    log.append(f"visit {v}: item {i} removed")
                elif r < cfg["p_remove"] + cfg["p_move"] and (new := spot(i)):
                    here[i] = new
                    log.append(f"visit {v}: item {i} moved")
            twins = [
                (i, j) for i in here for j in here if i < j and items[i].group == items[j].group
            ]
            if twins and rng.random() < cfg["p_silent_swap"]:
                i, j = twins[int(rng.integers(len(twins)))]
                here[i], here[j] = here[j], here[i]
                log.append(f"visit {v}: items {i} and {j} silently swapped")
        for i in range(len(items)):
            arrives = i not in here and i not in gone and (i not in late or v > 0)
            if arrives and (v == 0 or i in late) and (new := spot(i)):
                here[i] = new
                if v:
                    log.append(f"visit {v}: item {i} appeared")
        for i, (p, yaw) in here.items():
            items[i].stays.append(Stay(t0, t1, (float(p[0]), float(p[1])), yaw))
    return [it for it in items if it.stays], log


def split_stay(item: Item, k: int, before: float, after: float, xy: Array, yaw: float) -> None:
    """Move an object during a visit, between two frames."""
    s = item.stays[k]
    item.stays[k : k + 1] = [
        replace(s, t1=before),
        Stay(after, s.t1, (float(xy[0]), float(xy[1])), yaw),
    ]
