"""3RScan visits -> object point clouds for Living Scenes, plus what the later visit saw.

Follows the author's gen_pc_scan.py (linked in issue 2 of their repository): back-project every
depth frame, keep every 15th point, and label each point from the nearest mesh surface.
Differences from it: Python instead of their C++ tool, and the nearest mesh *vertex* instead of
the nearest triangle. So our numbers need not equal the paper's even on the same rooms.

Also records, for every object of the first visit and every later visit, what the depth camera
saw at the object's old place: empty, occupied, unclear, or never looked at.

Usage: python prepare.py SPLIT_JSON RAW_DIR METADATA_JSON CATEGORY_LIST OUTPUT_DIR
Run in the project environment.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from psm.eval.evidence import EMPTY_FRAMES, PAST_MARGIN, seen_past
from psm.schema import Frame
from psm.threerscan import (
    column_major,
    load_metadata,
    move,
    object_labels,
    open_sequence,
    read_mesh,
)

KEEP_EVERY = 15  # as in the author's script


def read_visit(folder, record):
    to_ref = np.eye(4) if record is None else column_major(record["transform"])
    mesh, seq = (
        read_mesh(folder / "labels.instances.annotated.v2.ply"),
        open_sequence(folder / "sequence.zip"),
    )
    points, frames = [], []
    for name in seq.names:
        pose, depth = seq.pose(name), seq.depth(name) / 1000.0
        if not np.isfinite(pose).all() or not (depth > 0).any():
            continue
        v, u = np.nonzero(depth)
        z, k = depth[v, u], seq.k_depth
        camera = np.stack([(u - k[0, 2]) / k[0, 0] * z, (v - k[1, 2]) / k[1, 1] * z, z], axis=1)
        points.append(move(pose, camera[::KEEP_EVERY]))
        frames.append((pose, depth.astype(np.float32)))
    points = np.concatenate(points)
    owner = mesh.owner[cKDTree(mesh.xyz).query(points, workers=1)[1]]
    return move(to_ref, points), owner, frames, to_ref, seq.k_depth, mesh


def old_place(points, frames, to_ref, k):
    """What did this visit's depth camera see where these points used to be?"""
    empty = there = looked = 0
    for pose, depth in frames:
        world = to_ref @ pose
        frame = Frame("f", 0.0, 0, k, k, world, (), lambda: (None, None))
        c = (points - world[:3, 3]) @ world[:3, :3]
        z = np.where(c[:, 2] > 0.2, c[:, 2], np.nan)
        u, v = k[0, 0] * c[:, 0] / z + k[0, 2], k[1, 1] * c[:, 1] / z + k[1, 2]
        h, w = depth.shape
        with np.errstate(invalid="ignore"):
            inside = (u > -0.5) & (u < w - 0.5) & (v > -0.5) & (v < h - 0.5)
        if inside.mean() < 0.6:
            continue
        seen = depth[np.round(v[inside]).astype(int), np.round(u[inside]).astype(int)]
        valid = seen > 0
        if valid.mean() < 0.5:
            continue
        looked += 1
        empty += bool(seen_past(frame, depth, [points])[0])
        there += np.mean(abs(seen[valid] - z[inside][valid]) < PAST_MARGIN) > 0.5
    if empty >= EMPTY_FRAMES:
        return "empty"
    if there >= EMPTY_FRAMES:
        return "occupied"
    return "unclear" if looked >= EMPTY_FRAMES else "never looked at"


def one_room(job):
    room, raw, record, categories, out = job
    scans = {s["reference"]: s for s in record["scans"]}
    rng, home, places = np.random.default_rng(0), {}, []
    for n, visit in enumerate(room["visits"]):
        labels = object_labels(raw / visit)
        points, owner, frames, to_ref, k, mesh = read_visit(raw / visit, scans.get(visit))
        wanted = [o for o, g in labels.items() if g["label"] in categories]
        clouds = {f"o{o}": points[owner == o].astype(np.float32) for o in wanted}
        np.savez(out / f"{visit}.npz", **clouds)
        if n == 0:
            for o in wanted:
                surface = mesh.xyz[mesh.owner == o]
                if len(surface):
                    home[o] = surface[rng.choice(len(surface), min(200, len(surface)), False)]
            continue
        for o, surface in home.items():
            places.append(
                {
                    "room": room["room"],
                    "visit": visit,
                    "object": o,
                    "in_scan": o in labels and bool((mesh.owner == o).any()),
                    "listed_removed": o in scans[visit]["removed"],
                    "old_place": old_place(surface, frames, to_ref, k),
                }
            )
    return places


def main():
    split, raw, meta, categories, out = sys.argv[1:6]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    names = {line.strip() for line in Path(categories).read_text().splitlines() if line.strip()}
    meta = load_metadata(Path(meta))
    rooms = json.loads(Path(split).read_text())["rooms"]
    ready = [
        r for r in rooms if all((Path(raw) / v / "sequence.zip").exists() for v in r["visits"])
    ]
    jobs = [(r, Path(raw), meta[r["room"]], names, out) for r in ready]
    with ProcessPoolExecutor(3) as pool:
        places = [p for found in pool.map(one_room, jobs) for p in found]
    (out / "places.json").write_text(json.dumps(places) + "\n", newline="\n")
    (out / "rooms.json").write_text(json.dumps(ready) + "\n", newline="\n")
    print(f"{len(ready)} of {len(rooms)} rooms prepared, {len(places)} object-visit pairs")


if __name__ == "__main__":
    main()
