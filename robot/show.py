"""A real robot in a real kitchen: what the memory answers while the pictures come in.

    python robot/show.py CONFIG DATA ROOM THING OUT [picture]

THING is an object of the data set, such as 025_mug. Its first box is asked about ("where was it
last seen?") after every later picture, from the pictures up to then and with the frozen settings.
The clip shows the camera picture, the answer with its evidence, and the counter from above, which
is put together from the robot's own pictures. Names of things are the data set's: the method sees
boxes only, and gives numbers. Whether an answer is right is judged as in the evaluation, and shown.
Writes OUT.json (every answer), OUT_given.jpg (what the method gets at a moment), OUT_things.jpg
(every thing once per visit), OUT.jpg (the whole story in one picture), OUT_frames.jpg (pictures in
order of time), OUT_above.jpg (the counter after every visit), OUT_visits.mp4 (all visits side by
side, without answers), OUT.mp4 and OUT.webp (shorter). With "picture" only OUT.jpg.
"""

import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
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
PLAIN, YELLOW = (120, 126, 138), (255, 200, 0)
CAMERA, STRIP = (24, 64, 480, 360), 752  # left, top, width, height; top of the row of answers
STRIDE = 3  # every third picture is laid into the view from above


@dataclass(frozen=True)
class Layout:
    """How a room is drawn: where the parts of the page are, and what is seen from above."""

    map: tuple[int, int, int, int]  # left, top, width, height
    heights: tuple[float, float]  # metres above the floor that the view from above shows
    evidence: tuple[int, int, int]  # left, top, size of the two cuttings
    answer: tuple[int, int, int]  # left, top, length of the bar
    reasons: tuple[int, int, int]  # left, top, where the second column begins
    words: str
    turned: bool  # lay the long side of the furniture level


LAYOUTS = {
    "robot_kitchen": Layout(
        (24, 440, 1232, 300),
        (0.6, 1.35),
        (528, 64, 166),
        (900, 60, 330),
        (528, 278, 290),
        "the counter from above, from the robot’s own pictures",
        True,
    ),
    "robot_living": Layout(
        (640, 64, 616, 660),
        (-0.05, 1.1),
        (24, 442, 122),
        (292, 438, 320),
        (24, 612, 290),
        "the room from above, from the robot’s own pictures",
        False,
    ),
}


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

    def __init__(self, frames, layout):
        _, _, self.wide, self.high = layout.map
        self.low, self.top = layout.heights
        flat, eyes = [], []
        for f in frames[:: max(1, len(frames) // 40)]:
            p, _ = self.points(f, 16)
            flat.append(p[(p[:, 2] > self.low) & (p[:, 2] < self.top)])
            eyes.append(f.world_from_camera[:2, 3])
        flat = np.concatenate(flat)
        if layout.turned:
            flat = self.worktop(flat)
        self.turn = self.level(flat, np.array(eyes)) if layout.turned else np.eye(2)
        x, y = np.percentile(flat[:, :2] @ self.turn.T, [0.5, 99.5], axis=0).T
        self.scale = min(self.wide / (x[1] - x[0] + 0.1), self.high / (y[1] - y[0] + 0.1))
        half = np.array([self.wide, self.high]) / 2 / self.scale
        self.corner = np.array([x.mean(), y.mean()]) - half
        self.image = np.full((self.high, self.wide, 3), 246, np.uint8)

    def worktop(self, points):
        """The points at the height at which most of them lie."""
        count, edges = np.histogram(points[:, 2], np.arange(self.low, self.top, 0.02))
        return points[abs(points[:, 2] - edges[count.argmax()] - 0.01) < 0.03]

    @staticmethod
    def level(points, eyes):
        """Turns the long side of the furniture level, so that the camera looks upwards."""
        angles, points = np.radians(np.arange(0, 180, 0.5)), points[:, :2]
        spread = [np.ptp(np.percentile(points @ [-np.sin(a), np.cos(a)], [1, 99])) for a in angles]
        best = angles[np.argmin(spread)]
        along = np.array([np.cos(best), np.sin(best)])
        ahead = np.median(points, axis=0) - eyes.mean(axis=0)
        if along[0] * ahead[1] - along[1] * ahead[0] < 0:
            along = -along
        return np.array([along, [-along[1], along[0]]])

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
        x, y = (np.asarray(xy)[..., :2] @ self.turn.T - self.corner).T * self.scale
        return np.stack([x, self.high - y], axis=-1)

    def add(self, frame):
        p, color = self.points(frame)
        x, y = np.floor(self.spot(p)).astype(int).T
        ok = (p[:, 2] > self.low) & (p[:, 2] < self.top)
        ok &= (x >= 0) & (x < self.wide - 1) & (y >= 0) & (y < self.high - 1)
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
    scale = wide / above.wide
    page.paste(picture, left, top, wide, scale * above.high)
    corner, low, high = np.array([left, top]), (left, top), (left + wide, top + scale * above.high)

    def put(xy):
        return corner + scale * above.spot(np.array(xy, float))

    # what the camera sees of the level on which A stands, up to a little above the middle
    k, pose = frame.k_color, frame.world_from_camera
    w, h = 2 * k[0, 2], 2 * k[1, 2]
    edges = np.array([[0, h, 1], [0, 0.42 * h, 1], [w, 0.42 * h, 1], [w, h, 1], [0, h, 1]])
    rays = edges @ np.linalg.inv(k).T @ pose[:3, :3].T
    ends = pose[:3, 3] + rays * ((step["at"][2] - pose[2, 3]) / rays[:, 2])[:, None]
    if view:
        page.line([np.clip(put(p[:2]), low, high) for p in ends], YELLOW, 2)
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


def strip(page, told, i, left, top, wide, high=16, size=13):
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
            page.text(x, top + high + 9, f"visit {s['visit'] + 1}", size, SOFT)


def since(t):
    """A moment, counted from the first picture. One visit came 42 hours after the others."""
    return f"{t:.0f} s" if t < 7200 else f"{t / 3600:.1f} h"


def ago(seconds):
    if seconds < 90:
        return f"{seconds:.0f} s ago"
    return f"{seconds / 60:.0f} min ago" if seconds < 5400 else f"{seconds / 3600:.0f} h ago"


def draw(told, i, picture, above, first, last, frame):
    """The page after picture i. `first`, `last`: cuttings of A when asked and when last seen."""
    page, s, look = Page(), told["steps"][i], LAYOUTS[told["room"]]
    name = told["thing"].split("_", 1)[1].replace("_", " ")
    start = told["steps"][0]["visit"] + 1
    page.text(24, 14, f"“Where was A last seen?”   A is the {name} boxed in visit {start}", 24)
    clock = f"visit {s['visit'] + 1}, {since(s['t'])} after the first picture"
    left, top, wide, high = CAMERA
    camera(page, picture, s["boxes"], left, top, wide)
    page.box([left, top + high - 26, left + 8.2 * len(clock), top + high], fill=(0, 0, 0))
    page.text(left + 8, top + high - 13, clock, 15, "white", "lm")

    x, y, size = look.evidence
    for k, (cut, words) in enumerate(((first, "asked about this"), (last, "seen here last"))):
        at = x + (size + 12) * k
        page.paste(cut, at, y, size, size)
        page.box([at, y, at + size, y + size], outline=RED, width=FINE * 3)
        page.text(at, y + size + 6, words, 15, SOFT)

    x, y, bar = look.answer
    color, words = STATES[s["state"]]
    page.text(x, y, "Answer", 15, SOFT)
    if s["says"]:
        when = "now" if s["state"] == "observed_now" else ago(s["t"] - s["seen"][1])
        page.text(x, y + 18, "at x = {:.2f}, y = {:.2f} m".format(*s["at"]), 25)
        page.text(x, y + 52, when, 25)
        page.text(x, y + 88, words, 18, color)
    else:
        page.text(x, y + 18, "unknown", 34, STATES["unknown"][0])
        page.text(x, y + 64, "best guess: {:.2f}, {:.2f} m".format(*s["at"]), 17, SOFT)
    page.text(x, y + 122, f"{s['confidence']:.0%} sure", 18)
    page.box([x, y + 148, x + bar, y + 160], fill=FAINT)
    fill = color if s["says"] else PLAIN
    page.box([x, y + 148, x + bar * s["confidence"], y + 160], fill=fill)
    limit = x + bar * told["limit"]
    page.line([(limit, y + 143), (limit, y + 165)], INK, 2)
    page.text(limit, y + 167, "answers above this", 12, SOFT, "ma")

    x, y, second = look.reasons
    page.text(x, y, "Why", 15, SOFT)
    page.text(x, y + 19, s["why"][0].upper() + s["why"][1:], 18)
    visits = [v + 1 for v, *_ in s["path"]]
    many = ("place", "visit") if len(visits) == 1 else ("places", "visits")
    places = f"{len(visits)} {many[0]} taken for A so far, in {many[1]} "
    page.text(x, y + 50, places + ", ".join(map(str, dict.fromkeys(visits))), 18)
    page.text(x, y + 82, "Judged afterwards with the labels of the data set", 15, SOFT)
    verdict, color = ("right", (22, 128, 90)) if s["right"] else ("wrong", (200, 0, 0))
    words = "The answer is " if s["says"] else "The guess would be "
    page.text(x, y + 101, words + verdict, 18, color)
    given = [t["right"] for t in told["steps"][: i + 1] if t["says"]]
    words = f"so far: {len(given)} of {i + 1} answered, {sum(given)} right"
    page.text(x + second, y + 101, words, 18)

    x, y, wide, _ = look.map
    from_above(page, above, Image.fromarray(above.image), s, frame, x, y, wide)
    page.text(x + wide, y - 3, look.words, 14, SOFT, "rd")
    strip(page, told, i, 24, STRIP, 860)
    legend(page, 908, STRIP)
    return page.done()


def legend(page, left, top, step=126, size=13):
    for k, (color, words) in enumerate([*STATES.values(), ((220, 0, 0), "answer is wrong")]):
        x, y = left + step * (k % 3), top + (size + 7) * (k // 3)
        page.box([x, y + 2, x + size - 1, y + size + 1], fill=color)
        page.text(x + size + 4, y, words.split(",")[0].removesuffix(" since"), size, SOFT)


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
    """Draws the pages of one visit into a folder, each named by the number of its step."""
    told, data, visit, chosen, folder = job
    frames, by_name = frames_of(told, data)
    above = Above([f for f in frames if f.visit == 0], LAYOUTS[told["room"]])
    steps = told["steps"]

    def cutting(name, box):
        return crop(Image.fromarray(by_name[name].images()[0]), box)

    name, box = told["first"]
    first = cutting(name, next(b.xyxy for b in by_name[name].boxes if b.box_id == box))
    order, seen = [f for f in frames if f.visit <= visit], 0
    for i in [i for i in chosen if steps[i]["visit"] == visit]:
        s, frame = steps[i], by_name[steps[i]["frame"]]
        while seen < len(order) and order[seen].t <= frame.t:
            if seen % STRIDE == 0:
                above.add(order[seen])
            seen += 1
        picture = Image.fromarray(frame.images()[0])
        page = draw(told, i, picture, above, first, cutting(*s["view"]), frame)
        page.save(folder / f"{i:05}.jpg", quality=95, subsampling=0)


def frames_of(told, data):
    """All frames of the room, and the one of every step."""
    frames = AsOfStore(read_room(data / "obs" / told["room"])[0]).view(float("inf")).frames
    return frames, {f.frame_id: f for f in frames}


def saved(page, file):
    page.done().save(file, quality=90, subsampling=0)
    print(f"{file}: {page.size[0]} x {page.size[1]}, {file.stat().st_size / 1e6:.1f} MB")


def far(depth, near, end):
    """A depth picture in colours: near is yellow, far is dark blue, no reading is grey."""
    marks = np.array([[253, 231, 90], [94, 201, 98], [33, 145, 140], [59, 82, 139], [48, 18, 74]])
    share = np.clip((depth - near) / (end - near), 0, 1) * (len(marks) - 1)
    out = np.stack([np.interp(share, range(len(marks)), marks[:, c]) for c in range(3)], axis=-1)
    out[depth <= 0] = 200
    return Image.fromarray(out.astype(np.uint8))


def given(room, data, out, visits=3):
    """OUT_given.jpg: everything the method gets at a moment. From each of the first visits the
    picture with the most boxes."""
    frames, _ = frames_of({"room": room}, data)
    wide, high, left = 400, 300, 24
    chosen = [
        max((f for f in frames if f.visit == v), key=lambda f: len(f.boxes))
        for v in sorted({f.visit for f in frames})[:visits]
    ]
    readings = np.concatenate([d[d > 0] for f in chosen for d in [f.images()[1]]])
    near, end = np.round(np.percentile(readings, [1, 99]), 1)
    sheet = Page(2 * wide + 420, 58 + len(chosen) * (high + 16) + 44)
    sheet.text(left, 16, "What the method is given, moment by moment, and nothing else", 24)
    for v, f in enumerate(chosen):
        top, second = 58 + v * (high + 16), left + wide + 12
        color, depth = f.images()
        camera(sheet, Image.fromarray(color), [[*b.xyxy, 0] for b in f.boxes], left, top, wide)
        for b in f.boxes:
            at = [left + wide / color.shape[1] * b.xyxy[0], top + high / color.shape[0] * b.xyxy[1]]
            sheet.box([at[0], at[1] - 17, at[0] + 40, at[1]], fill=PLAIN)
            sheet.text(at[0] + 20, at[1] - 8.5, b.box_id, 13, "white", "mm")
        sheet.paste(far(depth, near, end), second, top, wide, high)
        eye, ahead = f.world_from_camera[:3, 3], f.world_from_camera[:3, 2]
        down = np.degrees(np.arcsin(-ahead[2]))
        lines = (
            (f"visit {f.visit + 1}", 20, INK),
            (f"{f.t:.2f} s after the first picture", 17, INK),
            ("the camera, as the robot believes it:", 15, SOFT),
            ("at {:.2f}, {:.2f}, {:.2f} m".format(*eye), 17, INK),
            (f"looking {down:.0f}° down", 17, INK),
            ("boxes, with new names in every picture:", 15, SOFT),
            *((", ".join(b.box_id for b in f.boxes[i : i + 5]), 17, INK) for i in (0, 5)),
        )
        for n, (words, size, fill) in enumerate(lines):
            sheet.text(second + wide + 16, top + 4 + 30 * n, words, size, fill)
    y = 58 + len(chosen) * (high + 16)
    sheet.text(left, y, "colour picture", 15, SOFT)
    sheet.text(left + wide + 12, y, f"distance: {near:.1f} m", 15, SOFT)
    ramp = far(np.tile(np.linspace(near, end, 200), (12, 1)), near, end)
    sheet.paste(ramp, left + wide + 126, y + 3, 150, 12)
    sheet.text(left + wide + 284, y, f"{end:.1f} m,   grey: none", 15, SOFT)
    saved(sheet, out.with_name(f"{out.name}_given.jpg"))


def called(name):
    """The name of a thing in the data set, for the reader: 025_mug is a mug."""
    return name.partition("_")[2].replace("_", " ").replace("cups", "cup") or name


def things(room, data, out, cell=116, most=10):
    """OUT_things.jpg: what has to be recognised again. Every thing once per visit, in its largest
    box, away from the border if there is one. The names are for the reader: the method has none."""
    frames, by_name = frames_of({"room": room}, data)
    truth, best, begin = load_truth(data / "truth" / f"{room}.json"), {}, {}
    for f in frames:
        begin.setdefault(f.visit, f.t)
        for b in f.boxes:
            (x0, y0, x1, y1), k = b.xyxy, (truth.boxes[f.frame_id][b.box_id], f.visit)
            size = f.k_color[0, 2] * 2 - 6 > x1 and f.k_color[1, 2] * 2 - 6 > y1 > y0 > 3 < x0
            best[k] = max(best.get(k, ()), (size, (x1 - x0) * (y1 - y0), f.frame_id, b.xyxy))
    names = list(dict.fromkeys(name for name, _ in best))  # in the order of their first box
    rows, high = [names[i : i + most] for i in range(0, len(names), most)], len(begin) * cell + 36
    sheet = Page(84 + cell * len(rows[0]) + 24, 56 + len(rows) * high)
    sheet.text(24, 14, "What has to be recognised again: every thing once per visit", 24)
    for r, row in enumerate(rows):
        top = 56 + r * high
        for v, t in begin.items():
            sheet.text(24, top + 24 + cell * v + cell / 2, f"visit {v + 1}", 15, SOFT, "lm")
            for n, name in enumerate(row):
                x, y = 84 + cell * n, top + 24 + cell * v
                if (name, v) in best:
                    _, _, frame, box = best[name, v]
                    picture = crop(Image.fromarray(by_name[frame].images()[0]), box, room=0.1)
                    sheet.paste(picture, x, y, cell - 6, cell - 6)
                else:
                    words = "not there" if truth.objects[name].at(t) is None else "no box"
                    sheet.text(x + cell / 2 - 3, y + cell / 2 - 3, words, 14, SOFT, "mm")
        for n, name in enumerate(row):
            sheet.text(84 + cell * n, top, called(name), 14)
    saved(sheet, out.with_name(f"{out.name}_things.jpg"))


BESIDE = """A robot passes by, three pictures a second.
In between somebody moves things.

Yellow: the boxes the method gets.
They have no names, and some are missing.

Pictures: ObChange, TU Wien, CC BY 4.0"""


def abreast(visits, share):
    """One picture of every visit, taken at the same share of its time, with its boxes."""
    page, wide, high = Page(), 404, 303
    page.text(24, 18, "The same furniture in every visit. What has changed?", 24)
    for k, own in enumerate(visits):
        f, x, y = own[round(share * (len(own) - 1))], 24 + k % 3 * 414, 70 + k // 3 * 347
        color = f.images()[0]
        page.paste(Image.fromarray(color), x, y, wide, high)
        for b in f.boxes:
            at = [wide / color.shape[1] * v + (x, y)[i % 2] for i, v in enumerate(b.xyxy)]
            page.box(at, outline=YELLOW, width=FINE * 2)
        page.text(x, y + high + 6, f"visit {k + 1}, {since(f.t)} after the first picture", 15)
    for i, words in enumerate(BESIDE.split("\n")):
        page.text(858, 421 + 27 * i, words, 17, INK if i < 6 else SOFT)
    return page.done()


def beside(room, data, out):
    """OUT_visits.mp4: all visits side by side."""
    frames, _ = frames_of({"room": room}, data)
    visits = [[f for f in frames if f.visit == v] for v in sorted({f.visit for f in frames})]
    count, file = max(map(len, visits)), out.with_name(f"{out.name}_visits.mp4")
    with tempfile.TemporaryDirectory() as folder:
        files = [Path(folder) / f"{n:05}.jpg" for n in range(count)]
        for n, page in enumerate(files):
            abreast(visits, n / (count - 1)).save(page, quality=95, subsampling=0)
        fps = 10 if count < 400 else 20
        size = video.write(video.Stored(files), file, fps, bitrate=1_000_000, wait=900)
    print(f"{file}: {count} moments of {len(visits)} visits, {size / 1e6:.1f} MB")


def stills(told, data, out, columns=6):
    """OUT_frames.jpg: how the pictures come in, one row a visit, with what the memory makes of
    every box. OUT_above.jpg: the room from above at the end of every visit."""
    frames, by_name = frames_of(told, data)
    steps = [told["steps"][i] for i in moving(told["steps"], by_name)]
    visits = sorted({s["visit"] for s in steps})
    wide, high, side = 320, 240, 70
    sheet = Page(side + columns * (wide + 8), len(visits) * (high + 30))
    above = Above([f for f in frames if f.visit == 0], LAYOUTS[told["room"]])
    size = above.wide + 12, above.high + 34
    under = LAYOUTS[told["room"]].turned  # wide maps one under the other, others side by side
    maps = Page(*((size[0], len(visits) * size[1]) if under else (len(visits) * size[0], size[1])))
    for row, v in enumerate(visits):
        mine = [s for s in steps if s["visit"] == v and s["boxes"]]
        top = row * (high + 30)
        sheet.text(0, top + high / 2, f"visit {v + 1}", 18, INK, "lm")
        for n, i in enumerate(np.linspace(0, len(mine) - 1, columns).round().astype(int)):
            s, left = mine[i], side + n * (wide + 8)
            picture = Image.fromarray(by_name[s["frame"]].images()[0])
            camera(sheet, picture, s["boxes"], left, top, wide)
            sheet.text(left, top + high + 3, since(s["t"]), 14, SOFT)
        for f in [f for f in frames if f.visit == v][::STRIDE]:
            above.add(f)
        s = [s for s in told["steps"] if s["visit"] == v][-1]
        left, top = (0, row * size[1]) if under else (row * size[0], 0)
        maps.text(left, top + 2, f"after visit {v + 1}", 18)
        picture, frame = Image.fromarray(above.image), by_name[s["frame"]]
        from_above(maps, above, picture, s, frame, left, top + 26, above.wide, view=False)
    saved(sheet, out.with_name(f"{out.name}_frames.jpg"))
    saved(maps, out.with_name(f"{out.name}_above.jpg"))


def tally(told):
    """How many answers were right, how many wrong, and how often it said "unknown"."""
    said = [s["right"] for s in told["steps"] if s["says"]]
    words = f"{len(told['steps'])} answers: {sum(said)} right, {len(said) - sum(said)} wrong, "
    return words + f"{len(told['steps']) - len(said)} “unknown”"


def summary(told, data, out):
    """OUT.jpg: A in every visit, its way through the room, and all answers in order of time."""
    frames, by_name = frames_of(told, data)
    steps, visits = told["steps"], sorted({s["visit"] for s in told["steps"]})
    look = LAYOUTS[told["room"]]
    across, gap = (len(visits), 10) if look.turned else (2, 14)
    room = look.map[2] if look.turned else look.map[0] - 24 - 24
    wide = (room - gap * (across - 1)) / across
    step = 0.75 * wide + 54
    below = 24 + step * -(-len(visits) // across)
    left, top = (24, below) if look.turned else (look.map[0], 24)
    end = max(below, top + look.map[3]) + 12
    page = Page(W, round(end + 80))
    for n, v in enumerate(visits):
        s = [s for s in steps if s["visit"] == v][-1]
        x, y = 24 + n % across * (wide + gap), 24 + n // across * step
        found = by_name[s["view"][0]].visit == v
        name, box = s["view"] if found else (s["frame"], None)
        picture = Image.fromarray(by_name[name].images()[0])
        camera(page, picture, [[*box, "A"]] if box else [], x, y, wide)
        page.text(x, y + step - 50, f"Visit {v + 1}, {since(by_name[name].t)}", 18)
        words = "found at" if found else "remembered at"
        page.text(x, y + step - 28, "{} {:.2f}, {:.2f} m".format(words, *s["at"]), 17, SOFT)
    above = Above([f for f in frames if f.visit == 0], look)
    for f in [f for f in frames if f.visit == visits[-1]][::STRIDE]:
        above.add(f)
    picture, frame = Image.fromarray(above.image), by_name[steps[-1]["frame"]]
    from_above(page, above, picture, steps[-1], frame, left, top, look.map[2], view=False)
    strip(page, told, len(steps) - 1, 24, end, 770, size=17)
    legend(page, 818, end, 152, 17)
    page.text(24, end + 50, tally(told), 17)
    saved(page, out.with_suffix(".jpg"))


def main(config, data, room, thing, out, *only):
    config, data, out = read_config(Path(config)), Path(data), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    told = story(config, data, room, thing)
    print(f"{room}, {thing}: {tally(told)}")
    if only:
        return summary(told, data, out)
    out.with_suffix(".json").write_text(json.dumps(told), newline="\n")
    given(room, data, out)
    things(room, data, out)
    beside(room, data, out)
    summary(told, data, out)
    stills(told, data, out)
    clip(told, data, out)


def clip(told, data, out):
    """OUT.mp4 with every moment worth showing, and OUT.webp with about 90 of them."""
    steps, by_name = told["steps"], frames_of(told, data)[1]
    chosen = moving(steps, by_name)
    with tempfile.TemporaryDirectory() as folder:
        jobs = [(told, data, v, chosen, Path(folder)) for v in sorted({s["visit"] for s in steps})]
        with ProcessPoolExecutor(4) as pool:
            list(pool.map(pages, jobs))
        drawn = [Path(folder) / f"{i:05}.jpg" for i in chosen]
        shown, file = video.Stored([*drawn, *[drawn[-1]] * 25]), out.with_suffix(".mp4")
        fps = 10 if len(drawn) < 700 else 20  # about a minute
        size = video.write(shown, file, fps, bitrate=1_000_000, wait=900)
        print(f"{file}: {len(drawn)} of {len(steps)} moments, {size / 1e6:.1f} MB")
        few = video.Stored([*drawn[:: max(1, len(drawn) // 90)], drawn[-1]])
        few = [p.resize((960, 600), Image.Resampling.LANCZOS) for p in few]
    wait, file = [200] * (len(few) - 1) + [3000], out.with_suffix(".webp")
    few[0].save(
        file, save_all=True, append_images=few[1:], duration=wait, loop=0, quality=70, method=4
    )
    print(f"{file}: {len(few)} pictures, {file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:])
