"""A small exact ray-caster: colour, depth and per-object masks for boxes, cylinders and walls."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from psm.schema import Array
from psm.synthetic.world import Look, Part

LIGHT = np.array([0.35, 0.25, 0.9]) / np.linalg.norm([0.35, 0.25, 0.9])
WALL_HEIGHT = 2.6


@dataclass
class Rendered:
    color: Array  # 0..1
    depth: Array  # metres along the optical axis, inf where nothing is hit
    owner: npt.NDArray[np.int64]  # index into the object list, -1 for room surfaces
    alone: npt.NDArray[np.int64]  # pixels each object would fill if nothing hid it


def camera_pose(position: Array, yaw: float, pitch: float) -> Array:
    """World-from-camera with x right, y down, z forward."""
    f = np.array([np.cos(yaw) * np.cos(pitch), np.sin(yaw) * np.cos(pitch), np.sin(pitch)])
    right = np.array([np.sin(yaw), -np.cos(yaw), 0.0])
    pose = np.eye(4)
    pose[:3, :3] = np.stack([right, np.cross(f, right), f], axis=1)
    pose[:3, 3] = position
    return pose


def _hit_part(part: Part, o: Array, d: Array) -> tuple[Array, Array]:
    """Distance and normal of the first hit, for rays already in object space."""
    half = np.array(part.size) / 2
    p = o - np.array(part.at)
    with np.errstate(divide="ignore", invalid="ignore"):
        if part.kind == "box":
            a, b = (-half - p) / d, (half - p) / d
            near, far = np.minimum(a, b), np.maximum(a, b)
            axis = near.argmax(1)
            t = near.max(1)
            hit = (t <= far.min(1)) & (t > 1e-3)
            normal = np.zeros_like(d)
            rows = np.arange(len(d))
            normal[rows, axis] = -np.sign(d[rows, axis])
        else:
            r = half[0]
            aa = (d[:, :2] ** 2).sum(1)
            bb = (p[:2] * d[:, :2]).sum(1)
            disc = bb**2 - aa * ((p[:2] ** 2).sum() - r * r)
            side = (-bb - np.sqrt(np.maximum(disc, 0))) / aa
            zs = p[2] + side * d[:, 2]
            side = np.where((disc > 0) & (side > 1e-3) & (abs(zs) <= half[2]), side, np.inf)
            cap = (np.sign(p[2]) * half[2] - p[2]) / d[:, 2]
            q = p[:2] + cap[:, None] * d[:, :2]
            on_cap = (cap > 1e-3) & ((q**2).sum(1) <= r * r) & (abs(p[2]) > half[2])
            cap = np.where(on_cap, cap, np.inf)
            t = np.minimum(side, cap)
            hit = np.isfinite(t)
            normal = np.zeros_like(d)
            safe = np.where(np.isfinite(side), side, 0)[:, None]
            normal[:, :2] = (p[:2] + safe * d[:, :2]) / r
            top = cap < side
            normal[top] = [0, 0, np.sign(p[2])]
    return np.where(hit, t, np.inf), normal


def texture(look: Look, p: Array) -> Array:
    if look.texture == "bands":
        dark = (p[:, 2] / 0.12).astype(int) % 2 == 1
    elif look.texture == "stripes":
        dark = np.floor((p[:, 0] + p[:, 1]) / 0.1) % 2 == 1
    elif look.texture == "checker":
        dark = np.floor(p / 0.1).sum(1) % 2 == 1
    elif look.texture == "diagonal":
        dark = np.floor((p[:, 0] - p[:, 1] + p[:, 2]) / 0.12) % 2 == 1
    elif look.texture == "grid":
        dark = (np.mod(p, 0.14) < 0.03).any(axis=1)
    else:
        dark = np.zeros(len(p), bool)
    return np.where(dark, 0.55, 1.0)


def _window(
    look: Look, turn: Array, at: Array, pose: Array, k: Array, shape: tuple[int, int]
) -> npt.NDArray[np.int64]:
    """Indices of the pixels an object could cover, from the corners of its bounding box."""
    low = np.min([np.array(p.at) - np.array(p.size) / 2 for p in look.parts], axis=0)
    high = np.max([np.array(p.at) + np.array(p.size) / 2 for p in look.parts], axis=0)
    ends = np.array(
        [[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
    )
    p = (ends @ turn.T + at - pose[:3, 3]) @ pose[:3, :3]
    h, w = shape
    if (p[:, 2] <= 0.05).all():
        return np.empty(0, dtype=np.int64)
    x0, x1, y0, y1 = 0, w, 0, h
    if (p[:, 2] > 0.05).all():
        u, v = k[0, 0] * p[:, 0] / p[:, 2] + k[0, 2], k[1, 1] * p[:, 1] / p[:, 2] + k[1, 2]
        x0, x1 = np.clip([np.floor(u.min()), np.ceil(u.max()) + 1], 0, w).astype(int)
        y0, y1 = np.clip([np.floor(v.min()), np.ceil(v.max()) + 1], 0, h).astype(int)
    return (np.arange(y0, y1)[:, None] * w + np.arange(x0, x1)).ravel()


def render(
    corners: Array,
    objects: list[tuple[Look, Array, float]],
    pose: Array,
    k: Array,
    shape: tuple[int, int],
) -> Rendered:
    h, w = shape
    v, u = np.mgrid[0:h, 0:w]
    rays = np.stack([(u - k[0, 2]) / k[0, 0], (v - k[1, 2]) / k[1, 1], np.ones(shape)], -1).reshape(
        -1, 3
    )
    d, o = rays @ pose[:3, :3].T, pose[:3, 3]  # |z| = 1 in camera space, so distance t is depth
    depth = np.full(len(d), np.inf)
    owner = np.full(len(d), -1)
    shade = np.zeros((len(d), 3))

    def put(t: Array, facing: float, grey: float) -> None:
        closer = t < depth
        depth[closer] = t[closer]
        shade[closer] = grey * (0.55 + 0.45 * abs(facing))

    with np.errstate(divide="ignore", invalid="ignore"):
        for z, up, grey in ((0.0, 1.0, 0.55), (WALL_HEIGHT, -1.0, 0.9)):
            t = (z - o[2]) / d[:, 2]
            t = np.where(t > 1e-3, t, np.inf)
            put(t, up * LIGHT[2], grey)
        for a, b in zip(corners, np.roll(corners, -1, axis=0), strict=True):
            e = b - a
            n = np.array([-e[1], e[0]]) / np.linalg.norm(e)
            t = ((a - o[:2]) @ n) / (d[:, :2] @ n)
            q = o + np.where(np.isfinite(t), t, 0)[:, None] * d
            along = (q[:, :2] - a) @ e / (e @ e)
            good = (
                (t > 1e-3) & (along >= 0) & (along <= 1) & (q[:, 2] >= 0) & (q[:, 2] <= WALL_HEIGHT)
            )
            put(np.where(good, t, np.inf), float(n @ LIGHT[:2]), 0.75)

    alone = np.zeros(len(objects), dtype=np.int64)
    for i, (look, xy, yaw) in enumerate(objects):
        c, s = np.cos(yaw), np.sin(yaw)
        turn = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])  # world from object
        rows = _window(look, turn, np.array([xy[0], xy[1], 0.0]), pose, k, shape)
        if rows.size == 0:
            continue
        lo, ld = (o - [xy[0], xy[1], 0]) @ turn, d[rows] @ turn
        best, normal = np.full(len(ld), np.inf), np.zeros_like(ld)
        for part in look.parts:
            t, n = _hit_part(part, lo, ld)
            closer = t < best
            best[closer], normal[closer] = t[closer], n[closer]
        alone[i] = np.isfinite(best).sum()
        front = best < depth[rows]
        t, normal, rows = best[front], normal[front], rows[front]
        light = 0.55 + 0.45 * np.abs(normal @ turn.T @ LIGHT)
        surface = texture(look, lo + t[:, None] * ld[front])
        depth[rows], owner[rows] = t, i
        shade[rows] = np.array(look.rgb) * (surface * light)[:, None]
    return Rendered(shade.reshape(h, w, 3), depth.reshape(h, w), owner.reshape(h, w), alone)


def surface_points(
    look: Look, xy: Array, yaw: float, count: int, rng: np.random.Generator
) -> Array:
    """Points spread over the outside of an object, in the world frame."""
    out: list[Array] = []
    areas = np.array(
        [p.size[0] * p.size[1] + (p.size[0] + p.size[1]) * p.size[2] for p in look.parts]
    )
    for part, n in zip(look.parts, rng.multinomial(count, areas / areas.sum()), strict=True):
        q = rng.uniform(-0.5, 0.5, (n, 3))
        if part.kind == "box":
            axis = rng.integers(0, 3, n)
            q[np.arange(n), axis] = np.sign(q[np.arange(n), axis]) / 2
        else:
            a = rng.uniform(0, 2 * np.pi, n)
            q[:, 0], q[:, 1] = np.cos(a) / 2, np.sin(a) / 2
        out.append(q * part.size + part.at)
    p = np.concatenate(out)
    c, s = np.cos(yaw), np.sin(yaw)
    world: Array = p @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]).T + [xy[0], xy[1], 0]
    return world
