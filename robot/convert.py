"""Robot recordings (ObChange, TU Wien, CC BY 4.0) -> the common room format, with separate truth.

    python robot/convert.py kitchen living        (rules: docs/DECISIONS.md D52)

Needs robot/fetch.py first. What the data says about an object in a visit:
  - its surface is labelled in that visit's reconstruction: it stood there;
  - it is not labelled: it was not on the furniture. The authors labelled every object of their set
    in every recording, and count one without a label as removed.
Boxes are made as for 3RScan: from the labelled surface that the depth picture confirms, loosened,
some of them left out, and named anew in every frame. The camera pose is the robot's own, as it knew
it at that moment. It drifts against the authors' reconstruction: a point 1 m ahead is off by 1 cm
(median) in the kitchen, by 3 cm in the living area and by up to 20 cm there, which would put a box
beside its object. So for the boxes, and only for them, the labelled surfaces are first laid onto
the depth picture: all together, then each piece of furniture on its own, because the authors
reconstructed each on its own. This reads ground truth, so nothing that answers questions may
import it.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing, minimum_filter
from scipy.spatial.transform import Rotation, Slerp

from psm.degrade import Misses, loosen, name_boxes
from psm.eval.truth import Placement, RoomTruth, TrueObject
from psm.io import write_jsonl

RAW, LABELS, OUT = Path("data/robot/raw"), Path("data/robot/labels"), Path("data/robot/rooms")
ROOMS = {"kitchen": "Kitchen", "living": "LivingArea"}
SCENES = [f"scene{i}" for i in range(2, 7)]  # scene1 has no labels
CAMERA = "head_rgbd_sensor_rgb_frame"
RATE = 3.0  # pictures per second, as in the synthetic rooms
# Two visits to the living area call its four stacking cups a, b, c, d, the others h, i, j. Colours,
# marks and size are the same, and the set has no two cups of one size (D52, rule 21; cups.py).
RENAMED = {f"065-{a}_cups": f"065-{b}_cups" for a, b in zip("abcd", "ghij", strict=True)}
SEED, MISS_RATE, JITTER, MIN_PIXELS, MIN_UNOCCLUDED = 1, 0.10, 0.05, 400, 0.3
AGREE = 0.04  # metres between the measured depth and the labelled surface
SAME_SPOT = 0.05  # an object found this close to its old place has not moved
WORKERS = 5
ENOUGH = 20_000  # points of each surface used to lay it onto a depth picture
FIT, ROUGH = 0.005, 0.015  # metres: the median gap up to which one piece, or all together, fit


def matrix(v: Any) -> np.ndarray:
    pose = np.eye(4)
    pose[:3, :3], pose[:3, 3] = Rotation.from_quat(v[3:]).as_matrix(), v[:3]
    return pose


class Poses:
    """Where the camera was at any moment, from the robot's wheels, joints and localisation."""

    def __init__(self, fixed: list[Any], rows: list[dict[str, Any]]) -> None:
        self.fixed = {child: (parent, matrix(v)) for _, parent, child, v in fixed}
        self.moving: dict[str, dict[float, tuple[str, list[float]]]] = {}
        for row in rows:
            for t, parent, child, v in row["poses"]:
                self.moving.setdefault(child, {})[t] = (parent, v)
        self.times = {child: np.array(sorted(s)) for child, s in self.moving.items()}

    def edge(self, child: str, t: float) -> tuple[str, np.ndarray, float]:
        """(parent, pose in the parent, seconds to the nearest sample)"""
        if child in self.fixed:
            return *self.fixed[child], 0.0
        times, samples = self.times[child], self.moving[child]
        i = int(np.clip(np.searchsorted(times, t), 1, len(times) - 1))
        a, b = times[i - 1], times[i]
        (parent, va), (_, vb) = samples[a], samples[b]
        share = float(np.clip((t - a) / (b - a), 0, 1))
        pose = np.eye(4)
        pose[:3, 3] = (1 - share) * np.array(va[:3]) + share * np.array(vb[:3])
        turn = Slerp([0, 1], Rotation.from_quat([va[3:], vb[3:]]))
        pose[:3, :3] = turn(share).as_matrix()
        return parent, pose, float(min(abs(t - a), abs(t - b)))

    def camera(self, t: float) -> tuple[np.ndarray, float]:
        """(room from camera, seconds to the nearest sample of the worst part)"""
        pose, frame, worst = np.eye(4), CAMERA, 0.0
        while frame != "map":
            frame, step, away = self.edge(frame, t)
            pose, worst = step @ pose, max(worst, away)
        return pose, worst


def surface(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Points and normals of a binary PCD file."""
    head, body = path.read_bytes().split(b"DATA binary\n", 1)
    about = {k: v.split() for k, _, v in (x.partition(" ") for x in head.decode().splitlines())}
    if set(about["SIZE"]) != {"4"} or set(about["COUNT"]) != {"1"}:
        raise ValueError(f"{path}: expected plain 4-byte columns")
    names, count = about["FIELDS"], int(about["POINTS"][0])
    table = np.frombuffer(body, "<f4", count * len(names)).reshape(count, -1).astype(float)
    at, up = names.index("x"), names.index("normal_x")
    return table[:, at : at + 3], table[:, up : up + 3]


def called(folder: Path) -> set[str]:
    """What the data set calls the objects of one visit."""
    lines = [x for f in folder.glob("*/objects.txt") for x in f.read_text().splitlines()]
    return {x.split()[0] for x in lines if x.strip()}


def objects(folder: Path) -> list[tuple[dict[str, np.ndarray], tuple[np.ndarray, np.ndarray]]]:
    """Every labelled piece of furniture of one visit: the objects on it, and its surface."""
    parts: list[tuple[dict[str, np.ndarray], tuple[np.ndarray, np.ndarray]]] = []
    labelled = called(folder)
    if any(RENAMED.get(n) in labelled for n in labelled):
        raise ValueError(f"{folder}: both names of one cup in one visit")
    for part in sorted(folder.iterdir()):
        points, normals = surface(part / "surface.pcd")
        good = np.isfinite(points).all(axis=1)
        whole = np.flatnonzero(good & np.isfinite(normals).all(axis=1))
        whole = whole[:: 1 + len(whole) // ENOUGH]
        things: dict[str, np.ndarray] = {}
        for line in (part / "objects.txt").read_text().splitlines():
            name, *rest = line.split() or [""]
            if name:
                mine = np.array([int(w) for w in rest if w not in ("true", "false")])
                things[RENAMED.get(name, name)] = points[mine[good[mine]]]
        parts.append((things, (points[whole], normals[whole])))
    for name in {n for things, _ in parts for n in things}:
        # one object in the reconstructions of neighbouring pieces: the one that shows most counts
        found = sorted((t for t, _ in parts if name in t), key=lambda t: -len(t[name]))
        for other in found[1:]:
            gap = np.linalg.norm(middle(other[name]) - middle(found[0][name]))
            if gap > 0.3:
                raise ValueError(f"{folder}: {name} stands at two places, {gap:.2f} m apart")
            del other[name]
    return parts


def middle(points: np.ndarray) -> np.ndarray:
    low, high = np.percentile(points, [1, 99], axis=0)
    return np.asarray((low + high) / 2)


def project(
    points: np.ndarray, pose: np.ndarray, k: np.ndarray, shape: tuple[int, ...]
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Which points fall into the picture, in which column and row, and how far away they are."""
    c = (points - pose[:3, 3]) @ pose[:3, :3]
    i = np.flatnonzero(c[:, 2] > 0.3)
    c = c[i]
    u = np.round(k[0, 0] * c[:, 0] / c[:, 2] + k[0, 2]).astype(int)
    v = np.round(k[1, 1] * c[:, 1] / c[:, 2] + k[1, 2]).astype(int)
    ok = (u >= 0) & (u < shape[1]) & (v >= 0) & (v < shape[0])
    return i[ok], u[ok], v[ok], c[ok, 2]


def lay(
    surfaces: tuple[np.ndarray, np.ndarray],
    pose: np.ndarray,
    k: np.ndarray,
    depth: np.ndarray,
    start: np.ndarray,
    limit: float = FIT,
) -> np.ndarray | None:
    """The small motion that lays the labelled surfaces onto a depth picture, or None if too little
    of them is in view or they do not fit. Point to plane; readings far off count less, and a
    direction that the picture says nothing about stays as in `start`."""
    points, normals = surfaces
    ahead = pose[:3, 3] + pose[:3, 2]  # turns are taken about a point 1 m before the camera
    move, total, rest = start, np.zeros(6), np.inf
    near = project(points @ start[:3, :3].T + start[:3, 3], pose, k, depth.shape)[0]
    points, normals = points[near], normals[near]
    for step in range(10):
        p, n = points @ move[:3, :3].T + move[:3, 3], normals @ move[:3, :3].T
        i, u, v, z = project(p, pose, k, depth.shape)
        measured = depth[v, u]
        sight = (pose[:3, 3] - p[i]) / np.linalg.norm(pose[:3, 3] - p[i], axis=1)[:, None]
        ok = (measured > 0) & (np.abs(measured - z) < (0.1 if step < 4 else 0.05))
        ok &= (sight * n[i]).sum(axis=1) > 0.25  # it faces the camera
        if ok.sum() < 1000:
            return None
        i, u, v, z = i[ok], u[ok], v[ok], measured[ok]
        seen = np.column_stack([(u - k[0, 2]) / k[0, 0] * z, (v - k[1, 2]) / k[1, 1] * z, z])
        gap = ((seen @ pose[:3, :3].T + pose[:3, 3] - p[i]) * n[i]).sum(axis=1)
        weight = 1 / (1 + (gap / 0.01) ** 2)
        lean = np.column_stack([n[i], np.cross(p[i] - ahead, n[i])])
        hold = 0.001 * weight.sum()
        x = np.linalg.solve(
            (lean * weight[:, None]).T @ lean + hold * np.eye(6),
            (lean * weight[:, None]).T @ gap - hold * total,
        )
        total, rest = total + x, float(np.median(np.abs(gap)))
        change = np.eye(4)
        change[:3, :3] = Rotation.from_rotvec(x[3:]).as_matrix()
        change[:3, 3] = ahead + x[:3] - change[:3, :3] @ ahead
        move = change @ move
    return move if rest < limit else None


def outline(
    points: np.ndarray, pose: np.ndarray, k: np.ndarray, depth: np.ndarray
) -> tuple[int, int, tuple[float, float, float, float]] | None:
    """How an object looks in one picture: pixels that the depth confirms, pixels it would cover
    with nothing in front of it, and the edges of what is not hidden."""
    _, u, v, z = project(points, pose, k, depth.shape)
    if not len(z):
        return None
    front = np.full(depth.shape, np.inf)
    np.minimum.at(front, (v, u), z)
    front[front > minimum_filter(front, 5) + 0.03] = np.inf  # its own far side is not in view
    drawn = np.isfinite(front)
    gap = np.where(drawn & (depth > 0), depth - np.where(drawn, front, 0), np.nan)
    agree = drawn & (np.abs(np.nan_to_num(gap, nan=9.0)) < AGREE)
    open_ = agree | (drawn & np.isnan(gap))  # confirmed, or no reading there
    if not agree.any():
        return None
    rows, cols = np.nonzero(open_)
    (x0, x1), (y0, y1) = np.percentile(cols, [1, 99]), np.percentile(rows, [1, 99])
    full = np.ones((3, 3), bool)  # the points are 2 mm apart: close the gaps between them
    shown, alone = (int(binary_closing(m, full).sum()) for m in (agree, drawn))
    return shown, alone, (float(x0), float(y0), float(x1) + 1, float(y1) + 1)


def pick(rows: list[dict[str, Any]], rate: float) -> list[dict[str, Any]]:
    """The moments nearest to `rate` per second; more than that may have been fetched."""
    times = np.array([r["t_color"] for r in rows])
    goals = np.arange(times[0], times[-1] + 1e-3, 1 / rate)
    return [rows[i] for i in sorted({int(np.abs(times - g).argmin()) for g in goals})]


def visit(job: tuple[str, str, int, float, Path]) -> dict[str, Any]:
    """The frames of one recording with their boxes, written to `folder`, and where things stood."""
    room, scene, n, rate, folder = job
    raw = RAW / room / scene
    rows = [json.loads(x) for x in (raw / "frames.jsonl").read_text().splitlines()]
    rows.sort(key=lambda r: r["t_color"])
    about = json.loads((raw / "recording.json").read_text())
    k = np.array(about["camera"]["k"]).reshape(3, 3)
    poses, parts = Poses(about["fixed"], rows), objects(LABELS / ROOMS[room] / scene)
    everything = tuple(np.concatenate([s[side] for _, s in parts]) for side in (0, 1))
    rng = np.random.default_rng([SEED, *f"{room} {scene}".encode()])
    misses, move = Misses(MISS_RATE, rng), np.eye(4)
    frames, gaps, moved, rough, exact = [], [], [], [], {}
    for i, r in enumerate(pick(rows, rate)):
        pose, away = poses.camera(r["t_depth"])
        gaps.append(away)
        depth = np.asarray(Image.open(raw / r["depth"])).astype(float) / 1000
        laid = lay(everything, pose, k, depth, move, ROUGH)
        if laid is not None:
            move, ahead = laid, pose @ [0, 0, 1, 1]
            moved.append(float(np.linalg.norm(move @ ahead - ahead)))
        found, lost, frame = [], [], f"{folder.name}_v{n}_{i:04d}"
        exact[frame] = {"picture": (raw / r["color"]).as_posix(), "boxes": {}}
        fitted = np.linalg.inv(move) @ pose  # where the camera was in the authors' reconstruction
        exact[frame]["pose"] = np.round(fitted, 7).tolist()
        for things, surfaces in parts:
            near = [t for t, points in things.items() if outline(points, fitted, k, depth)]
            if not near:
                continue
            own = lay(surfaces, pose, k, depth, move)
            rough.append(own is None)
            for thing in near:
                on_it = fitted if own is None else np.linalg.inv(own) @ pose
                seen = outline(things[thing], on_it, k, depth)
                if seen is None or seen[0] < MIN_PIXELS or seen[0] < MIN_UNOCCLUDED * seen[1]:
                    continue
                exact[frame]["boxes"][thing] = np.round(seen[2], 2).tolist()
                if misses.lost(thing, i):
                    lost.append(thing)
                    continue
                box = loosen(seen[2], depth.shape, JITTER, rng)
                if box[2] - box[0] > 1 and box[3] - box[1] > 1:
                    found.append((thing, box))
        public, private = name_boxes(found, rng)
        for kind, end in (("color", "jpg"), ("depth", "png")):
            (folder / kind).mkdir(parents=True, exist_ok=True)
            (folder / kind / f"{frame}.{end}").write_bytes((raw / r[kind]).read_bytes())
        frames.append((frame, r["t_color"], pose, public, private, lost))
    return {
        "frames": frames,
        "things": {name: points for things, _ in parts for name, points in things.items()},
        "k": k,
        "gaps": gaps,
        "moved": moved,
        "rough": rough,
        "exact": exact,
    }


def convert(room: str, out: Path, scenes: list[str], rate: float = RATE) -> str:
    """Write one room and its truth; return one line about it."""
    name = f"robot_{room}"
    folder = out / "obs" / name
    jobs = [(room, scene, n, rate, folder) for n, scene in enumerate(scenes)]
    if WORKERS > 1:
        with ProcessPoolExecutor(WORKERS) as pool:
            visits = list(pool.map(visit, jobs))
    else:
        visits = [visit(job) for job in jobs]
    begin = visits[0]["frames"][0][1]
    frames, boxes, dropped, spans = [], {}, {}, []
    stood: dict[str, list[tuple[int, np.ndarray]]] = {}
    for n, v in enumerate(visits):
        for frame, t, pose, public, private, lost in v["frames"]:
            pose = np.round(pose, 7).tolist()
            line = {"frame_id": frame, "t": round(t - begin, 3), "visit": n}
            frames.append({**line, "world_from_camera": pose, "boxes": public})
            boxes[frame] = private
            if lost:
                dropped[frame] = lost
        spans.append((frames[-len(v["frames"])]["t"], frames[-1]["t"]))
        for thing, points in v["things"].items():
            stood.setdefault(thing, []).append((n, points))
    rng = np.random.default_rng(SEED)
    truth = {}
    for thing, places in sorted(stood.items()):
        stays: list[Placement] = []
        for n, points in places:
            center = middle(points)
            last = stays[-1] if stays else None
            if (
                last
                and last.t1 == spans[n - 1][1]
                and np.linalg.norm(center - last.center) < SAME_SPOT
            ):
                last.t1 = spans[n][1]
                continue
            some = points[rng.choice(len(points), min(200, len(points)), replace=False)]
            stays.append(
                Placement(*spans[n], np.round(center, 4).tolist(), np.round(some, 3).tolist())
            )
        truth[thing] = TrueObject(thing, thing, stays)
    k = visits[0]["k"].tolist()
    manifest = {
        "room": name,
        "tier": "robot",
        "clock": "seconds since the first picture",
        "source": "Edith Langer, ObChange, TU Wien, https://doi.org/10.48436/y3ggy-hxp10, "
        "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); thinned, boxes added",
        "color_format": "jpg",
        "k_color": k,
        "k_depth": k,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", newline="\n")
    write_jsonl(folder / "frames.jsonl", frames)
    RoomTruth(name, "robot", 1.0, 1.0, False, truth, boxes, dropped).save(
        out / "truth" / f"{name}.json"
    )
    # for scoring only: every box before noise and misses, and the camera as fitted to the labels
    exact = {frame: about for v in visits for frame, about in v["exact"].items()}
    (out / "exact").mkdir(exist_ok=True)
    (out / "exact" / f"{name}.json").write_text(json.dumps(exact) + "\n", newline="\n")
    gaps, moved = (
        1000 * np.array([x for v in visits for x in v[key]]) for key in ("gaps", "moved")
    )
    rough = [x for v in visits for x in v["rough"]]
    if not len(moved):
        raise SystemExit(f"{name}: the labelled surfaces fit none of the depth pictures")
    return (
        f"{name}: {len(frames)} frames in {len(scenes)} visits, {len(truth)} objects, "
        f"{sum(map(len, boxes.values()))} boxes in {sum(map(bool, boxes.values()))} frames, "
        f"{sum(map(len, dropped.values()))} left out; nearest pose sample {np.median(gaps):.0f} ms "
        f"away, at most {max(gaps):.0f}; surfaces laid onto {len(moved)} depth pictures, which "
        f"moved a point 1 m ahead by {np.median(moved):.0f} mm, at most {max(moved):.0f}; for "
        f"{sum(rough)} of {len(rough)} pieces of furniture in view no fit of their own"
    )


if __name__ == "__main__":
    for which in sys.argv[1:] or ROOMS:
        print(convert(which, OUT, SCENES))
