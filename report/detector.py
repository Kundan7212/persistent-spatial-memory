"""What happens when the boxes come from a real detector? Development rooms, nothing fitted again.

Everywhere else real boxes come from 3RScan's labels, with noise. Here all systems get the boxes of
an open-vocabulary detector (report/detector_boxes.py) and, as in the assignment, the box each
question asks about. Compared with the usual boxes on the same frames: every fourth one, and those
the questions need. Frozen settings, which were fitted with the usual boxes on these same rooms.

Truth is used only to score. A detector box counts as a sighting of an object if it overlaps that
object's true box by half; "can the frames settle it?" is worked out again for what was boxed.

"single" was added after the first result (D43): the detector boxes many things twice, whole and in
part. Here the surer of two boxes stays if they share more than 0.6 of the smaller one, and not only
if they share 0.6 of both together. Asked boxes count as the surest.
Usage: python report/detector.py frames FRAMES.txt           which images the detector must read
       python report/detector.py build DETECTED.jsonl        makes data/3rscan/*_boxes
       python report/detector.py names DETECTED.jsonl        "single" with the detector's names
       python report/detector.py table > FILE                after `psm run` on all
All steps after the detector itself: bash report/detector_run.sh DETECTED.jsonl
"""

import json
import os
import re
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from psm import threerscan
from psm.cli import read_config
from psm.degrade import name_boxes
from psm.eval.evidence import RoomEvidence
from psm.eval.make_queries import label
from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room, write_jsonl
from psm.store import AsOfStore
from psm.threerscan import open_sequence

EVERY, HALF = 4, 0.5
SAME = 0.6  # as in report/detector_boxes.py
CONFIG, DATA = Path("configs/3rscan_dev.yaml"), Path("data/3rscan/dev")
MADE = {k: Path(f"data/3rscan/{k}_boxes") for k in ("usual", "detector", "single")}
RUNS = Path("runs/v3_detector_3rscan")
KINDS = ("same_object", "left_right", "last_seen")


def rooms():
    config = read_config(CONFIG)["data"]
    listed = json.loads(Path(config["rooms"]).read_text())["rooms"]
    return {f"{config['prefix']}_{i:02d}": r for i, r in enumerate(listed)}, config


def chosen(room, records, questions):
    """Every fourth frame of a visit, and the frames a question names or is asked at."""
    own = [q for q in questions if q["room"] == room]
    need = {b["frame_id"] for q in own for b in (q["box_a"], q["box_b"]) if b}
    times = {q["t"] for q in own}
    seen, out = {}, []
    for r in records:
        n = seen[r["visit"]] = seen.get(r["visit"], -1) + 1
        if n % EVERY == 0 or r["frame_id"] in need or r["t"] in times:
            out.append(r)
    return out


def frames(out):
    questions, (names, config), lines = read_jsonl(DATA / "queries.jsonl"), rooms(), []
    for room, r in names.items():
        for f in chosen(room, read_jsonl(DATA / "obs" / room / "frames.jsonl"), questions):
            archive = Path(config["raw"]) / r["visits"][f["visit"]] / "sequence.zip"
            member = f"frame-{int(f['frame_id'].rsplit('_', 1)[1]):06d}.color.jpg"
            lines.append(f"{f['frame_id']}\t{archive.as_posix()}\t{member}\t480\t270\n")
    out.write_text("".join(lines), newline="\n")
    print(f"{len(lines)} frames")


def every_true_box(job):
    """The boxes of some frames of a visit before noise and misses: {frame: [(object, box)]}."""
    folder, room, n, record, tracked, config, wanted = job
    opened = open_sequence(folder / "sequence.zip")
    opened.names = [x for x in opened.names if f"{room}_v{n}_{int(x.split('-')[1]):04d}" in wanted]
    threerscan.open_sequence = lambda _: opened
    threerscan.write_images = lambda *_: None  # only the boxes are wanted
    exact = config | {"miss_rate": 0.0, "box_jitter": 0.0}
    done = threerscan.convert_visit(folder, Path(), room, n, record, tracked, exact)
    return {
        r["frame_id"]: [(done["boxes"][r["frame_id"]][b["box_id"]], b["xyxy"]) for b in r["boxes"]]
        for r in done["records"]
    }


def overlaps(a, b):
    a, b = np.array(a).reshape(-1, 1, 4), np.array(b).reshape(1, -1, 4)
    low, high = np.maximum(a[..., :2], b[..., :2]), np.minimum(a[..., 2:], b[..., 2:])
    both = np.clip(high - low, 0, None).prod(-1)
    area = [(x[..., 2:] - x[..., :2]).prod(-1) for x in (a, b)]
    return both / (area[0] + area[1] - both + 1e-9)


def nested(boxes):
    """How many boxes lie to 80% or more inside another box of the same frame."""
    x = np.array(boxes, dtype=float).reshape(-1, 4)
    low, high = (
        np.maximum(x[:, None, :2], x[None, :, :2]),
        np.minimum(x[:, None, 2:], x[None, :, 2:]),
    )
    share = np.clip(high - low, 0, None).prod(-1) / ((x[:, 2:] - x[:, :2]).prod(1)[:, None] + 1e-9)
    np.fill_diagonal(share, 0)
    return int((share >= 0.8).any(1).sum())


def one_per_thing(boxes, own):
    """`boxes` come surest first. Drops one that shares too much with an asked or a surer box."""
    kept = []
    for b in boxes:
        x = np.array([*own, *kept]).reshape(-1, 4)
        low, high = np.maximum(x[:, :2], b[:2]), np.minimum(x[:, 2:], b[2:])
        both = np.clip(high - low, 0, None).prod(1)
        area = np.minimum((x[:, 2:] - x[:, :2]).prod(1), (b[2] - b[0]) * (b[3] - b[1]))
        if not (both > SAME * area).any():
            kept.append(b)
    return kept


def matched(boxes, true):
    """Which object each box shows, one to one, best overlap first. None: no tracked object."""
    out = [None] * len(boxes)
    if boxes and true:
        o = overlaps(boxes, [b for _, b in true])
        while o.max() >= HALF:
            i, j = np.unravel_index(o.argmax(), o.shape)
            out[i] = true[j][0]
            o[i], o[:, j] = -1, -1
    return out


def build_room(job):
    room, detected, true, questions = job
    source, truth = DATA / "obs" / room, load_truth(DATA / "truth" / f"{room}.json")
    kept, count = chosen(room, read_jsonl(source / "frames.jsonl"), questions), {}
    asked = {}
    for q in questions:
        for b in (q["box_a"], q["box_b"]):
            if b:
                asked.setdefault(b["frame_id"], set()).add(b["box_id"])
    lines = []
    for kind, folder in MADE.items():
        rng, records, owners = np.random.default_rng([4, *room.encode()]), [], {}
        count[kind] = np.zeros(7, int)
        for r in kept:
            name = r["frame_id"]
            public, key = r["boxes"], truth.boxes[name]
            if kind != "usual":
                own = [b for b in public if b["box_id"] in asked.get(name, ())]
                given = found = detected[name]
                if kind == "single":
                    given = found = one_per_thing(given, [b["xyxy"] for b in own])
                if own and found:
                    clear = overlaps(found, [b["xyxy"] for b in own]).max(1) < HALF
                    found = [b for b, c in zip(found, clear, strict=True) if c]
                shown = matched(given, true[name])
                count[kind] += (1, len(given), sum(x is not None for x in shown), 0, 0, 0, 0)
                inside = nested(given), nested([b for _, b in true[name]])
                count[kind] += (0, 0, 0, len(true[name]), len(own), *inside)
                owner = dict(zip(map(tuple, given), shown, strict=True))
                public, extra = name_boxes([(str(owner[tuple(b)]), b) for b in found], rng)
                taken = {b["box_id"] for b in own}
                for b in public:  # asked boxes keep their name, so no other may have it
                    while b["box_id"] in taken:
                        old, b["box_id"] = b["box_id"], f"b{rng.integers(1000, 10000)}"
                        extra[b["box_id"]] = extra.pop(old)
                    taken.add(b["box_id"])
                held = {truth.boxes[name][b["box_id"]] for b in own}
                key = {b["box_id"]: truth.boxes[name][b["box_id"]] for b in own}
                key |= {k: v for k, v in extra.items() if v != "None" and v not in held}
                public = [*public, *own]
            records.append(r | {"boxes": public})
            owners[name] = key
        target = folder / "obs" / room
        for sub, ending in (("color", "jpg"), ("depth", "png")):
            (target / sub).mkdir(parents=True, exist_ok=True)
            for r in kept:
                file = target / sub / f"{r['frame_id']}.{ending}"
                if not file.exists():
                    os.link(source / sub / file.name, file)
        (target / "manifest.json").write_bytes((source / "manifest.json").read_bytes())
        write_jsonl(target / "frames.jsonl", records)
        truth.boxes, usual = owners, truth.boxes
        truth.save(folder / "truth" / f"{room}.json")
        evidence = RoomEvidence(truth, AsOfStore(read_room(target)[0]).view(float("inf")).frames)
        at = {r["frame_id"]: r["t"] for r in kept}
        for q in questions:
            sight = [
                b
                and (
                    at[b["frame_id"]],
                    b["frame_id"],
                    b["box_id"],
                    owners[b["frame_id"]][b["box_id"]],
                )
                for b in (q["box_a"], q["box_b"])
            ]
            lines.append(
                (kind, {"query_id": q["query_id"], **label(evidence.at(q["t"]), q["type"], *sight)})
            )
        truth.boxes = usual
    return lines, count


def build(detected):
    found = {
        x["frame_id"]: [b[:4] for b in sorted(x["boxes"], key=lambda b: -b[4])]
        for x in read_jsonl(detected)
    }
    (names, config), questions = rooms(), read_jsonl(DATA / "queries.jsonl")
    meta = threerscan.load_metadata(Path(config["metadata"]))
    with ProcessPoolExecutor(5) as pool:
        waiting = {}
        for room, r in names.items():
            scans = {s["reference"]: s for s in meta[r["room"]]["scans"]}
            tracked = {int(o[1:]) for o in load_truth(DATA / "truth" / f"{room}.json").objects}
            waiting[room] = [
                pool.submit(
                    every_true_box,
                    (Path(config["raw"]) / v, room, n, scans.get(v), tracked, config, set(found)),
                )
                for n, v in enumerate(r["visits"])
            ]
        jobs = []
        for room, parts in waiting.items():
            true = {k: b for p in parts for k, b in p.result().items()}
            jobs.append((room, found, true, [q for q in questions if q["room"] == room]))
        done = list(pool.map(build_room, jobs))
    for kind, folder in MADE.items():
        write_jsonl(folder / "queries.jsonl", questions)
        labels = [x for lines, _ in done for k, x in lines if k == kind]
        write_jsonl(folder / "truth" / "labels.jsonl", labels)
    RUNS.mkdir(parents=True, exist_ok=True)
    what = ("frames", "boxes", "on_a_tracked_object", "visible_tracked_objects", "asked_boxes")
    what += ("inside_another", "tracked_inside_another")
    facts = {
        kind: dict(zip(what, sum(c[kind] for _, c in done).tolist(), strict=True))
        for kind in MADE
        if kind != "usual"
    }
    (RUNS / "boxes.json").write_text(json.dumps(facts, indent=1) + "\n", newline="\n")
    print(facts)


def add_names(detected):
    """The boxes of "single" again, each with the name the detector gave it. An asked box gets the
    name of the detector's box that overlaps it best, if by half; the question itself gives none."""
    words = re.search(r'THINGS = """(.*?)"""', Path("report/detector_boxes.py").read_text(), re.S)
    words = [" ".join(x.split()) for x in words[1].split(",")]
    found = {x["frame_id"]: x["boxes"] for x in read_jsonl(detected)}
    source, target = MADE["single"], MADE["single"].with_name("named_boxes")
    for folder in sorted((source / "obs").iterdir()):
        own = target / "obs" / folder.name
        for sub in ("color", "depth"):
            (own / sub).mkdir(parents=True, exist_ok=True)
            for file in (folder / sub).iterdir():
                if not (own / sub / file.name).exists():
                    os.link(file, own / sub / file.name)
        (own / "manifest.json").write_bytes((folder / "manifest.json").read_bytes())
        records = read_jsonl(folder / "frames.jsonl")
        for r in records:
            given = found[r["frame_id"]]
            if given and r["boxes"]:
                o = overlaps([b["xyxy"] for b in r["boxes"]], [b[:4] for b in given])
                for b, row in zip(r["boxes"], o, strict=True):
                    if row.max() >= HALF:
                        b["name"] = words[int(given[row.argmax()][5])]
        write_jsonl(own / "frames.jsonl", records)
    shutil.copytree(source / "truth", target / "truth", dirs_exist_ok=True)
    shutil.copyfile(source / "queries.jsonl", target / "queries.jsonl")


def table():
    scoring, facts = read_config(CONFIG)["scoring"], json.loads((RUNS / "boxes.json").read_text())
    print("12 development rooms, 720 questions, frozen settings.\n")
    print("| Boxes | Frames | Boxes per frame | Visible objects found | Lie inside another box |")
    print("| --- | --- | --- | --- | --- |")
    for kind, f in facts.items():
        share = f["on_a_tracked_object"] / f["visible_tracked_objects"]
        inside = f["inside_another"] / f["boxes"]
        print(f"| {kind} | {f['frames']} | {f['boxes'] / f['frames']:.1f} | ", end="")
        print(f"{100 * share:.1f}% | {100 * inside:.1f}% |")
    f = facts["detector"]
    inside = f["tracked_inside_another"] / f["visible_tracked_objects"]
    print(f"| true boxes of tracked objects | {f['frames']} | ", end="")
    print(f"{f['visible_tracked_objects'] / f['frames']:.1f} | 100.0% | {100 * inside:.1f}% |\n")
    head = ["Boxes", "System", "Answered", "Right", "At 80%", "Correct 'unknown'", "AURC"]
    print("| " + " | ".join([*head, *(f"{k} at 80%" for k in KINDS)]) + " |")
    print("| --- " * 10 + "|")
    judged = {k: judge_run(folder, RUNS / k, scoring) for k, folder in MADE.items()}
    for kind, systems in judged.items():
        for name, rows in systems.items():
            parts = [
                metrics([r for r in rows if r.type == k])
                for k in ("same_object", "left_right", "last_seen")
            ]
            m = metrics(rows)
            values = [
                m["coverage"],
                m["selective_accuracy"],
                m["accuracy_at_80"],
                m["correct_abstention"],
            ]
            cells = ["-" if v is None else f"{100 * v:.1f}%" for v in values] + [f"{m['aurc']:.3f}"]
            cells += [
                "-" if (v := p["accuracy_at_80"]) is None else f"{100 * v:.1f}%" for p in parts
            ]
            print(f"| {kind} | {name} | " + " | ".join(cells) + " |")
    print(
        "\nBest guesses of ours for the 240 'same object?' questions, given as an answer or not.\n"
    )
    print("| Boxes | One object, called two | because boxed in one frame | Two, called one |")
    print("| --- | --- | --- | --- |")
    for kind, systems in judged.items():
        saved = {a["query_id"]: a for a in read_jsonl(RUNS / kind / "predictions_ours.jsonl")}
        wrong = [saved[r.query_id] for r in systems["ours"] if r.type == KINDS[0] and not r.correct]
        apart = [a for a in wrong if a["guess"] == "different"]
        beside = sum("seen_together" in a["reason"] for a in apart)
        joined = sum(a["guess"] == "same" for a in wrong)
        print(f"| {kind} | {len(apart)} | {beside} | {joined} |")


if __name__ == "__main__":
    if sys.argv[1] == "table":
        table()
    else:
        {"frames": frames, "build": build, "names": add_names}[sys.argv[1]](Path(sys.argv[2]))
