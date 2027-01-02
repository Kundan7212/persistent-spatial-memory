"""One question as a page: its answer after every frame, the evidence, and a map from above.

The page is a single file without a server or libraries. It uses observations only, no ground
truth. A slider steps through the frames; what comes after the time of the question is marked,
and the page says whether the answer stays the same when those later frames do not exist.
Pages of 3RScan rooms contain its images, so they go to runs/explain/, which git ignores.
Usage: python report/viewer.py                               two examples from committed clips
       python report/viewer.py CONFIG DATA_DIR QUERY_ID      any question of any data folder
       python report/viewer.py showcase                      the three pages in showcase/
"""

import base64
import io
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from PIL import Image

from psm.cli import OVERTURNED, SMALL, read_config, settings_of
from psm.explain import WHY, words
from psm.io import read_jsonl, read_room
from psm.memory.identity import hypotheses, was_left
from psm.memory.system import Memory
from psm.perception import Perceiver
from psm.runner import answer_one
from psm.schema import parse_question
from psm.store import AsOfStore, ObservationLog

OUT, PAGE = Path("runs/explain"), Path(__file__).with_name("viewer.html")
ROBOT = Path("data_robot")
MOST = 150  # steps shown; longer recordings are thinned out
SOURCES = {  # by the beginning of the room's name
    "robot": "Pictures: Edith Langer, ObChange, TU Wien, CC BY 4.0",
    "syn": "A synthetic room, made by this project",
}
ASKED = {
    "same_object": "Do box A and box B show the same object?",
    "left_right": "Is A left or right of B along the room's x-axis now?",
    "last_seen": "Where and when was A last seen?",
}


def picture(frame):
    file = io.BytesIO()
    Image.fromarray(frame.images()[0]).save(file, "JPEG", quality=80)
    return base64.b64encode(file.getvalue()).decode()


def places(memory, view, question, frame):
    """Every remembered place, whose it is, and in which state. Also the boxes of the newest frame
    that belong to the asked objects. As in the answer, the last place of an object is the one that
    the explanations together find most likely, and the rest comes from the best one that has it."""
    stays, of = memory.now.stays, memory.now.of
    refs = {"A": question.box_a, "B": question.box_b}
    asked = {k: of.get((r.frame_id, r.box_id)) for k, r in refs.items() if r}
    known = [i for i in asked.values() if i is not None]
    kept = hypotheses(stays, known, memory.link) if known else []
    owner, last = {}, set()
    answered = dict(zip("AB", memory.found, strict=False))
    for letter, a in asked.items():
        if a is not None:
            place = (answered.get(letter) or memory._where(view, stays[a], kept)).stay.index
            last.add(place)
            for i in next(h.group(a) for h in kept if memory._last(h, stays[a]) == place):
                owner[i] = owner.get(i, "") + letter  # "AB" if both boxes show one object
    out = []
    for s in stays:
        low, high = s.corners()
        state = "now" if s.last_frame == frame.frame_id else "empty" if was_left(s) else "past"
        out.append(
            {
                "box": [round(float(v), 2) for v in (*low[:2], *high[:2])],
                "who": owner.get(s.index, ""),
                "last": s.index in last,
                "state": state,
                "here": s.visit == frame.visit,
                "seen": s.last_frame,
            }
        )
    boxes = {b.box_id: of.get((frame.frame_id, b.box_id)) for b in frame.boxes}
    return out, [owner.get(i, "") for i in boxes.values()]


def collect(config, data, query_id):
    """Everything the page shows, as plain values."""
    queries = [parse_question(q) for q in read_jsonl(data / "queries.jsonl")]
    question = next((q for q in queries if q.query_id == query_id), None)
    if question is None:
        raise SystemExit(f"no query {query_id} in {data}")
    log, settings = read_room(data / "obs" / question.room)[0], settings_of(config)
    store = AsOfStore(log)
    frames = store.view(float("inf")).frames
    refs = [r for r in (question.box_a, question.box_b) if r]
    start = max(i for i, f in enumerate(frames) if f.frame_id in {r.frame_id for r in refs})
    asked_at = max(i for i, f in enumerate(frames) if f.t <= question.t)
    chosen = np.linspace(start, len(frames) - 1, min(MOST, len(frames) - start)).astype(int)
    memory, steps, shown = Memory(settings.of("ours"), Perceiver()), [], set()
    for i in sorted({*chosen.tolist(), asked_at}):
        f = frames[i]
        a = memory.answer(store.view(f.t), replace(question, t=f.t))
        code = a.reason.split(": ")[-1]
        remembered, taken = places(memory, store.view(f.t), question, f)
        steps.append(
            {
                "frame": f.frame_id,
                "t": f.t,
                "visit": f.visit,
                "answer": words(a.value),
                "kind": "place" if isinstance(a.value, dict) else a.value,
                "guess": words(a.guess) if a.guess is not None else "none",
                "confidence": round(a.confidence, 3),
                "why": WHY[code],
                "evidence": list(a.evidence),
                "status": a.location_status,
                "places": remembered,
                "taken": taken,
            }
        )
        shown |= {f.frame_id, *a.evidence}
    past = ObservationLog(frames[: asked_at + 1])
    pictures = {}
    for f in (f for f in frames if f.frame_id in shown | {r.frame_id for r in refs}):
        pose = f.world_from_camera
        mark = {r.box_id: k for r, k in zip(refs, "AB", strict=False) if r.frame_id == f.frame_id}
        size = f.images()[0].shape
        pictures[f.frame_id] = {
            "t": f.t,
            "image": picture(f),
            "size": [size[1], size[0]],
            "boxes": [[*(round(v) for v in b.xyxy), mark.get(b.box_id, "")] for b in f.boxes],
            "camera": [round(float(v), 2) for v in (*pose[:2, 3], *pose[:2, 2])],
        }
    alone = answer_one("ours", past, question, settings).record()
    return {
        "id": query_id,
        "question": ASKED[question.type],
        "t": question.t,
        "asked": steps.index(next(s for s in steps if s["frame"] == frames[asked_at].frame_id)),
        "threshold": settings.of("ours").threshold,
        "unchanged": alone == answer_one("ours", log, question, settings).record(),
        "frames": len(frames),
        "later": len(frames) - len(past),
        "refs": {k: r.frame_id for k, r in zip("AB", refs, strict=False)},
        "steps": steps,
        "pictures": pictures,
        "source": next((w for k, w in SOURCES.items() if question.room.startswith(k)), "3RScan"),
    }


def write(found, out):
    text = json.dumps(found, separators=(",", ":")).replace("</", "<\\/")
    page = PAGE.read_text(encoding="utf-8")
    if page.count("/*DATA*/null") != 1:
        raise SystemExit(f"{PAGE} has no single place for the data")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page.replace("/*DATA*/null", text), encoding="utf-8", newline="\n")
    print(f"{found['id']}: {found['steps'][found['asked']]['answer']}. Open {out}")


def main(*asked):
    jobs = [
        (SMALL, "syn_dev_00_q015", "replay_seen_empty"),
        (OVERTURNED, "overturned", "replay_overturned"),
    ]
    if asked == ("showcase",):
        for data, query_id, name in [*jobs, (ROBOT, "robot_kitchen_q094", "robot_replay")]:
            found = collect(read_config(data / "config.yaml"), data, query_id)
            write(found, Path("showcase") / f"{name}.html")
    elif asked:
        config, data, query_id = asked
        write(collect(read_config(Path(config)), Path(data), query_id), OUT / f"{query_id}.html")
    else:
        for data, query_id, _ in jobs:
            found = collect(read_config(data / "config.yaml"), data, query_id)
            write(found, OUT / f"{query_id}.html")


if __name__ == "__main__":
    main(*sys.argv[1:])
