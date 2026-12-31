"""The pictures of single cases in the report, and the facts told beside them.

example      three questions about a development room, asked twice: before and after the camera has
             looked again. Picked by hand, to explain the task.
inside       the same room from the inside, at the same two moments: every place, in which state it
             is, and which earlier object the kept explanations take B for.
opposite     second held-out test: questions to which our method and its version with one
             explanation both gave an answer, and the answers contradict each other. The first one
             in which ours is right and the first one in which the other is right are drawn.
failures     the most confident failure of each kind, as listed by `psm failures`.
compared     three questions of the second held-out test with the answers of four systems, chosen by
             the rules in `chosen`, not by hand.
mug          one picture of each visit for the story of the robot's mug.
small        the small pictures inside the report's drawings: frames, one box with its depth, and
             one picture of each kind of room. The robot's pictures are from ObChange (CC BY 4.0).
Nothing is run on held-out rooms: their answers are the saved ones, only the frames are drawn.
No picture of 3RScan. Usage: python report/cases.py
"""

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from records import load
from viewer import places

from psm import perception
from psm.cli import read_config, settings_of
from psm.eval.evidence import RoomEvidence
from psm.eval.make_queries import label
from psm.eval.truth import load_truth
from psm.explain import STATUS, WHY
from psm.io import read_jsonl, read_room
from psm.memory.identity import FEATURES, NEVER, hypotheses, left_at, was_left
from psm.memory.system import UNPROVEN, Memory, blur
from psm.perception import Perceiver, detect_box
from psm.runner import answer_one
from psm.schema import BoxRef, Question, parse_question
from psm.store import AsOfStore
from psm.systems import UNKNOWN, UNSURE

FIGURES, FACTS = Path("report/figures"), Path("runs/v3_facts")
TESTS = {"Real": Path("runs/heldout_v3_3rscan"), "Synthetic": Path("runs/heldout_v3_synthetic")}
FRAMES = Path("data/synthetic/heldout_v3/obs")
RED, BLUE, OTHER = (214, 39, 40), (30, 80, 230), (185, 185, 185)
SCALE, GAP = 2, 14
LEAVE_OUT = {  # frames that show nothing more than their neighbours
    "failure_stale.jpg": ("syn_heldout_v3_00_v2_0025",),
    "failure_needless.jpg": ("syn_heldout_v3_04_v1_0000", "syn_heldout_v3_04_v1_0032"),
    "opposite_ours.jpg": ("syn_heldout_v3_01_v1_0006",),
}
KITCHEN = Path("data/robot/rooms/obs/robot_kitchen")
ROBOT = Path("runs/robot_synthetic_set")
ASKED = {"same": "robot_kitchen_q034", "side": "robot_kitchen_q040", "seen": "robot_kitchen_q110"}
TIMELINE = ("v0_0000", "v0_0024", "v0_0028", "v1_0000", "v1_0014", "v1_0025", "v1_0036", "v2_0018")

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
    """The named frames side by side, in order of time. Of more than four, those in LEAVE_OUT are
    not drawn, so that the others stay large enough to be read."""
    view = AsOfStore(read_room(room)[0]).view(float("inf"))
    names = [n for n in dict.fromkeys(names) if n not in LEAVE_OUT.get(out, ())]
    tiles, shown = [], sorted((view.frame(n) for n in names), key=lambda f: f.t)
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
        said = memory.answer(store.view(now.t), Question("inside", room, now.t, "last_seen", A))
        found = memory.found[0]
        steps = {
            "box": memory._box_sure(A),
            "share": found.sure,
            "doubt": UNPROVEN if found.rival else 1.0,
            "calibrated": said.confidence,
            "threshold": memory.s.threshold,
        }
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
                "last_seen": {k: round(v, 4) for k, v in steps.items()},
            }
        )
    (FACTS / "inside.json").write_text(json.dumps(moments, indent=1) + "\n", newline="\n")
    for m in moments:
        print(m["t"], m["explanations"], "explanations, B is", m["b_is"], "left", m["left"])


def first():
    """What the method holds in the first visit of the example, when A is boxed, and the surface
    points of that box in their own colours: for the drawings of rooms (report/scene.py)."""
    config, data, room = EXAMPLE
    settings, log = settings_of(read_config(config)), read_room(data / "obs" / room)[0]
    now, store = AsOfStore(log).view(float("inf")).frame(A.frame_id), AsOfStore(log)
    truth = load_truth(data / "truth" / f"{room}.json")  # only to call things by their names
    memory = Memory(settings.of("ours"), Perceiver())
    memory.answer(store.view(now.t), Question("first", room, now.t, "last_seen", A))
    places, of = [], memory.now.of
    for s in memory.now.stays:
        key = next(k for k, i in of.items() if i == s.index)
        low, high = s.corners()
        places.append(
            {
                "is": truth.objects[truth.boxes[key[0]][key[1]]].label,
                "low": [round(float(v), 3) for v in low],
                "high": [round(float(v), 3) for v in high],
                "state": "now" if s.last_frame == now.frame_id else "remembered",
            }
        )
    box = next(b for b in now.boxes if b.box_id == A.box_id)
    color, depth = now.images()
    perception.KEEP_POINTS, kept = 900, perception.KEEP_POINTS  # more of them, to draw a surface
    points, pose, k = detect_box(now, box, color, depth).points, now.world_from_camera, now.k_color
    perception.KEEP_POINTS = kept
    seen = (points - pose[:3, 3]) @ pose[:3, :3]
    u, v = (np.round(k[i, i] * seen[:, i] / seen[:, 2] + k[i, 2]).astype(int) for i in (0, 1))
    eye, ahead = pose[:3, 3], pose[:2, 2]
    out = {
        "eye": [round(float(v), 3) for v in eye],
        "ahead": [round(float(v), 3) for v in ahead / np.linalg.norm(ahead)],
        "half_width": round(float(color.shape[1] / 2 / k[0, 0]), 4),
        "a": of[(A.frame_id, A.box_id)],
        "places": places,
        "surface": [[round(float(c), 3) for c in p] for p in points],
        "colors": ["#" + bytes(color[y, x]).hex() for x, y in zip(u, v, strict=True)],
    }
    (FACTS / "first.json").write_text(json.dumps(out) + "\n", newline="\n")
    print(f"first.json: {len(places)} places, {len(points)} surface points")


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


def chosen(asked, said, judged):
    """Three questions by rule: {name: query id}.

    found    can be settled, ours is right and both maps answer wrongly: the one ours is surest of
    nobody   cannot be settled, ours says "unknown" and the HiPer-style map, the strongest rival in
             real rooms, answers wrongly: the one that map is surest of
    mistake  the wrong answer that ours is surest of"""
    ours = judged["ours"]
    wrong = lambda s, i: judged[s][i].answered and not judged[s][i].correct  # noqa: E731
    sure = lambda s: lambda i: said[s][i]["confidence"]  # noqa: E731
    maps = "persistence_map", "greedy_map"
    settled = [i for i in asked if ours[i].supported]
    right = [i for i in settled if ours[i].answered and ours[i].correct]
    open_ = [i for i in asked if not ours[i].supported and not ours[i].answered]
    return {
        "found": max((i for i in right if all(wrong(s, i) for s in maps)), key=sure("ours")),
        "nobody": max((i for i in open_ if wrong(maps[0], i)), key=sure(maps[0])),
        "mistake": max((i for i in asked if wrong("ours", i)), key=sure("ours")),
    }


def compared():
    """The pictures of the chosen questions, and what four systems answered."""
    run, systems = TESTS["Synthetic"], ("ours", "persistence_map", "greedy_map", "last_sighting")
    asked = {q["query_id"]: parse_question(q) for q in read_jsonl(run / "queries.jsonl")}
    said = {
        s: {a["query_id"]: a for a in read_jsonl(run / f"predictions_{s}.jsonl")} for s in systems
    }
    judged = {s: {r.query_id: r for r in found} for s, found in load(run).items()}
    words = {
        "found": ("Half hidden, seen from two sides", "yes"),
        "nobody": ("Two of a kind", "nobody can know"),
        "mistake": ("Our surest mistake: a silent swap", "no"),
    }
    alone = [
        i
        for i, r in judged["ours"].items()
        if r.supported
        and r.answered
        and r.correct
        and all(judged[s][i].answered and not judged[s][i].correct for s in systems[1:3])
    ]
    assert len(alone) == 1, "the paper says that there is only one"
    out = []
    for name, i in chosen(asked, said, judged).items():
        q, (title, truth) = asked[i], words[name]
        if q.type != "same_object":
            raise SystemExit(f"{i} is not about one object: write new words for it")
        frames = AsOfStore(read_room(FRAMES / q.room)[0]).view(float("inf"))
        shown = sorted(
            (
                (frames.frame(r.frame_id), {r.box_id: k})
                for k, r in (("A", q.box_a), ("B", q.box_b))
            ),
            key=lambda f: f[0].t,
        )
        gap = shown[1][0].t - shown[0][0].t
        same = shown[0][0].visit == shown[1][0].visit
        pictures = []
        for k, (frame, marks) in enumerate(shown):
            file = f"case_{name}_{k + 1}.jpg"
            save(drawn(frame, marks, beside=6, title=False).resize((480, 360)), file)
            when = f"{gap:.0f} s later" if k and same else f"visit {frame.visit + 1}"
            pictures.append({"file": file, "frame": frame.frame_id, "words": when})
        answers = {}
        for s in systems:
            r, a = judged[s][i], said[s][i]
            kind = "wrong" if r.answered else "none" if r.supported else "good"
            kind = "good" if r.answered and r.correct else kind
            told = f"{a['value']}, {a['confidence']:.0%}" if r.answered else "“unknown”"
            answers[s] = {"words": told, "kind": kind}
        # What the title and the truth say has to follow from the saved answers.
        assert judged["ours"][i].supported == (name != "nobody")
        assert (said["ours"][i]["value"] == "same") == (name != "nobody")
        out.append(
            {
                "question_id": i,
                "title": title,
                "question": "A and B: one object?",
                "truth": truth,
                "pictures": pictures,
                "systems": answers,
            }
        )
        print(i, title, truth, {s: a["words"] for s, a in answers.items()})
    text = json.dumps(out, indent=1, ensure_ascii=False)
    (FACTS / "cases.json").write_text(text + "\n", encoding="utf-8", newline="\n")


def mug():
    """The pictures of the robot's mug, from ObChange (CC BY 4.0)."""
    from shown import mug as steps

    kitchen = AsOfStore(read_room(KITCHEN)[0]).view(float("inf"))
    for n, step in enumerate(steps(), 1):
        tile(kitchen.frame(step["frame"]), f"mug_{n}.jpg", 420)


def overturned():
    """The committed clip of `psm overturn`: both asked boxes, the first visit's proof that there
    are two racks, and the frame at which the answer has changed."""
    clip = Path("data_small/overturned")
    q = parse_question(read_jsonl(clip / "queries.jsonl")[0])
    first, last = json.loads((clip / "expected.json").read_text())
    names = [q.box_a.frame_id, *first["evidence"], last["query_id"].removeprefix("at_")]
    strip(clip / "obs" / q.room, [q.box_a, q.box_b], names, "overturned.jpg")
    print(f"overturned.jpg: {first['value']}, then {last['value']}: {names}")


def tile(frame, out, wide=280, high=None, boxes=False):
    """One frame, small, for a drawing. `high` cuts it to that height around its middle."""
    picture = Image.fromarray(frame.images()[0])
    scale = wide / picture.width
    picture = picture.resize((wide, round(scale * picture.height)), Image.Resampling.LANCZOS)
    if boxes:
        pen = ImageDraw.Draw(picture)
        for box in frame.boxes:
            pen.rectangle([scale * v for v in box.xyxy], outline=(250, 204, 21), width=2)
    if high:
        top = (picture.height - high) // 2
        picture = picture.crop((0, top, wide, top + high))
    save(picture, out)


def cut(frame, ref, out_color, out_depth, size=(240, 190)):
    """The surroundings of one box: in colour, and as depth with the surface points kept."""
    box = next(b for b in frame.boxes if b.box_id == ref.box_id)
    color, depth = frame.images()
    found, pose, k = detect_box(frame, box, color, depth), frame.world_from_camera, frame.k_depth
    seen = (found.points - pose[:3, 3]) @ pose[:3, :3]
    x0, y0, x1, y1 = box.xyxy
    high = 1.35 * (y1 - y0)
    wide, middle = high * size[0] / size[1], ((x0 + x1) / 2, (y0 + y1) / 2)
    left, top = middle[0] - wide / 2, middle[1] - high / 2
    scale, field = size[1] / high, (left, top, left + wide, top + high)
    near, far = np.percentile(depth[depth > 0], [2, 98])
    shade = 235 - 150 * np.clip((depth - near) / (far - near), 0, 1)
    grey = np.repeat(np.where(depth > 0, shade, 60).astype(np.uint8)[:, :, None], 3, axis=2)
    for picture, out in ((color, out_color), (grey, out_depth)):
        part = Image.fromarray(picture).crop([round(v) for v in field])
        part = part.resize(size, Image.Resampling.LANCZOS)
        pen = ImageDraw.Draw(part)
        if out == out_depth:
            for x, y, z in seen:
                u, v = k[0, 0] * x / z + k[0, 2], k[1, 1] * y / z + k[1, 2]
                u, v = scale * (u - left), scale * (v - top)
                pen.ellipse([u - 3, v - 3, u + 3, v + 3], fill=(11, 92, 173))
        corners = [scale * (v - o) for v, o in zip(box.xyxy, (left, top) * 2, strict=True)]
        pen.rectangle(corners, outline=RED, width=5)
        save(part, out)


def asked(frames):
    """One real question of each type with its pictures, picked by hand to show what goes in and
    what comes out. The last picture is the one that the answer to "last seen?" names."""
    questions = {q["query_id"]: parse_question(q) for q in read_jsonl(ROBOT / "queries.jsonl")}
    said = {a["query_id"]: a for a in read_jsonl(ROBOT / "predictions_ours.jsonl")}
    for name, i in ASKED.items():
        q, shown = questions[i], []
        for letter, ref in (("A", q.box_a), ("B", q.box_b)):
            if ref:
                shown.append((frames.frame(ref.frame_id), {ref.box_id: letter}))
            else:
                shown.append((frames.frame(said[i]["value"]["frame_id"]), {}))
        for k, (frame, marks) in enumerate(shown, 1):
            whole = drawn(frame, marks, beside=4, title=False)
            save(whole.resize((400, 300), Image.Resampling.LANCZOS), f"ask_{name}_{k}.jpg")


def small():
    """The pictures inside the drawings: frames before and after the question, one box, its depth,
    and one picture of each kind of room."""
    room = EXAMPLE[1] / "obs" / EXAMPLE[2]
    log = read_room(room)[0]
    view = AsOfStore(log).view(float("inf"))
    for i, name in enumerate(TIMELINE, 1):
        tile(view.frame(f"{EXAMPLE[2]}_{name}"), f"time_{i}.jpg", 200)
    cut(view.frame(A.frame_id), A, "see_color.jpg", "see_depth.jpg")
    look = Perceiver().look(view.frame(A.frame_id)).depth
    near, far = np.percentile(look[look > 0], [2, 98])
    shade = (235 - 150 * np.clip((look - near) / (far - near), 0, 1)).astype(np.uint8)
    kept = Image.fromarray(shade).resize((240, 180), Image.Resampling.NEAREST)
    save(kept.convert("RGB"), "kept_depth.jpg")
    test = AsOfStore(read_room(FRAMES / "syn_heldout_v3_04")[0]).view(float("inf"))
    tile(test.frame("syn_heldout_v3_04_v1_0030"), "room_test.jpg", 360, 250)
    kitchen = AsOfStore(read_room(KITCHEN)[0]).view(float("inf"))
    tile(kitchen.frame("robot_kitchen_v1_0087"), "room_robot.jpg", 360, 250)
    asked(kitchen)
    print("small pictures drawn")


if __name__ == "__main__":
    example()
    inside()
    first()
    opposite()
    failures()
    overturned()
    compared()
    mug()
    small()
