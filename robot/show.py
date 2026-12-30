"""A real robot in a real kitchen: what the memory answers while the pictures come in.

    python robot/show.py CONFIG DATA ROOM THING OUT

THING is an object of the data set, such as 025_mug. Its first box is asked about ("where was it
last seen?") after every later picture, from the pictures up to then and with the frozen settings.
The clip shows the camera picture, the answer with its evidence, and the counter from above, which
is put together from the robot's own pictures. Names of things are the data set's: the method sees
boxes only, and gives numbers. Whether an answer is right is judged as in the evaluation, and shown.
Writes OUT.json (every answer), OUT.jpg (the whole story in one picture), OUT_frames.jpg (pictures
in order of time), OUT_above.jpg (the counter after every visit), OUT.mp4 and OUT.webp (shorter).
"""

import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import numpy as np
import video
from PIL import Image, ImageDraw, ImageFont

from psm.cli import read_config, settings_of
from psm.eval.evidence import RoomEvidence
from psm.eval.make_queries import label
from psm.eval.report import true_box
from psm.eval.score import judge
from psm.eval.truth import load_truth
from psm.explain import WHY
from psm.io import read_room
from psm.memory.identity import hypotheses, was_left
from psm.memory.system import Memory
from psm.perception import Perceiver
from psm.schema import BoxRef, Question
from psm.store import AsOfStore
from psm.systems import UNSURE

W, H, FINE = 1280, 800, 2  # drawn twice as large, then made smaller
INK, SOFT, FAINT, RED = (31, 41, 55), (107, 114, 128), (229, 231, 235), (214, 39, 40)
STATES = {  # what an answer can say about the place, its colour and its words
    "observed_now": ((22, 128, 90), "in view now"),
    "remembered": ((30, 80, 200), "remembered, not in view"),
    "refuted": ((190, 110, 0), "seen empty since"),
    "unknown": ((150, 156, 166), "says “unknown”"),
}
HUES = (  # one per object, in the order of their first sighting
    (30, 110, 190), (230, 130, 20), (20, 140, 110), (150, 80, 180), (170, 140, 0),
    (0, 150, 180), (200, 80, 140), (110, 120, 40), (90, 90, 200), (140, 90, 60),
)  # fmt: skip
PLAIN = (120, 126, 138)
CAMERA, MAP = (24, 64, 480, 360), (24, 440, 1232, 300)  # left, top, width, height
STRIDE = 3  # every third picture is laid into the view from above
LOW, HIGH = 0.6, 1.35  # metres above the floor that the view from above shows


# -- what the memory says after every picture ----------------------------------------------------


def numbered(stays, linker, known):
    """Object number of every place, from the best explanation of all places together."""
    if not stays:
        return {}
    best = hypotheses(stays, [s.index for s in stays], linker)[0]
    out = {}
    for group in best.groups:
        number = known.setdefault(min(group), len(known) + 1)
        out |= dict.fromkeys(group, number)
    return out


def whole(box, frame):
    """The size of a box, or little if the edge of the picture cuts it."""
    wide, high = 2 * frame.k_color[0, 2], 2 * frame.k_color[1, 2]
    size = (box[2] - box[0]) * (box[3] - box[1])
    cut = min(box[0], box[1], wide - box[2], high - box[3]) < 8
    return size / 100 if cut else size


def story(config, data, room, thing):
    """One entry per picture from the first sighting on. Only `right` and `still` use the truth."""
    log, _ = read_room(data / "obs" / room)
    truth, store = load_truth(data / "truth" / f"{room}.json"), AsOfStore(log)
    frames = store.view(float("inf")).frames
    evidence = RoomEvidence(truth, frames)
    first = next(f for f in frames if thing in truth.boxes[f.frame_id].values())
    box = next(b for b, o in truth.boxes[first.frame_id].items() if o == thing)
    question = Question("shown", room, first.t, "last_seen", BoxRef(first.frame_id, box))
    memory, known, out = Memory(settings_of(config).of("ours"), Perceiver()), {}, []
    sized = {(f.frame_id, b.box_id): (whole(b.xyxy, f), b.xyxy) for f in frames for b in f.boxes}
    for f in frames:
        if f.t < first.t:
            continue
        view = store.view(f.t)
        a = memory.answer(view, replace(question, t=f.t))
        found, as_of = memory.found[0], evidence.at(f.t)
        verdict = label(as_of, "last_seen", (first.t, first.frame_id, box, thing), None)
        asked = {"query_id": "shown", "room": room, "type": "last_seen"}
        asked["box_a"] = {"frame_id": first.frame_id, "box_id": box}
        verdict["box"] = true_box(truth, asked, verdict)
        row = judge(
            asked,
            verdict,
            {"value": a.value, "guess": a.guess, "confidence": a.confidence},
            config["scoring"],
            truth.time_tolerance,
        )
        stays, of = memory.now.stays, memory.now.of
        number = numbered(stays, memory.link, known)
        kept = hypotheses(stays, [of[(first.frame_id, box)]], memory.link)
        start = stays[of[(first.frame_id, box)]]
        path = next(
            h.group(start.index) for h in kept if memory._last(h, start) == found.stay.index
        )
        last = {}
        for s in stays:  # where each object was last
            if s.index not in path:
                last[number[s.index]] = s
        out.append(
            {
                "frame": f.frame_id,
                "t": f.t,
                "visit": f.visit,
                "says": a.value != "unknown",
                "confidence": a.confidence,
                "why": WHY[a.reason.removeprefix(UNSURE)],
                "state": found.status,
                "right": row.correct,
                "seen": [found.stay.last_frame, found.stay.end],
                "at": [round(float(v), 3) for v in found.stay.center],
                "path": [[stays[i].visit, *map(float, stays[i].center[:2])] for i in path],
                "others": [
                    [n, *map(float, s.center[:2]), s.last_frame == f.frame_id, was_left(s)]
                    for n, s in last.items()
                ],
                "boxes": [
                    [*b.xyxy, "A" if i in path else number.get(i, 0)]
                    for b in f.boxes
                    for i in [of.get((f.frame_id, b.box_id), -1)]
                ],
                "view": max(
                    (sized[k][0], k[0], list(sized[k][1]))
                    for k, i in of.items()
                    if i == found.stay.index and k in sized
                )[1:],
            }
        )
    threshold = settings_of(config).of("ours").threshold
    return {
        "room": room,
        "thing": thing,
        "first": [first.frame_id, box],
        "limit": threshold,
        "steps": out,
    }


# -- the counter from above ------------------------------------------------------------------------


class Above:
    """The furniture from above, put together from the pictures; newer ones cover older ones."""

    def __init__(self, frames):
        """Turned so that the long side of the counter lies level and the camera looks upwards."""
        flat, eyes = [], []
        for f in frames[:: max(1, len(frames) // 40)]:
            p, _ = self.points(f, 16)
            flat.append(p[(p[:, 2] > LOW) & (p[:, 2] < HIGH)])
            eyes.append(f.world_from_camera[:2, 3])
        flat, eyes = np.concatenate(flat), np.array(eyes)
        count, edges = np.histogram(flat[:, 2], np.arange(LOW, HIGH, 0.02))
        top = edges[count.argmax()] + 0.01  # the height of most points: the worktop
        flat = flat[abs(flat[:, 2] - top) < 0.03, :2]
        angles = np.radians(np.arange(0, 180, 0.5))
        spread = [np.ptp(np.percentile(flat @ [-np.sin(a), np.cos(a)], [1, 99])) for a in angles]
        along = np.array([np.cos(angles[np.argmin(spread)]), np.sin(angles[np.argmin(spread)])])
        ahead = np.median(flat, axis=0) - eyes.mean(axis=0)
        if along[0] * ahead[1] - along[1] * ahead[0] < 0:  # the camera has to look upwards
            along = -along
        self.turn = np.array([along, [-along[1], along[0]]])
        x, y = np.percentile(flat @ self.turn.T, [0.5, 99.5], axis=0).T
        wide, high = MAP[2], MAP[3]
        self.scale = min(wide / (x[1] - x[0] + 0.1), high / (y[1] - y[0] + 0.1))
        self.low = np.array([x.mean() - wide / 2 / self.scale, y.mean() - high / 2 / self.scale])
        self.image = np.full((high, wide, 3), 246, np.uint8)

    @staticmethod
    def points(frame, step=1):
        color, depth = frame.images()
        v, u = np.mgrid[0 : depth.shape[0] : step, 0 : depth.shape[1] : step]
        z, k = depth[v, u], frame.k_depth
        ok = z > 0
        u, v, z = u[ok], v[ok], z[ok]
        p = np.column_stack([(u - k[0, 2]) / k[0, 0] * z, (v - k[1, 2]) / k[1, 1] * z, z])
        pose = frame.world_from_camera
        return p @ pose[:3, :3].T + pose[:3, 3], color[v, u]

    def spot(self, xy):
        """Where a place of the room lies in this view, in pixels."""
        x, y = (np.asarray(xy)[..., :2] @ self.turn.T - self.low).T * self.scale
        return np.stack([x, MAP[3] - y], axis=-1)

    def add(self, frame):
        p, color = self.points(frame)
        x, y = np.floor(self.spot(p)).astype(int).T
        ok = (p[:, 2] > LOW) & (p[:, 2] < HIGH)
        ok &= (x >= 0) & (x < MAP[2] - 1) & (y >= 0) & (y < MAP[3] - 1)
        x, y, color, order = x[ok], y[ok], color[ok], np.argsort(p[ok, 2], kind="stable")
        for dx, dy in ((1, 1), (1, 0), (0, 1), (0, 0)):  # the highest point is written last
            self.image[y[order] + dy, x[order] + dx] = color[order]


# -- drawing ------------------------------------------------------------------------------------


def font(size):
    return ImageFont.load_default(FINE * size)


class Page:
    def __init__(self, wide=W, high=H):
        self.size = wide, high
        self.image = Image.new("RGB", (FINE * wide, FINE * high), "white")
        self.pen = ImageDraw.Draw(self.image)

    def text(self, x, y, words, size=15, fill=INK, anchor="la"):
        self.pen.text((FINE * x, FINE * y), words, fill=fill, font=font(size), anchor=anchor)

    def line(self, points, fill, width=2):
        self.pen.line([(FINE * x, FINE * y) for x, y in points], fill=fill, width=int(FINE * width))

    def box(self, corners, **style):
        self.pen.rectangle([FINE * v for v in corners], **style)

    def ring(self, x, y, radius, **style):
        self.pen.ellipse(
            [FINE * v for v in (x - radius, y - radius, x + radius, y + radius)], **style
        )

    def paste(self, picture, x, y, wide, high):
        size = (round(FINE * wide), round(FINE * high))
        self.image.paste(
            picture.resize(size, Image.Resampling.BILINEAR), (round(FINE * x), round(FINE * y))
        )

    def tag(self, x, y, name, fill, high=20):
        wide = max(high, 7 + 0.55 * high * len(str(name)))
        self.box([x, y, x + wide, y + high], fill=fill)
        self.text(x + wide / 2, y + high / 2, str(name), 0.72 * high, "white", "mm")

    def done(self, size=None):
        return self.image.resize(size or self.size, Image.Resampling.LANCZOS)


def hue(number):
    return HUES[number - 1] if 1 <= number <= len(HUES) else PLAIN


def camera(page, picture, boxes, left, top, wide):
    scale = wide / picture.width
    page.paste(picture, left, top, wide, scale * picture.height)
    for x0, y0, x1, y1, name in sorted(boxes, key=lambda b: b[4] == "A"):
        color = RED if name == "A" else hue(name)
        at = [left + scale * x0, top + scale * y0, left + scale * x1, top + scale * y1]
        page.box(at, outline=color, width=FINE * (4 if name == "A" else 2))
        if name:
            page.tag(at[0], max(top, at[1] - 20), name, color)


def crop(picture, box, room=0.35):
    """The square around a box, with some of what lies around it."""
    half = (0.5 + room) * max(box[2] - box[0], box[3] - box[1])
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return picture.crop([round(v) for v in (x - half, y - half, x + half, y + half)])


def from_above(page, above, picture, step, frame, left, top, wide, view=True):
    """The furniture from above with the places of A in order, the other objects, and the view."""
    scale = wide / MAP[2]
    page.paste(picture, left, top, wide, scale * MAP[3])
    corner, low, high = np.array([left, top]), (left, top), (left + wide, top + scale * MAP[3])

    def put(xy):
        return corner + scale * above.spot(np.array(xy, float))

    # what the camera sees of the level on which A stands, up to a little above the middle
    k, pose = frame.k_color, frame.world_from_camera
    w, h = 2 * k[0, 2], 2 * k[1, 2]
    edges = np.array([[0, h, 1], [0, 0.42 * h, 1], [w, 0.42 * h, 1], [w, h, 1], [0, h, 1]])
    rays = edges @ np.linalg.inv(k).T @ pose[:3, :3].T
    ends = pose[:3, 3] + rays * ((step["at"][2] - pose[2, 3]) / rays[:, 2])[:, None]
    if view:
        page.line([np.clip(put(p[:2]), low, high) for p in ends], (255, 200, 0), 2)
    for number, x, y, now, gone in step["others"]:
        (x, y), color = put([x, y]), hue(number)
        page.ring(x, y, 11, fill=color if now else "white", outline=color, width=FINE * 3)
        page.text(x, y, str(number), 12, "white" if now else color, "mm")
        if gone:
            page.line([(x - 11, y - 11), (x + 11, y + 11)], color, 3)
    spots = [put(p[1:]) for p in step["path"]]
    for a, b in pairwise(spots):
        way = b - a
        length = np.hypot(*way)
        if length < 34:
            continue
        a, b = a + 15 * way / length, b - 19 * way / length
        side = np.array([-way[1], way[0]]) / length
        page.line([a, b], RED, 3)
        back = b - 11 * way / length
        page.pen.polygon([tuple(FINE * p) for p in (b, back + 6 * side, back - 6 * side)], fill=RED)
    for (visit, *_), (x, y) in list(zip(step["path"], spots, strict=True))[:-1]:
        page.ring(x, y, 11, fill="white", outline=RED, width=FINE * 3)
        page.text(x, y, str(visit + 1), 12, RED, "mm")
    x, y = spots[-1]
    now = step["state"] == "observed_now"
    page.ring(x, y, 17, fill=RED if now else "white", outline=RED, width=FINE * 4)
    page.text(x, y, "A", 17, "white" if now else RED, "mm")


def strip(page, told, i, left, top, wide, high=16):
    """All moments so far: what was said, and below it where the answer was wrong."""
    steps, visits = told["steps"], sorted({s["visit"] for s in told["steps"]})
    gap = 8
    room = (wide - gap * (len(visits) - 1)) / len(steps)
    for n, s in enumerate(steps):
        x = left + room * n + gap * visits.index(s["visit"])
        color = STATES[s["state"] if s["says"] else "unknown"][0] if n <= i else FAINT
        page.box([x, top, x + room, top + high], fill=color)
        if n <= i and s["says"] and not s["right"]:
            page.box([x, top + high + 2, x + room, top + high + 7], fill=(220, 0, 0))
        if n == i:
            page.line([(x, top - 4), (x, top + high + 9)], INK, 2)
        if n == 0 or s["visit"] != steps[n - 1]["visit"]:
            page.text(x, top + high + 9, f"visit {s['visit'] + 1}", 13, SOFT)


def ago(seconds):
    return f"{seconds:.0f} s ago" if seconds < 90 else f"{seconds / 60:.0f} min ago"


def draw(told, i, picture, above, first, last, frame):
    """The page after picture i. `first`, `last`: cuttings of A when asked and when last seen."""
    page, s = Page(), told["steps"][i]
    name = told["thing"].split("_", 1)[1].replace("_", " ")
    start = told["steps"][0]["visit"] + 1
    page.text(24, 14, f"“Where was A last seen?”   A is the {name} boxed in visit {start}", 24)
    clock = f"visit {s['visit'] + 1}, {s['t']:.0f} s after the first picture"
    left, top, wide, high = CAMERA
    camera(page, picture, s["boxes"], left, top, wide)
    page.box([left, top + high - 26, left + 8.2 * len(clock), top + high], fill=(0, 0, 0))
    page.text(left + 8, top + high - 13, clock, 15, "white", "lm")
    x = left + wide + 24
    for k, (cut, words) in enumerate(((first, "asked about this"), (last, "seen here last"))):
        page.paste(cut, x + 178 * k, top, 166, 166)
        page.box([x + 178 * k, top, x + 178 * k + 166, top + 166], outline=RED, width=FINE * 3)
        page.text(x + 178 * k, top + 172, words, 15, SOFT)
    color, words = STATES[s["state"]]
    at = x + 372
    page.text(at, top - 4, "Answer", 15, SOFT)
    if s["says"]:
        page.text(at, top + 14, "at x = {:.2f}, y = {:.2f} m".format(*s["at"]), 25)
        page.text(
            at, top + 48, "now" if s["state"] == "observed_now" else ago(s["t"] - s["seen"][1]), 25
        )
        page.text(at, top + 84, words, 18, color)
    else:
        page.text(at, top + 14, "unknown", 34, STATES["unknown"][0])
        page.text(at, top + 60, "best guess: {:.2f}, {:.2f} m".format(*s["at"]), 17, SOFT)
    page.text(at, top + 118, f"{s['confidence']:.0%} sure", 18)
    bar = 330
    page.box([at, top + 144, at + bar, top + 156], fill=FAINT)
    page.box(
        [at, top + 144, at + bar * s["confidence"], top + 156], fill=color if s["says"] else PLAIN
    )
    limit = at + bar * told["limit"]
    page.line([(limit, top + 139), (limit, top + 161)], INK, 2)
    page.text(limit, top + 163, "answers above this", 12, SOFT, "ma")
    y = top + 214
    page.text(x, y, "Why", 15, SOFT)
    page.text(x, y + 19, s["why"][0].upper() + s["why"][1:], 18)
    visits = [v + 1 for v, *_ in s["path"]]
    many = ("place", "visit") if len(visits) == 1 else ("places", "visits")
    places = f"{len(visits)} {many[0]} taken for A so far, in {many[1]} "
    page.text(x, y + 50, places + ", ".join(map(str, dict.fromkeys(visits))), 18)
    page.text(x, y + 88, "Judged afterwards with the labels of the data set", 15, SOFT)
    verdict = ("right", (22, 128, 90)) if s["right"] else ("wrong", (200, 0, 0))
    page.text(
        x,
        y + 107,
        ("The answer is " if s["says"] else "The guess would be ") + verdict[0],
        18,
        verdict[1],
    )
    so_far = [t for t in told["steps"][: i + 1] if t["says"]]
    page.text(
        x + 290,
        y + 107,
        f"so far: {len(so_far)} of {i + 1} answered, {sum(t['right'] for t in so_far)} right",
        18,
    )
    from_above(page, above, Image.fromarray(above.image), s, frame, *MAP[:3])
    page.text(
        MAP[0] + MAP[2],
        MAP[1] - 3,
        "the counter from above, from the robot’s own pictures",
        14,
        SOFT,
        "rd",
    )
    strip(page, told, i, MAP[0], MAP[1] + MAP[3] + 12, 860)
    legend(page, MAP[0] + 884, MAP[1] + MAP[3] + 12)
    return page.done()


def legend(page, left, top):
    for k, (color, words) in enumerate([*STATES.values(), ((220, 0, 0), "answer is wrong")]):
        x, y = left + 126 * (k % 3), top + 20 * (k // 3)
        page.box([x, y + 2, x + 12, y + 14], fill=color)
        page.text(x + 17, y, words.split(",")[0].removesuffix(" since"), 13, SOFT)


def moving(steps, frames):
    """The moments worth showing: the robot moves, or the answer changes."""
    out, eye = [], None
    for i, s in enumerate(steps):
        here = frames[s["frame"]].world_from_camera
        turn = i == 0 or any(s[k] != steps[i - 1][k] for k in ("state", "says", "visit", "right"))
        step = 9 if eye is None else np.linalg.norm(here[:3, 3] - eye[:3, 3])
        if turn or step > 0.012 or np.abs(here[:3, :3] - eye[:3, :3]).max() > 0.01:
            out.append(i)
            eye = here
    return out


def pages(job):
    """The pages of one visit as JPEG bytes, by number of the step."""
    told, data, visit, chosen = job
    log, _ = read_room(data / "obs" / told["room"])
    frames = AsOfStore(log).view(float("inf")).frames
    by_name, above = {f.frame_id: f for f in frames}, Above([f for f in frames if f.visit == 0])
    steps = told["steps"]
    show = lambda name: Image.fromarray(by_name[name].images()[0])  # noqa: E731
    first = crop(
        show(told["first"][0]),
        next(b.xyxy for b in by_name[told["first"][0]].boxes if b.box_id == told["first"][1]),
    )
    order, out, seen = [f for f in frames if f.visit <= visit], {}, 0
    for i in [i for i in chosen if steps[i]["visit"] == visit]:
        s, frame = steps[i], by_name[steps[i]["frame"]]
        while seen < len(order) and order[seen].t <= frame.t:
            if seen % STRIDE == 0:
                above.add(order[seen])
            seen += 1
        last = crop(show(s["view"][0]), s["view"][1])
        file = io.BytesIO()
        draw(told, i, show(s["frame"]), above, first, last, frame).save(
            file, "PNG", compress_level=1
        )
        out[i] = file.getvalue()
    return out


def frames_of(told, data):
    """All frames of the room, and the one of every step."""
    frames = AsOfStore(read_room(data / "obs" / told["room"])[0]).view(float("inf")).frames
    return frames, {f.frame_id: f for f in frames}


def stills(told, data, out, columns=6):
    """OUT_frames.jpg: how the pictures come in, one row a visit, with what the memory makes of
    every box. OUT_above.jpg: the counter from above at the end of every visit."""
    frames, by_name = frames_of(told, data)
    steps = [told["steps"][i] for i in moving(told["steps"], by_name)]
    visits = sorted({s["visit"] for s in steps})
    wide, high, side = 320, 240, 70
    sheet = Page(side + columns * (wide + 8), len(visits) * (high + 30))
    maps = Page(side + MAP[2], len(visits) * (MAP[3] + 12))
    above = Above([f for f in frames if f.visit == 0])
    for row, v in enumerate(visits):
        mine = [s for s in steps if s["visit"] == v and s["boxes"]]
        top = row * (high + 30)
        sheet.text(0, top + high / 2, f"visit {v + 1}", 18, INK, "lm")
        for n, i in enumerate(np.linspace(0, len(mine) - 1, columns).round().astype(int)):
            s, left = mine[i], side + n * (wide + 8)
            picture = Image.fromarray(by_name[s["frame"]].images()[0])
            camera(sheet, picture, s["boxes"], left, top, wide)
            sheet.text(left, top + high + 3, f"{s['t']:.0f} s", 14, SOFT)
        for f in [f for f in frames if f.visit == v][::STRIDE]:
            above.add(f)
        s = [s for s in told["steps"] if s["visit"] == v][-1]
        top = row * (MAP[3] + 12)
        maps.text(0, top + MAP[3] / 2, f"visit {v + 1}", 18, INK, "lm")
        picture = Image.fromarray(above.image)
        from_above(maps, above, picture, s, by_name[s["frame"]], side, top, MAP[2], view=False)
    for name, page in (("frames", sheet), ("above", maps)):
        file = out.with_name(f"{out.name}_{name}.jpg")
        page.done().save(file, quality=88, subsampling=0)
        print(f"{file}: {page.size[0]} x {page.size[1]}, {file.stat().st_size / 1e6:.1f} MB")


def summary(told, data, out):
    """OUT.jpg: A in every visit, its way over the counter, and all answers in order of time."""
    frames, by_name = frames_of(told, data)
    steps, visits = told["steps"], sorted({s["visit"] for s in told["steps"]})
    gap, side = 10, 24
    wide = (MAP[2] - gap * (len(visits) - 1)) / len(visits)
    high, below = 0.75 * wide, 46
    page = Page(W, round(side + high + below + MAP[3] + 74))
    for n, v in enumerate(visits):
        s, left = [s for s in steps if s["visit"] == v][-1], side + n * (wide + gap)
        found = by_name[s["view"][0]].visit == v
        name, box = s["view"] if found else (s["frame"], None)
        picture = Image.fromarray(by_name[name].images()[0])
        camera(page, picture, [[*box, "A"]] if box else [], left, side, wide)
        words = "found at" if found else "not found: remembered at"
        page.text(left, side + high + 4, f"Visit {v + 1}, {by_name[name].t:.0f} s", 15)
        place = "{} x {:.2f}, y {:.2f} m".format(words, *s["at"])
        page.text(left, side + high + 23, place, 13, SOFT)
    above, top = Above([f for f in frames if f.visit == 0]), side + high + below
    for f in [f for f in frames if f.visit == visits[-1]][::STRIDE]:
        above.add(f)
    last = steps[-1]
    picture = Image.fromarray(above.image)
    from_above(page, above, picture, last, by_name[last["frame"]], side, top, MAP[2], view=False)
    strip(page, told, len(steps) - 1, side, top + MAP[3] + 12, 860)
    legend(page, side + 884, top + MAP[3] + 12)
    file = out.with_suffix(".jpg")
    page.done().save(file, quality=90, subsampling=0)
    print(f"{file}: {page.size[0]} x {page.size[1]}, {file.stat().st_size / 1e6:.1f} MB")


def main(config, data, room, thing, out):
    config, data, out = read_config(Path(config)), Path(data), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    told = story(config, data, room, thing)
    out.with_suffix(".json").write_text(json.dumps(told), newline="\n")
    summary(told, data, out)
    stills(told, data, out)
    clip(told, data, out)


def clip(told, data, out):
    steps, by_name = told["steps"], frames_of(told, data)[1]
    chosen = moving(steps, by_name)
    jobs = [(told, data, v, chosen) for v in sorted({s["visit"] for s in steps})]
    with ProcessPoolExecutor(4) as pool:
        found = {k: v for part in pool.map(pages, jobs) for k, v in part.items()}
    pictures = [Image.open(io.BytesIO(found[i])).convert("RGB") for i in chosen]
    end = [pictures[-1]] * 25
    file = out.with_suffix(".mp4")
    size = video.write([*pictures, *end], file, fps=10, bitrate=5_000_000)
    print(f"{file}: {len(pictures)} of {len(steps)} moments, {size / 1e6:.1f} MB")
    few = [*pictures[:: max(1, len(pictures) // 90)], pictures[-1]]
    few = [p.resize((960, 600), Image.Resampling.LANCZOS) for p in few]
    wait, file = [200] * (len(few) - 1) + [3000], out.with_suffix(".webp")
    few[0].save(
        file, save_all=True, append_images=few[1:], duration=wait, loop=0, quality=70, method=4
    )
    print(f"{file}: {len(few)} pictures, {file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:])
