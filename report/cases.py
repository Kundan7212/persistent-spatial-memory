"""The pictures of single cases in the report, and the facts told beside them.

example      three questions about a development room, asked twice: before and after the camera has
             looked again. Picked by hand, to explain the task.
inside       the same room from the inside, at the same two moments: every place, in which state it
             is, and which earlier object the kept explanations take B for.
opposite     second held-out test: questions to which our method and its version with one
             explanation both gave an answer, and the answers contradict each other. The first one
             in which ours is right and the first one in which the other is right are drawn.
failures     the most confident failure of each kind, as listed by `psm failures`.
Nothing is run on held-out rooms: their answers are the saved ones, only the frames are drawn.
Synthetic frames only. Usage: python report/cases.py
"""

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from records import load
from viewer import places

from psm.cli import read_config, settings_of
from psm.eval.evidence import RoomEvidence
from psm.eval.make_queries import label
from psm.eval.truth import load_truth
from psm.explain import STATUS, WHY
from psm.io import read_jsonl, read_room
from psm.memory.identity import FEATURES, NEVER, hypotheses, left_at, was_left
from psm.memory.system import Memory, blur
from psm.perception import Perceiver
from psm.runner import answer_one
from psm.schema import BoxRef, Question, parse_question
from psm.store import AsOfStore
from psm.systems import UNKNOWN, UNSURE

FIGURES, FACTS = Path("report/figures"), Path("runs/v3_facts")
TESTS = {"Real": Path("runs/heldout_v3_3rscan"), "Synthetic": Path("runs/heldout_v3_synthetic")}
FRAMES = Path("data/synthetic/heldout_v3/obs")
RED, BLUE, OTHER = (214, 39, 40), (30, 80, 230), (185, 185, 185)
SCALE, GAP = 2, 14

EXAMPLE = Path("configs/synthetic_dev.yaml"), Path("data/synthetic/dev"), "syn_dev_06"
A, B = BoxRef("syn_dev_06_v0_0028", "b779"), BoxRef("syn_dev_06_v1_0014", "b513")
LATER = "syn_dev_06_v1_0025"  # the first frame that shows A's place, and A, uncut again
QUESTIONS = {
    "same_object": "Same object?",
    "left_right": "Is A left or right of B now?",
    "last_seen": "Where and when was A last seen?",
}


def drawn(frame, marks, beside=3, title=True):
    """One frame, twice as large, with the asked boxes thick and named. `marks`: box -> letter.
    The more frames stand beside each other, the larger the letters and the title."""
    picture = Image.fromarray(frame.images()[0])
    picture = picture.resize([SCALE * s for s in picture.size], Image.Resampling.LANCZOS)
    side = 12 * beside
    pen, font = ImageDraw.Draw(picture), ImageFont.load_default(10 * beside)
    for box in sorted(frame.boxes, key=lambda b: b.box_id in marks):
        letter, corners = marks.get(box.box_id), [SCALE * v for v in box.xyxy]
        color = {"A": RED, "B": BLUE}.get(letter, OTHER)
        pen.rectangle(corners, outline=color, width=(2 * beside if letter else beside) // 1)
        if letter:
            x, y = min(corners[0], picture.width - side), max(corners[1] - side, 0)
            pen.rectangle([x, y, x + side, y + side], fill=color)
            pen.text((x + side / 2, y + side / 2), letter, fill="white", font=font, anchor="mm")
    if not title:
        return picture
    out = Image.new("RGB", (picture.width, picture.height + 14 * beside), "white")
    out.paste(picture, (0, 14 * beside))
    words, font = f"visit {frame.visit + 1}, t = {frame.t:.1f}", ImageFont.load_default(10 * beside)
    ImageDraw.Draw(out).text((2, beside), words, fill=(31, 41, 55), font=font)
    return out


def strip(room, refs, names, out):
    """The named frames side by side, in order of time."""
    view = AsOfStore(read_room(room)[0]).view(float("inf"))
    tiles, shown = [], sorted((view.frame(n) for n in set(names)), key=lambda f: f.t)
    for frame in shown:
        mine = {
            r.box_id: k for r, k in zip(refs, "AB", strict=False) if r.frame_id == frame.frame_id
        }
        tiles.append(drawn(frame, mine, beside=len(shown)))
    width = sum(t.width for t in tiles) + GAP * (len(tiles) - 1)
    sheet, x = Image.new("RGB", (width, tiles[0].height), "white"), 0
    for tile in tiles:
        sheet.paste(tile, (x, 0))
        x += tile.width + GAP
    save(sheet, out)


def save(picture, out):
    FIGURES.mkdir(parents=True, exist_ok=True)
    picture.save(FIGURES / out, quality=88, subsampling=0)


def example():
    config, data, room = EXAMPLE
    settings, log = settings_of(read_config(config)), read_room(data / "obs" / room)[0]
    frames = AsOfStore(log).view(float("inf"))
    truth = load_truth(data / "truth" / f"{room}.json")
    evidence, owner = RoomEvidence(truth, frames.frames), truth.boxes
    later, memory = frames.frame(LATER), Memory(settings.of("ours"), Perceiver())
    view = AsOfStore(log).view(later.t)
    asked = Question("example", room, later.t, "same_object", A, B)
    memory.answer(view, asked)
    taken = zip(later.boxes, places(memory, view, asked, later)[1], strict=True)
    marks = {b.box_id: letter for b, letter in taken if letter}  # what the method takes for A, B
    for i, (name, mine) in enumerate(
        ((A.frame_id, {A.box_id: "A"}), (B.frame_id, {B.box_id: "B"}), (LATER, marks)), 1
    ):
        save(drawn(frames.frame(name), mine, title=False), f"example_{i}.jpg")
    lines = [
        f"{room}, {config.as_posix()}. A = {A.frame_id} {A.box_id}, B = {B.frame_id} {B.box_id}"
    ]
    lines += ["", "| Question | Asked at t | Answer | Confidence | Why | Places | Can be settled |"]
    lines += ["|" + " --- |" * 7]
    sights = [
        (frames.frame(r.frame_id).t, r.frame_id, r.box_id, owner[r.frame_id][r.box_id])
        for r in (A, B)
    ]
    for t in (frames.frame(B.frame_id).t, frames.frame(LATER).t):
        for kind, words in QUESTIONS.items():
            other = None if kind == "last_seen" else B
            a = answer_one("ours", log, Question("example", room, t, kind, A, other), settings)
            true = label(evidence.at(t), kind, sights[0], sights[1] if other else None)
            value = a.value
            if isinstance(value, dict):
                x, y, _ = value["position"]
                value = f"at x = {x:.1f} m, y = {y:.1f} m, t = {value['t']:.1f}"
            right = "yes, " + str(true["truth"] if other else round(true["truth"]["t"], 1))
            settled = right if true["supported"] else f"no: {true['reason']}"
            state = ", ".join(f"{k.upper()} {STATUS[v]}" for k, v in a.location_status.items())
            why = WHY[a.reason.removeprefix(UNSURE)]
            cells = [words, f"{t:.1f}", value, f"{a.confidence:.0%}", why, state or "-", settled]
            lines.append(f"| {' | '.join(cells)} |")
    (FACTS / "example.txt").write_text("\n".join(lines) + "\n", newline="\n")
    print("\n".join(lines))


def inside():
    """What our method holds when the example is asked: for the drawing in the method section."""
    config, data, room = EXAMPLE
    settings, log = settings_of(read_config(config)), read_room(data / "obs" / room)[0]
    frames, store = AsOfStore(log).view(float("inf")), AsOfStore(log)
    truth = load_truth(data / "truth" / f"{room}.json")  # only to call things by their names
    memory, moments = Memory(settings.of("ours"), Perceiver()), []
    for name in (B.frame_id, LATER):
        now = frames.frame(name)
        memory.answer(store.view(now.t), Question("inside", room, now.t, "same_object", A, B))
        stays, of, link = memory.now.stays, memory.now.of, memory.link
        a, b = (of[(r.frame_id, r.box_id)] for r in (A, B))
        kept = hypotheses(stays, [a, b], link)
        shares = {}
        for h in kept:
            earlier = [i for i in h.group(b) if stays[i].visit < stays[b].visit]
            key = str(earlier[0]) if earlier else "new"
            shares[key] = shares.get(key, 0.0) + h.weight
        places = []
        for s in stays:
            key = next(k for k, i in of.items() if i == s.index)
            low, high = s.corners()
            pair = {}
            if s.visit < stays[b].visit:
                f = {**link.compare(s, stays[b]), "left": float(was_left(s))}
                *weights, bias = link.s.weights["moved"]
                parts = zip(weights, FEATURES["moved"], strict=True)
                pair = {n: round(w * f[n], 2) for w, n in parts} | {"bias": bias}
                pair["metres"] = round(float(np.linalg.norm(s.center - stays[b].center)), 2)
                gone = left_at(s) < stays[b].start
                pair["still"] = NEVER if gone else round(link._score("still", f), 2)
                pair["odds"] = round(link.odds(s, stays[b], left_at(s)), 2)
            places.append(
                {
                    "is": truth.objects[truth.boxes[key[0]][key[1]]].label,
                    "visit": s.visit + 1,
                    "low": [round(float(v), 3) for v in low],
                    "high": [round(float(v), 3) for v in high],
                    "blur": round(blur(s), 3),
                    "boxes": len(s.frames),
                    "look": np.round(s.color / s.color.sum(), 4).tolist(),
                    "state": "now"
                    if s.last_frame == name
                    else "empty"
                    if was_left(s)
                    else "remembered",
                    "to_b": pair,
                }
            )
        eye, ahead = now.world_from_camera[:2, 3], now.world_from_camera[:2, 2]
        half = now.images()[0].shape[1] / 2 / now.k_color[0, 0]
        moments.append(
            {
                "t": now.t,
                "eye": [round(float(v), 3) for v in eye],
                "ahead": [round(float(v), 3) for v in ahead / np.linalg.norm(ahead)],
                "half_width": round(float(half), 4),
                "a": a,
                "b": b,
                "places": places,
                "b_is": {k: round(v, 4) for k, v in sorted(shares.items(), key=lambda x: -x[1])},
                "explanations": len(kept),
                "left": round(memory._left(a, b), 6),
            }
        )
    (FACTS / "inside.json").write_text(json.dumps(moments, indent=1) + "\n", newline="\n")
    for m in moments:
        print(m["t"], m["explanations"], "explanations, B is", m["b_is"], "left", m["left"])


def opposite():
    lines = ["Both our method and its version with one explanation gave an answer.", ""]
    lines += ["| Rooms | Both answered | Opposite answers | Ours right | The other right |"]
    lines += ["|" + " --- |" * 5]
    cases = []
    for rooms, run in TESTS.items():
        asked = {q["query_id"]: q for q in read_jsonl(run / "queries.jsonl")}
        judged, said, right = load(run), {}, {}
        for name in ("ours", "single_hypothesis"):
            said[name] = {a["query_id"]: a for a in read_jsonl(run / f"predictions_{name}.jsonl")}
            right[name] = {r.query_id for r in judged[name] if r.correct}
        ours, other = said.values()
        both = [i for i in asked if UNKNOWN not in (ours[i]["value"], other[i]["value"])]
        against = [
            i
            for i in both
            if asked[i]["type"] != "last_seen" and ours[i]["value"] != other[i]["value"]
        ]
        counts = [sum(i in right[n] for i in against) for n in right]
        lines.append(f"| {rooms} | {len(both)} | {len(against)} | {counts[0]} | {counts[1]} |")
        for name, out in (
            ("ours", "opposite_ours.jpg"),
            ("single_hypothesis", "opposite_other.jpg"),
        ):
            i = next((i for i in against if i in right[name]), None)
            if i is None:
                continue
            q = parse_question(asked[i])
            cases += [
                "",
                f"First {rooms.lower()} case in which {name} is right: {i}, {q.type}, t={q.t:g}",
            ]
            for n, a in ((n, a[i]) for n, a in said.items()):
                why = f"({a['reason']}) {a['evidence']}"
                cases.append(f"  {n}: {a['value']} {a['confidence']:.2f} {why}")
            if rooms == "Synthetic":
                refs = [q.box_a, q.box_b]
                names = [r.frame_id for r in refs] + ours[i]["evidence"] + other[i]["evidence"]
                strip(FRAMES / q.room, refs, names, out)
    text = "\n".join([*lines, *cases]) + "\n"
    (TESTS["Synthetic"].with_name("heldout_v3_synthetic_extra") / "opposite.txt").write_text(
        text, newline="\n"
    )
    print(text)


def failures():
    run = TESTS["Synthetic"]
    asked = {q["query_id"]: parse_question(q) for q in read_jsonl(run / "queries.jsonl")}
    said = {a["query_id"]: a for a in read_jsonl(run / "predictions_ours.jsonl")}
    text = (run / "failures.txt").read_text()
    for heading, name in (
        ("identity swap", "swap"),
        ("stale location", "stale"),
        ("wrong answer to an unanswerable question", "unanswerable"),
        ("needless unknown", "needless"),
    ):
        i = re.search(rf"## {heading}: \d+\n(\w+):", text)[1]
        q = asked[i]
        refs = [r for r in (q.box_a, q.box_b) if r]
        names = [r.frame_id for r in refs] + said[i]["evidence"]
        strip(FRAMES / q.room, refs, names, f"failure_{name}.jpg")
        print(f"failure_{name}.jpg: {i}")


def overturned():
    """The committed clip of `psm overturn`: both asked boxes, the first visit's proof that there
    are two racks, and the frame at which the answer has changed."""
    clip = Path("data_small/overturned")
    q = parse_question(read_jsonl(clip / "queries.jsonl")[0])
    first, last = json.loads((clip / "expected.json").read_text())
    names = [q.box_a.frame_id, *first["evidence"], last["query_id"].removeprefix("at_")]
    strip(clip / "obs" / q.room, [q.box_a, q.box_b], names, "overturned.jpg")
    print(f"overturned.jpg: {first['value']}, then {last['value']}: {names}")


if __name__ == "__main__":
    example()
    inside()
    opposite()
    failures()
    overturned()
