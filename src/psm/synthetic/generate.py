"""Film synthetic rooms: camera path, sensor noise, degraded boxes, and separate ground truth."""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from psm.eval.truth import Placement, RoomTruth, TrueObject
from psm.io import write_images, write_jsonl
from psm.schema import Array
from psm.synthetic.render import camera_pose, render, surface_points
from psm.synthetic.world import (
    FAMILIES,
    Item,
    Rng,
    free_spot,
    inside,
    make_items,
    place_items,
    room_corners,
    split_stay,
)

VISIT_SPACING = 1000.0  # seconds between the starts of two visits


def camera_path(
    corners: Array, items: list[Item], times: Array, cfg: dict[str, Any], rng: Rng
) -> list[tuple[Array, float, float]]:
    """Walk between free points while looking from one target to the next."""
    solid = [(np.array(s.xy), it.look.radius) for it in items if (s := it.at(times[0]))]

    def free(p: Array) -> bool:
        clear = all(np.linalg.norm(p - q) > r + 0.35 for q, r in solid)
        return clear and inside(p, corners, 0.35)

    def walkable(a: Array, b: Array) -> bool:
        return all(free(a + s * (b - a)) for s in np.linspace(0, 1, 12))

    stops: list[Array] = []
    for _ in range(4000):
        p = rng.uniform(corners.min(0), corners.max(0))
        if free(p) and (
            not stops or (walkable(stops[-1], p) and np.linalg.norm(p - stops[-1]) > 0.8)
        ):
            stops.append(p)
        if len(stops) == cfg["stops"]:
            break
    if not stops:
        raise RuntimeError("no free place for the camera")
    clock = (times - times[0]) / max(times[-1] - times[0], 1e-9)
    knots = np.linspace(0, 1, len(stops))
    xy = np.stack([np.interp(clock, knots, np.array(stops)[:, i]) for i in (0, 1)], axis=1)

    count = max(2, round((times[-1] - times[0]) / cfg["seconds_per_target"]))
    targets = []
    for _ in range(count):
        if solid and rng.random() < 0.8:
            targets.append(solid[int(rng.integers(len(solid)))][0])
        else:
            targets.append(rng.uniform(corners.min(0), corners.max(0)))
    yaws = []
    for p, c in zip(xy, clock, strict=True):
        x = c * (count - 1)
        i = min(int(x), count - 2)
        w = float(np.clip((x - i - 0.4) / 0.6, 0, 1))  # hold, then turn
        first, second = (np.arctan2(*(targets[j] - p)[::-1]) for j in (i, i + 1))
        turn = (second - first + np.pi) % (2 * np.pi) - np.pi
        yaws.append(first + w * turn)
    pitch = rng.uniform(-0.5, -0.35)
    return [
        (np.array([*p, cfg["camera_height"]]), float(y), float(pitch))
        for p, y in zip(xy, yaws, strict=True)
    ]


def move_during_visits(
    items: list[Item],
    corners: Array,
    times: list[Array],
    paths: list[Any],
    cfg: dict[str, Any],
    rng: Rng,
) -> list[str]:
    """Sometimes move an object mid-visit, but only while old and new spots are out of view."""
    log = []
    half = np.arctan(cfg["width"] / 2 / cfg["focal"]) + 0.35

    def hidden(xy: Array, frames: range, path: Any) -> bool:
        for f in frames:
            p, yaw, _ = path[f]
            d = xy - p[:2]
            off = (np.arctan2(d[1], d[0]) - yaw + np.pi) % (2 * np.pi) - np.pi
            if abs(off) < half or np.linalg.norm(d) < 0.7:
                return False
        return True

    for v, (ts, path) in enumerate(zip(times, paths, strict=True)):
        if rng.random() >= cfg["p_move_during_visit"]:
            continue
        for _ in range(60):
            i, f = int(rng.integers(len(items))), int(rng.integers(8, len(ts) - 8))
            k = next((k for k, s in enumerate(items[i].stays) if s.t0 <= ts[f] <= s.t1), None)
            if k is None:
                continue
            # The object stays at its new place in later visits too, until it is moved again.
            old = items[i].stays[k].xy
            later = []
            for m in range(k + 1, len(items[i].stays)):
                if items[i].stays[m].xy != old:
                    break
                later.append(m)
            moments = [float(ts[f])] + [items[i].stays[m].t0 for m in later]
            taken = [
                (np.array(s.xy), it.look.radius)
                for it in items
                if it is not items[i]
                for now in moments
                if (s := it.at(now))
            ]
            taken += [(p[:2], 0.35) for walk in paths[v:] for p, _, _ in walk]
            new = free_spot(corners, items[i].look.radius, taken, rng)
            window = range(f - 4, f + 4)
            if new is None or not hidden(new, window, path):
                continue
            if not hidden(np.array(items[i].stays[k].xy), window, path):
                continue
            yaw = float(rng.uniform(0, 2 * np.pi))
            for m in later:
                items[i].stays[m] = replace(
                    items[i].stays[m], xy=(float(new[0]), float(new[1])), yaw=yaw
                )
            split_stay(items[i], k, float(ts[f - 1]), float(ts[f]), new, yaw)
            log.append(f"visit {v}: item {i} moved during the visit at t={ts[f]:.2f}")
            break
    return log


def make_room(
    folder: Path, truth_file: Path, room: str, split: str, cfg: dict[str, Any], seed: int
) -> list[str]:
    rng = np.random.default_rng(seed)
    family = FAMILIES[split]
    corners = room_corners(family.rooms[int(rng.integers(len(family.rooms)))], rng)
    n = int(cfg["seconds"] * cfg["fps"])
    times = [
        np.round(v * VISIT_SPACING + np.arange(n) / cfg["fps"], 6) for v in range(cfg["visits"])
    ]
    spans = [(float(t[0]), float(t[-1])) for t in times]
    items, log = place_items(make_items(family, cfg, rng), corners, spans, cfg, rng)
    paths = [camera_path(corners, items, t, cfg, rng) for t in times]
    log += move_during_visits(items, corners, times, paths, cfg, rng)

    h, w = cfg["height"], cfg["width"]
    k = np.array([[cfg["focal"], 0, w / 2 - 0.5], [0, cfg["focal"], h / 2 - 0.5], [0, 0, 1.0]])
    records: list[dict[str, Any]] = []
    boxes: dict[str, dict[str, str]] = {}
    dropped: dict[str, list[str]] = {}
    for v, (ts, path) in enumerate(zip(times, paths, strict=True)):
        shift = _small_motion(cfg["visit_shift_m"], cfg["visit_shift_deg"], rng) if v else np.eye(4)
        missing_until: dict[int, int] = {}
        for f, (t, step) in enumerate(zip(ts, path, strict=True)):
            name = f"{room}_v{v}_{f:04d}"
            here = [i for i, it in enumerate(items) if it.at(t)]
            scene = [(items[i].look, np.array(s.xy), s.yaw) for i in here if (s := items[i].at(t))]
            pose = camera_pose(*step)
            image = render(corners, scene, pose, k, (h, w))
            color, depth = _sense(image.color, image.depth, cfg, rng)
            write_images(folder, name, color, depth)
            found, lost = [], []
            for j, i in enumerate(here):
                mask = image.owner == j
                seen = int(mask.sum())
                if seen < cfg["min_pixels"] or seen < cfg["min_unoccluded"] * image.alone[j]:
                    continue
                if f >= missing_until.get(i, -1) and rng.random() < _drop_rate(cfg):
                    burst = rng.random() < 0.5
                    missing_until[i] = f + (int(rng.integers(3, 7)) if burst else 1)
                if f < missing_until.get(i, -1):
                    lost.append(f"o{i}")
                    continue
                found.append((f"o{i}", _loose_box(mask, cfg["box_jitter"], rng)))
            order = rng.permutation(len(found))
            ids = rng.choice(np.arange(100, 1000), len(found), replace=False)
            boxes[name] = {f"b{ids[a]}": found[b][0] for a, b in enumerate(order)}
            if lost:
                dropped[name] = lost
            wobble = _small_motion(cfg["pose_noise_m"], cfg["pose_noise_deg"], rng)
            records.append(
                {
                    "frame_id": name,
                    "t": float(t),
                    "visit": v,
                    "world_from_camera": np.round(shift @ pose @ wobble, 7).tolist(),
                    "boxes": [
                        {"box_id": f"b{ids[a]}", "xyxy": found[b][1]} for a, b in enumerate(order)
                    ],
                }
            )
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {
        "room": room,
        "tier": "synthetic",
        "clock": "seconds",
        "color_format": "jpg",
        "k_color": k.tolist(),
        "k_depth": k.tolist(),
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", newline="\n")
    write_jsonl(folder / "frames.jsonl", records)

    objects = {}
    for i, it in enumerate(items):
        stays = []
        for s in it.stays:
            p = surface_points(it.look, np.array(s.xy), s.yaw, 120, rng)
            center = [*s.xy, float(it.look.size[2] / 2)]
            stays.append(
                Placement(s.t0, s.t1, np.round(center, 4).tolist(), np.round(p, 3).tolist())
            )
        objects[f"o{i}"] = TrueObject(it.look.shape, it.group, stays)
    RoomTruth(room, "synthetic", 1.0, 1.0, False, objects, boxes, dropped).save(truth_file)
    return log


def _drop_rate(cfg: dict[str, Any]) -> float:
    """Chance of starting a miss so that `miss_rate` of boxes are lost overall."""
    mean_length = 0.5 * 1 + 0.5 * 4.5
    return float(cfg["miss_rate"] / (cfg["miss_rate"] + mean_length * (1 - cfg["miss_rate"])))


def _loose_box(mask: Any, jitter: float, rng: Rng) -> list[float]:
    rows, cols = np.flatnonzero(mask.any(1)), np.flatnonzero(mask.any(0))
    x0, x1, y0, y1 = cols[0], cols[-1] + 1, rows[0], rows[-1] + 1
    dx, dy = np.clip(rng.normal(0, jitter, (2, 2)), -0.2, 0.2) * [[x1 - x0], [y1 - y0]]
    h, w = mask.shape
    edges = [max(0, x0 + dx[0]), max(0, y0 + dy[0]), min(w, x1 + dx[1]), min(h, y1 + dy[1])]
    return [round(float(e), 2) for e in edges]


def _sense(color: Array, depth: Array, cfg: dict[str, Any], rng: Rng) -> tuple[Any, Any]:
    """Depth noise that grows with distance, holes at depth edges and at random, colour noise."""
    z = np.where(np.isfinite(depth), depth, 0.0)
    noisy = z + rng.normal(size=z.shape) * cfg["depth_noise"] * (0.001 + 0.0025 * z**2)
    jump = np.zeros(z.shape, bool)
    jump[:, 1:] |= abs(np.diff(z, axis=1)) > 0.15
    jump[1:, :] |= abs(np.diff(z, axis=0)) > 0.15
    holes = (rng.random(z.shape) < cfg["depth_holes"]) | (jump & (rng.random(z.shape) < 0.5))
    noisy[holes | (z > cfg["max_depth"]) | (z <= 0)] = 0.0
    rgb = np.clip(color + rng.normal(0, 0.012, color.shape), 0, 1)
    return (rgb * 255).round().astype(np.uint8), np.maximum(noisy, 0).astype(np.float32)


def _small_motion(metres: float, degrees: float, rng: Rng) -> Array:
    a, b, c = np.radians(rng.normal(0, degrees / np.sqrt(3), 3))
    out = np.eye(4)
    rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    ry = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    rz = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    out[:3, :3] = rx @ ry @ rz
    out[:3, 3] = rng.normal(0, metres / np.sqrt(3), 3)
    return out


def _one(job: tuple[Path, str, str, dict[str, Any], int]) -> list[str]:
    out, room, split, cfg, seed = job
    lines = make_room(out / "obs" / room, out / "truth" / f"{room}.json", room, split, cfg, seed)
    return [f"{room}: {line}" for line in lines]


def generate(
    out: Path, split: str, rooms: int, cfg: dict[str, Any], seed: int, workers: int = 4
) -> list[str]:
    """Each room has its own seed, so the result does not depend on the number of workers."""
    jobs = [(out, f"syn_{split}_{r:02d}", split, cfg, seed * 1000 + r) for r in range(rooms)]
    if workers <= 1 or rooms == 1:
        return [line for job in jobs for line in _one(job)]
    with ProcessPoolExecutor(min(workers, rooms)) as pool:
        return [line for lines in pool.map(_one, jobs) for line in lines]
