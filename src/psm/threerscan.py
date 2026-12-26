"""3RScan -> the common room format, with separate ground truth. Rules: docs/EVAL_PROTOCOL.md 2, 6.

Reads the labelled meshes, so nothing that answers questions may import this module.

What 3RScan does and does not tell us about an object in a later visit:
  - it is in that visit's labelled mesh: it was there, at the place given by its annotated motion;
  - it is missing and listed as removed: it was gone;
  - it is missing and not listed: we do not know. Most such objects were simply not scanned again.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from PIL import Image
from scipy.spatial import cKDTree

from psm.degrade import Misses, loosen, name_boxes
from psm.eval.truth import Placement, RoomTruth, TrueObject
from psm.io import write_images, write_jsonl
from psm.schema import Array

Ints = npt.NDArray[np.int64]
STRUCTURE = {1, 2, 8, 9, 12, 15}  # RIO27: wall, floor, door, window, curtain, ceiling
MIN_VERTICES = 50  # smaller label fragments are ignored
EDGE = 1e-9  # so that a pixel on the edge shared by two triangles is never missed
NEAR = 0.1  # metres; triangles reaching closer to the camera are not drawn


@dataclass
class Mesh:
    xyz: Array
    faces: Ints
    owner: Ints  # object ID per vertex
    rio27: Ints


def read_mesh(path: Path) -> Mesh:
    """Labelled mesh, ASCII PLY with triangles only."""
    head, body = path.read_bytes().split(b"end_header", 1)
    lines = [line.split() for line in head.decode("ascii").splitlines()]
    if ["format", "ascii", "1.0"] not in lines:
        raise ValueError(f"{path}: expected an ASCII PLY file")
    counts = {w[1]: int(w[2]) for w in lines if w[0] == "element"}
    names = [w[-1] for w in lines if w[0] == "property" and w[1] != "list"]
    values = np.array(body.split(), dtype=float)
    split = counts["vertex"] * len(names)
    v = values[:split].reshape(-1, len(names))
    f = values[split:].reshape(counts["face"], -1)
    if f.shape[1] != 4 or not (f[:, 0] == 3).all():
        raise ValueError(f"{path}: expected triangles only")
    column = {n: v[:, i] for i, n in enumerate(names)}
    return Mesh(
        xyz=np.stack([column[a] for a in "xyz"], axis=1),
        faces=f[:, 1:].astype(np.int64),
        owner=column["objectId"].astype(np.int64),
        rio27=column["RIO27"].astype(np.int64),
    )


@dataclass
class Sequence:
    """One visit's frames, read from sequence.zip on demand."""

    archive: zipfile.ZipFile
    names: list[str]
    k_color: Array
    k_depth: Array

    def pose(self, name: str) -> Array:
        return np.array(self.archive.read(f"{name}.pose.txt").split(), dtype=float).reshape(4, 4)

    def depth(self, name: str) -> npt.NDArray[np.uint16]:
        """Millimetres, 0 where there is no reading."""
        raw = self.archive.read(f"{name}.depth.pgm")
        m = re.match(rb"P5\s+(?:#.*\n)?(\d+)\s+(\d+)\s+(\d+)\s", raw)
        if m is None or int(m[3]) <= 255:
            raise ValueError(f"{name}: not a 16-bit depth image")
        image = np.frombuffer(raw[m.end() :], ">u2").reshape(int(m[2]), int(m[1]))
        return image.astype(np.uint16)

    def color(self, name: str) -> Image.Image:
        return Image.open(io.BytesIO(self.archive.read(f"{name}.color.jpg"))).convert("RGB")


def open_sequence(path: Path) -> Sequence:
    archive = zipfile.ZipFile(path)
    text = archive.read("_info.txt").decode()
    info = dict(line.split(" = ", 1) for line in text.splitlines() if " = " in line)
    if int(info["m_depthShift"]) != 1000:
        raise ValueError(f"{path}: depth is not in millimetres")

    def matrix(key: str) -> Array:
        return np.array(info[key].split(), dtype=float).reshape(4, 4)

    for key in ("m_calibrationColorExtrinsic", "m_calibrationDepthExtrinsic"):
        if not np.allclose(matrix(key), np.eye(4)):
            raise ValueError(f"{path}: colour and depth are not registered")
    names = sorted(n[: -len(".pose.txt")] for n in archive.namelist() if n.endswith(".pose.txt"))
    return Sequence(
        archive,
        names,
        matrix("m_calibrationColorIntrinsic")[:3, :3],
        matrix("m_calibrationDepthIntrinsic")[:3, :3],
    )


def draw_owners(
    camera: Array, faces: Ints, owner: Ints, k: Array, shape: tuple[int, int]
) -> tuple[Ints, Array, Ints]:
    """Draw a mesh with a depth buffer. Returns the front object per pixel (-1 for none), its
    depth, and for every object how many pixels it would cover with nothing in front of it."""
    h, w = shape
    z = camera[:, 2]
    safe = np.where(z > NEAR, z, 1.0)
    u = k[0, 0] * camera[:, 0] / safe + k[0, 2]
    v = k[1, 1] * camera[:, 1] / safe + k[1, 2]
    # Skip triangles that touch the near plane or lie wholly beyond one side of the image.
    beyond = (u < 0) | (u > w - 1) << 1 | (v < 0) << 2 | (v > h - 1) << 3
    beyond[z <= NEAR] = 0
    fa, fb, fc = faces.T
    faces = faces[(beyond[fa] & beyond[fb] & beyond[fc]) == 0]
    faces = faces[(z[faces] > NEAR).all(axis=1)]
    fu, fv = u[faces], v[faces]
    x0 = np.maximum(np.ceil(fu.min(1)), 0).astype(np.int64)
    y0 = np.maximum(np.ceil(fv.min(1)), 0).astype(np.int64)
    x1 = np.minimum(np.floor(fu.max(1)), w - 1).astype(np.int64)
    y1 = np.minimum(np.floor(fv.max(1)), h - 1).astype(np.int64)
    area = (fu[:, 1] - fu[:, 0]) * (fv[:, 2] - fv[:, 0])
    area -= (fu[:, 2] - fu[:, 0]) * (fv[:, 1] - fv[:, 0])
    keep = (x1 >= x0) & (y1 >= y0) & (abs(area) > 1e-9)
    side = np.maximum(x1 - x0, y1 - y0) + 1
    pixels, depths, objects = [], [], []
    low = 0
    for high in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512):
        i = np.flatnonzero(keep & (side > low) & (side <= high))
        low = high
        if not len(i):
            continue
        oy, ox = (a.ravel() for a in np.mgrid[0:high, 0:high])
        px, py = x0[i, None] + ox, y0[i, None] + oy
        a, b, c = ((fu[i, j, None], fv[i, j, None]) for j in range(3))
        wb = ((px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (py - a[1])) / area[i, None]
        wc = ((b[0] - a[0]) * (py - a[1]) - (px - a[0]) * (b[1] - a[1])) / area[i, None]
        wa = 1 - wb - wc
        hit = (wa > -EDGE) & (wb > -EDGE) & (wc > -EDGE) & (px <= x1[i, None]) & (py <= y1[i, None])
        iz = 1 / z[faces[i]]
        inverse = wa * iz[:, [0]] + wb * iz[:, [1]] + wc * iz[:, [2]]
        t, _ = np.nonzero(hit)
        pixels.append(py[hit] * w + px[hit])
        depths.append(1 / inverse[hit])
        objects.append(owner[faces[i[t], 0]])
    front = np.full(h * w, np.inf)
    owners = np.full(h * w, -1, dtype=np.int64)
    alone = np.zeros(int(owner.max()) + 1, dtype=np.int64)
    if pixels:
        p, d, o = np.concatenate(pixels), np.concatenate(depths), np.concatenate(objects)
        np.minimum.at(front, p, d)
        first = d <= front[p]
        owners[p[first]] = o[first]
        alone += np.bincount(np.unique(o * (h * w) + p) // (h * w), minlength=len(alone))
    return owners.reshape(h, w), front.reshape(h, w), alone


def move(t: Array, points: Array) -> Array:
    return np.asarray(points @ t[:3, :3].T + t[:3, 3])


def column_major(values: list[float]) -> Array:
    """3RScan stores 4x4 matrices column by column, in metres (the official FAQ says mm)."""
    t = np.array(values, dtype=float).reshape(4, 4, order="F")
    if not np.allclose(t[:3, :3] @ t[:3, :3].T, np.eye(3), atol=1e-2):
        raise ValueError("annotated motion is not rigid")
    return t


def load_metadata(path: Path) -> dict[str, dict[str, Any]]:
    return {r["reference"]: r for r in json.loads(path.read_text(encoding="utf8"))}


def object_labels(folder: Path) -> dict[int, dict[str, Any]]:
    groups = json.loads((folder / "semseg.v2.json").read_text(encoding="utf8"))["segGroups"]
    return {int(g["objectId"]): g for g in groups}


# -- where every object was, visit by visit ----------------------------------------------------

STRIDE = 10_000  # time = STRIDE * visit + frame number
SAME_SPOT = 0.05  # an annotated motion smaller than this is not a move (as in Living Scenes)
MOVED = 0.15  # an unannotated object whose surface is further off than this did move
SIZE_RATIO = 1.5  # look-alikes: every sorted box side agrees within this factor (D15)
GENERIC = {"item", "items", "object", "objects"}


def surface_gap(a: Array, b: Array) -> float:
    """Typical distance between two scans of one surface. Either scan may be incomplete."""
    a, b = a[:: len(a) // 1500 + 1], b[:: len(b) // 1500 + 1]
    return float(min(np.median(cKDTree(a).query(b)[0]), np.median(cKDTree(b).query(a)[0])))


def middle(points: Array) -> Array:
    low, high = np.percentile(points, [1, 99], axis=0)
    return np.asarray((low + high) / 2)


@dataclass
class Visit:
    """One visit's labelled objects, in the room frame (that of the first visit)."""

    name: str
    to_room: Array
    clouds: dict[int, Array]
    labels: dict[int, dict[str, Any]]
    kind: dict[int, int]  # RIO27 class
    rigid: dict[int, Array]  # annotated motion, first visit -> this visit's own frame
    nonrigid: set[int]
    removed: set[int]


def load_visit(folder: Path, record: dict[str, Any] | None) -> tuple[Visit, Mesh]:
    mesh, labels = read_mesh(folder / "labels.instances.annotated.v2.ply"), object_labels(folder)
    to_room = np.eye(4) if record is None else column_major(record["transform"])
    room_xyz = move(to_room, mesh.xyz)
    clouds, kind = {}, {}
    for o in labels:
        mine = mesh.owner == o
        if mine.sum() >= MIN_VERTICES:
            clouds[o] = room_xyz[mine]
            kind[o] = int(np.bincount(mesh.rio27[mine]).argmax())
    record = record or {"rigid": [], "nonrigid": [], "removed": []}
    rigid = {r["instance_reference"]: column_major(r["transform"]) for r in record["rigid"]}
    lists = set(record["nonrigid"]), set(record["removed"])
    return Visit(folder.name, to_room, clouds, labels, kind, rigid, *lists), mesh


def trackable(visits: list[Visit]) -> dict[int, int]:
    """Objects that are not part of the building -> the first visit whose scan contains them."""
    first: dict[int, int] = {}
    for n, v in enumerate(visits):
        for o in v.clouds:
            if v.kind[o] not in STRUCTURE and "/other room" not in v.labels[o]["label"]:
                first.setdefault(o, n)
    return first


def follow(o: int, first: int, visits: list[Visit]) -> tuple[list[tuple[int, int, Array]], Ints]:
    """Places of one object as (first visit, last visit, surface), and visits nobody can judge."""
    home = visits[first].clouds[o]
    places: list[tuple[int, int, Array]] = []
    unknown, away = [], True  # `away`: known to be out of the room since the last place
    for n, v in enumerate(visits):
        cloud = v.clouds.get(o)
        if cloud is None:
            if o in v.removed:
                away = True
            else:
                unknown.append(n)
            continue
        here = move(v.to_room @ v.rigid[o], home) if o in v.rigid and first == 0 else None
        last = places[-1][2] if places else None
        if last is None:
            now, stayed = home, False
        elif here is not None:
            shift = np.linalg.norm(last - here, axis=1).mean() if len(last) == len(here) else 1.0
            stayed = bool(shift < SAME_SPOT)
            now = here
        elif surface_gap(last, cloud) <= MOVED:
            now, stayed = last, True
        else:
            now, stayed = home if surface_gap(home, cloud) <= MOVED else cloud, False
        if stayed and not away:
            places[-1] = (places[-1][0], n, places[-1][2])
        else:
            places.append((n, n, now))
        away = False
    return places, np.array(unknown, dtype=np.int64)


def looks(visits: list[Visit], first: dict[int, int], ambiguity: list[Any]) -> dict[int, str]:
    """Groups of look-alikes: listed by 3RScan as interchangeable, or same class and size."""
    kind, size = {}, {}
    for o, n in first.items():
        label, rio = visits[n].labels[o]["label"], visits[n].kind[o]
        named = "item" if label in GENERIC else label
        kind[o] = named if rio in (0, 26) else f"class {rio}"
        size[o] = np.sort(np.maximum(visits[n].labels[o]["obb"]["axesLengths"], 0.05))
    group = {o: o for o in first}

    def root(o: int) -> int:
        while group[o] != o:
            o = group[o]
        return o

    listed = {(p["instance_source"], p["instance_target"]) for g in ambiguity for p in g}
    for a in first:
        for b in first:
            ratio = np.maximum(size[a] / size[b], size[b] / size[a]).max()
            if (a < b and kind[a] == kind[b] and ratio <= SIZE_RATIO) or (a, b) in listed:
                low, high = sorted((root(a), root(b)))
                group[high] = low
    return {o: f"g{root(o)}" for o in first}


def room_objects(
    visits: list[Visit], frames: list[int], ambiguity: list[Any], rng: np.random.Generator
) -> dict[str, TrueObject]:
    first = trackable(visits)
    look = looks(visits, first, ambiguity)
    out = {}
    for o, n in first.items():
        places, unknown = follow(o, n, visits)
        stays = []
        for a, b, points in places:
            some = points[rng.choice(len(points), min(200, len(points)), replace=False)]
            stays.append(
                Placement(
                    float(STRIDE * a),
                    float(STRIDE * b + frames[b]),
                    np.round(middle(points), 4).tolist(),
                    np.round(some, 3).tolist(),
                )
            )
        gaps = [[float(STRIDE * v), float(STRIDE * v + frames[v])] for v in unknown.tolist()]
        out[f"o{o}"] = TrueObject(visits[n].labels[o]["label"], look[o], stays, gaps)
    return out


# -- frames and boxes --------------------------------------------------------------------------


def convert_visit(
    folder: Path, out: Path, room: str, n: int, record: Any, tracked: set[int], cfg: dict[str, Any]
) -> dict[str, Any]:
    """Write one visit's images; return its frame records, box owners and withheld boxes."""
    visit, mesh = load_visit(folder, record)
    seq = open_sequence(folder / "sequence.zip")
    rng = np.random.default_rng([cfg["seed"], *folder.name.encode()])
    misses = Misses(cfg["miss_rate"], rng)
    shrink = cfg["color_shrink"]
    k = seq.k_color.copy()
    k[:2] /= shrink  # half a pixel of offset is ignored: far below the box jitter
    records, boxes, dropped, skipped, errors = [], {}, {}, [], []
    for frame in seq.names:
        number = int(frame.split("-")[1])
        name = f"{room}_v{n}_{number:04d}"
        pose, depth = seq.pose(frame), seq.depth(frame)
        rigid = np.isfinite(pose).all() and np.allclose(
            pose[:3, :3] @ pose[:3, :3].T, np.eye(3), atol=1e-2
        )
        if not rigid or not (depth > 0).any():
            skipped.append(name)
            continue
        h, w = depth.shape
        camera = move(np.linalg.inv(pose), mesh.xyz)
        owners, front, alone = draw_owners(camera, mesh.faces, mesh.owner, seq.k_depth, (h, w))
        both = (owners >= 0) & (depth > 0)
        if both.any():
            errors.append(float(np.median(abs(front[both] - depth[both] / 1000))))
        image = seq.color(frame)
        image = image.resize((image.width // shrink, image.height // shrink), Image.Resampling.BOX)
        shown = np.bincount(owners[owners >= 0], minlength=len(alone))
        found, lost = [], []
        for o in np.flatnonzero(shown >= cfg["min_pixels"]).tolist():
            if (
                o not in tracked
                or o not in visit.clouds
                or shown[o] < cfg["min_unoccluded"] * alone[o]
            ):
                continue
            if misses.lost(o, number):
                lost.append(f"o{o}")
                continue
            rows, cols = np.nonzero(owners == o)  # stray label pixels are cut off at 1 percent
            (x0, x1), (y0, y1) = np.percentile(cols, [1, 99]), np.percentile(rows, [1, 99])
            x1, y1 = x1 + 1, y1 + 1
            kd, kc = seq.k_depth, k
            x0, x1 = ((e - kd[0, 2]) / kd[0, 0] * kc[0, 0] + kc[0, 2] for e in (x0, x1))
            y0, y1 = ((e - kd[1, 2]) / kd[1, 1] * kc[1, 1] + kc[1, 2] for e in (y0, y1))
            box = loosen((x0, y0, x1, y1), (image.height, image.width), cfg["box_jitter"], rng)
            if box[2] - box[0] > 1 and box[3] - box[1] > 1:
                found.append((f"o{o}", box))
        public, boxes[name] = name_boxes(found, rng)
        if lost:
            dropped[name] = lost
        write_images(
            out, name, np.asarray(image, dtype=np.uint8), (depth / 1000).astype(np.float32)
        )
        records.append(
            {
                "frame_id": name,
                "t": float(STRIDE * n + number),
                "visit": n,
                "k_color": k.tolist(),
                "k_depth": seq.k_depth.tolist(),
                "world_from_camera": np.round(visit.to_room @ pose, 7).tolist(),
                "boxes": public,
            }
        )
    return {
        "records": records,
        "boxes": boxes,
        "dropped": dropped,
        "skipped": skipped,
        "median_gap_m": float(np.median(errors)) if errors else None,
    }


def _plan(job: tuple[Path, list[str], dict[str, Any], int]) -> dict[str, TrueObject]:
    raw, names, record, seed = job
    scans = {s["reference"]: s for s in record["scans"]}
    visits = [load_visit(raw / v, scans.get(v))[0] for v in names]
    frames = [len(open_sequence(raw / v / "sequence.zip").names) for v in names]
    return room_objects(visits, frames, record["ambiguity"], np.random.default_rng(seed))


def adapt(out: Path, cfg: dict[str, Any], workers: int = 4) -> list[str]:
    """Convert every room of one split. Each visit has its own seed, so workers do not matter."""
    raw, seed = Path(cfg["raw"]), int(cfg["seed"])
    meta = load_metadata(Path(cfg["metadata"]))
    rooms = json.loads(Path(cfg["rooms"]).read_text())["rooms"]
    lines = []
    with ProcessPoolExecutor(workers) as pool:
        plans = pool.map(_plan, [(raw, r["visits"], meta[r["room"]], seed) for r in rooms])
        waiting = []
        for i, (r, objects) in enumerate(zip(rooms, plans, strict=True)):
            name = f"{cfg['prefix']}_{i:02d}"
            scans = {s["reference"]: s for s in meta[r["room"]]["scans"]}
            tracked = {int(o[1:]) for o in objects}
            jobs = [
                pool.submit(
                    convert_visit, raw / v, out / "obs" / name, name, n, scans.get(v), tracked, cfg
                )
                for n, v in enumerate(r["visits"])
            ]
            waiting.append((name, objects, jobs))
        for name, objects, jobs in waiting:
            done = [j.result() for j in jobs]
            manifest = {
                "room": name,
                "tier": "3rscan",
                "clock": "frame number, no seconds",
                "color_format": "jpg",
            }
            folder = out / "obs" / name
            (folder / "manifest.json").write_text(
                json.dumps(manifest, indent=1) + "\n", newline="\n"
            )
            write_jsonl(folder / "frames.jsonl", [r for d in done for r in d["records"]])
            boxes = {k: b for d in done for k, b in d["boxes"].items()}
            dropped = {k: b for d in done for k, b in d["dropped"].items()}
            RoomTruth(name, "3rscan", 3.0, 3.0, True, objects, boxes, dropped).save(
                out / "truth" / f"{name}.json"
            )
            gaps = [round(1000 * d["median_gap_m"]) for d in done]
            lines.append(
                f"{name}: {sum(len(d['records']) for d in done)} frames in {len(done)} visits, "
                f"{sum(len(d['skipped']) for d in done)} unusable, {len(objects)} objects, "
                f"{sum(map(len, boxes.values()))} boxes, drawn mesh to depth {gaps} mm"
            )
    return lines
