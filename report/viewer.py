"""One question as a page: its answer after every frame, the evidence, and a map from above.

The page is a single file without a server or libraries. It uses observations only, no ground
truth. A slider steps through the frames; what comes after the time of the question is marked,
and the page says whether the answer stays the same when those later frames do not exist.
Pages of 3RScan rooms contain its images, so they go to runs/explain/, which git ignores.
Usage: python report/viewer.py                               two examples from committed clips
       python report/viewer.py CONFIG DATA_DIR QUERY_ID      any question of any data folder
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
from psm.io import read_jsonl, read_room
from psm.memory.identity import hypotheses, was_left
from psm.memory.system import Memory
from psm.perception import Perceiver
from psm.runner import answer_one
from psm.schema import parse_question
from psm.store import AsOfStore, ObservationLog

OUT, PAGE = Path("runs/explain"), Path(__file__).with_name("viewer.html")
MOST = 150  # steps shown; longer recordings are thinned out
ASKED = {
    "same_object": "Do box A and box B show the same object?",
    "left_right": "Is A left or right of B along the room's x-axis now?",
    "last_seen": "Where and when was A last seen?",
}
WHY = {
    "box_not_placed": "a box could not be placed, because it has no usable depth",
    "same_stay": "both boxes lie on one surface that stayed in place",
    "linked_stays": "most explanations say that the two sightings are one object",
    "could_have_moved": "nothing proves that it is not the same object, moved",
    "not_linked": "no explanation joins the two sightings",
    "seen_together": "both were boxed in one frame, so they are two objects",
    "two_places_in_one_visit": "they stood in two places in one still visit",
    "looks_different": "their size or colour differ too much",
    "last_stay": "this is the last place where it was seen",
    "later_lookalike": "something seen later could be the same object",
    "both_boxes_on_one_object": "both boxes seem to show one object",
    "current_places": "both places are known",
    "place_seen_empty": "a remembered place has been seen empty",
    "not_rechecked_this_visit": "a place has not been looked at again in this visit",
}


def picture(frame):
    file = io.BytesIO()
    Image.fromarray(frame.images()[0]).save(file, "JPEG", quality=80)
    return base64.b64encode(file.getvalue()).decode()


def words(answer):
    value = answer.value
    if isinstance(value, dict):
        x, y, z = value["position"]
        return f"at ({x:.2f}, {y:.2f}, {z:.2f}) m, t={value['t']:g}"
    return value


def places(memory, question, frame):
    """Every remembered place, whose it is by the best explanation, and in which state. Also the
    boxes of the newest frame that belong to the asked objects by the same explanation."""
    stays, of = memory.book.stays, memory.book.of
    refs = {"A": question.box_a, "B": question.box_b}
    asked = {k: of.get((r.frame_id, r.box_id)) for k, r in refs.items() if r}
    known = [i for i in asked.values() if i is not None]
    best = hypotheses(stays, known, memory.linker)[0] if known else None
    owner = {i: k for k, a in asked.items() if a is not None for i in best.group(a)}
    if len(set(owner.values())) < len(known):
        owner = dict.fromkeys(owner, "AB")  # one object, so both letters belong to it
    last = {k: max((stays[i].end, i) for i in owner if owner[i] == k)[1] for k in owner.values()}
    out = []
    for s in stays:
        low, high = s.corners()
        state = "now" if s.last_frame == frame.frame_id else "empty" if was_left(s) else "past"
        out.append(
            {
                "box": [round(float(v), 2) for v in (*low[:2], *high[:2])],
                "who": owner.get(s.index, ""),
                "last": last.get(owner.get(s.index)) == s.index,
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
        remembered, taken = places(memory, question, f)
        steps.append(
            {
                "frame": f.frame_id,
                "t": f.t,
                "visit": f.visit,
                "answer": words(a),
                "kind": "place" if isinstance(a.value, dict) else a.value,
                "guess": words(replace(a, value=a.guess)) if a.guess is not None else "none",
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
    }


def write(found, out):
    text = json.dumps(found, separators=(",", ":")).replace("</", "<\\/")
    page = PAGE.read_text(encoding="utf-8")
    if page.count("/*DATA*/null") != 1:
        raise SystemExit(f"{PAGE} has no single place for the data")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page.replace("/*DATA*/null", text), encoding="utf-8", newline="\n")
    print(f"{found['id']}: {found['steps'][found['asked']]['answer']}. Open {out}")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        jobs = [(SMALL, "syn_dev_00_q015"), (OVERTURNED, "overturned")]
        jobs = [(read_config(d / "config.yaml"), d, q) for d, q in jobs]
    else:
        jobs = [(read_config(Path(sys.argv[1])), Path(sys.argv[2]), sys.argv[3])]
    for config, data, query_id in jobs:
        write(collect(config, data, query_id), OUT / f"{query_id}.html")
