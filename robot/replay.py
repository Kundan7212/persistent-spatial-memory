"""A small real clip in the repository, so that anyone can replay answers on robot pictures.

    python robot/replay.py                       answers it again, compares with the saved answers
    python robot/replay.py cut CONFIG DATA ROOM  makes the clip from the converted recording

The clip holds a few pictures of every visit, spread evenly over the robot's way, at half the size.
It shows that the program does the same everywhere. Its numbers are not results: with so few
pictures it is another test than the one in the report.
"""

import json
import shutil
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import labels
import numpy as np
import yaml
from PIL import Image

from psm.cli import read_config, run
from psm.eval.make_queries import make_queries
from psm.eval.report import write_report
from psm.eval.truth import load_truth
from psm.io import read_room, write_jsonl
from psm.store import AsOfStore

CLIP = Path("data_robot")
EACH = 12  # pictures of every visit


def spread(frames, count):
    """The frames at even steps along the way of the camera."""
    eyes = np.array([f.world_from_camera[:3, 3] for f in frames])
    way = np.concatenate([[0], np.linalg.norm(np.diff(eyes, axis=0), axis=1).cumsum()])
    goals = np.linspace(0, way[-1], count)
    return [frames[i] for i in sorted({int(abs(way - g).argmin()) for g in goals})]


def cut(config, data, room, clip, count=EACH):
    """Write the clip, its questions and the answers of every system."""
    log, manifest = read_room(data / "obs" / room)
    truth, folder = load_truth(data / "truth" / f"{room}.json"), clip / "obs" / room
    frames = AsOfStore(log).view(float("inf")).frames
    visits = sorted({f.visit for f in frames})
    kept = [f for v in visits for f in spread([f for f in frames if f.visit == v], count)]
    for sub in ("color", "depth"):
        (folder / sub).mkdir(parents=True)
    rows = []
    for f in kept:
        color, depth = f.images()
        size = color.shape[1] // 2, color.shape[0] // 2
        small = Image.fromarray(color).resize(size, Image.Resampling.BOX)
        small.save(folder / "color" / f"{f.frame_id}.jpg", quality=88)
        depth = np.round(1000 * depth[::2, ::2]).astype(np.uint16)
        Image.fromarray(depth).save(folder / "depth" / f"{f.frame_id}.png", optimize=True)
        boxes = [{"box_id": b.box_id, "xyxy": [round(v / 2, 2) for v in b.xyxy]} for b in f.boxes]
        pose = np.round(f.world_from_camera, 7).tolist()
        rows.append(
            {
                "frame_id": f.frame_id,
                "t": f.t,
                "visit": f.visit,
                "world_from_camera": pose,
                "boxes": boxes,
            }
        )
    write_jsonl(folder / "frames.jsonl", rows)
    # A pixel of the small picture covers two by two; of the depth every second value is kept.
    half = np.diag([0.5, 0.5, 1])
    k_color = half @ kept[0].k_color - [[0, 0, 0.25], [0, 0, 0.25], [0, 0, 0]]
    manifest |= {"k_color": k_color.tolist(), "k_depth": (half @ kept[0].k_depth).tolist()}
    manifest["source"] = f"{manifest.get('source', 'synthetic')}, few pictures at half the size"
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", newline="\n")
    names = {f.frame_id for f in kept}
    only = {
        part: {n: v for n, v in getattr(truth, part).items() if n in names}
        for part in ("boxes", "dropped")
    }
    replace(truth, **only).save(clip / "truth" / f"{room}.json")
    (clip / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), newline="\n")
    make_queries(clip, config["queries"]["per_type_per_room"], config["queries"]["seed"], 1)
    exact = data / "exact" / f"{room}.json"
    if exact.exists():  # a recording of the robot: its labels have a finer rule (D52, rule 18)
        (clip / "exact").mkdir()
        shutil.copyfile(exact, clip / "exact" / exact.name)
        labels.main(clip)
        shutil.rmtree(clip / "exact")
        (clip / "truth" / "labels_10cm.jsonl").unlink()
    answer(clip, clip / "expected")


def answer(clip, out):
    config = read_config(clip / "config.yaml")
    run(config, clip, out, workers=1)
    write_report(clip, out, config["scoring"])


def check(clip):
    """Answer everything again and compare every line with the saved answers and table."""
    saved = clip / "expected"
    with tempfile.TemporaryDirectory() as folder:
        answer(clip, Path(folder))
        files = sorted(p.name for p in saved.iterdir() if p.suffix in (".jsonl", ".md"))
        for name in files:
            if (Path(folder) / name).read_text() != (saved / name).read_text():
                raise SystemExit(f"FAILED: {name} differs from {saved / name}")
    print(f"{len(files)} files are equal: every answer and the table, on real robot pictures")


def main(*words):
    if not words:
        return check(CLIP)
    if len(words) != 4 or words[0] != "cut":
        raise SystemExit(__doc__)
    if CLIP.exists():
        shutil.rmtree(CLIP)
    return cut(read_config(Path(words[1])), Path(words[2]), words[3], CLIP)


if __name__ == "__main__":
    main(*sys.argv[1:])
