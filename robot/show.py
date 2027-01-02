"""A real robot in a real kitchen: what the memory answers while the pictures come in.

    python robot/show.py CONFIG DATA ROOM THING OUT [picture] [again]

THING is an object of the data set, such as 025_mug. Its first box is asked about ("where was it
last seen?") after every later picture, from the pictures up to then and with the frozen settings.
The clip shows the camera picture, the answer with its evidence, and the counter from above, which
is put together from the robot's own pictures. Names of things are the data set's: the method sees
boxes only, and gives numbers. Whether an answer is right is judged as in the evaluation, and shown.
Writes OUT.json (every answer), OUT_given.jpg (what the method gets at a moment), OUT_things.jpg
(every thing once per visit), OUT.jpg (the whole story in one picture), OUT_frames.jpg (pictures in
order of time), OUT_above.jpg (the counter after every visit), OUT_visits.mp4 (all visits side by
side, without answers), OUT.mp4 and OUT.webp (shorter). With "picture" only OUT.jpg. With "again"
nothing is asked: the answers saved in OUT.json are drawn once more.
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
from look import AMBER, EDGE, FAINT, FINE, GREEN, GREY, HEAD, INK, NAVY, RED, SKY, SOFT, WASH, Page
from PIL import Image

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

W, H = 1280, 800
STATES = {  # what an answer can say about the place, its colour and its words
    "observed_now": (GREEN, "in view now"),
    "remembered": ((30, 80, 200), "remembered, not in view"),
    "refuted": (AMBER, "seen empty since"),
    "unknown": (GREY, "says “unknown”"),
}
HUES = (  # one per object, in the order of their first sighting
    (30, 110, 190), (230, 130, 20), (20, 140, 110), (150, 80, 180), (170, 140, 0),
    (0, 150, 180), (200, 80, 140), (110, 120, 40), (90, 90, 200), (140, 90, 60),
)  # fmt: skip
PLAIN, YELLOW = (120, 126, 138), (255, 200, 0)
CAMERA, STRIP = (24, 76, 456, 342), 751  # left, top, width, height; top of the row of answers
STRIDE = 3  # every third picture is laid into the view from above
SOURCE = "Pictures: E. Langer, ObChange, TU Wien, CC BY 4.0"


@dataclass(frozen=True)
class Layout:
    """How a room is drawn: where the parts of the page are, and what is seen from above."""

    cards: tuple[tuple[int, int, int, int], ...]  # left, top, width, height
    map: tuple[int, int, int, int]
    heights: tuple[float, float]  # metres above the floor that the view from above shows
    evidence: tuple[int, int, int, int, int]  # left, top, size, and the way to the second cutting
    answer: tuple[int, int, int]  # left, top, right
    sure: tuple[int, int, int]  # left, top, length of the bar
    reasons: tuple[int, int, int]  # left, top, right
    words: str
    turned: bool  # lay the long side of the furniture level


LAYOUTS = {
    "robot_kitchen": Layout(
        cards=(
            (16, 68, 472, 358),
            (500, 68, 330, 200),
            (842, 68, 422, 200),
            (500, 280, 764, 146),
            (16, 438, 1248, 300),
        ),
        map=(24, 446, 1232, 284),
        heights=(0.6, 1.35),
        evidence=(512, 80, 148, 158, 0),
        answer=(858, 78, 1250),
        sure=(858, 194, 390),
        reasons=(516, 290, 1250),
        words="The counter from above, from the robot’s own pictures",
        turned=True,
    ),
    "robot_living": Layout(
        cards=(
            (16, 68, 472, 358),
            (500, 68, 164, 358),
            (16, 438, 648, 140),
            (16, 590, 648, 148),
            (676, 68, 588, 670),
        ),
        map=(684, 76, 572, 654),
        heights=(-0.05, 1.1),
        evidence=(512, 80, 140, 0, 172),
        answer=(32, 448, 650),
        sure=(360, 500, 290),
        reasons=(32, 600, 650),
        words="The room from above, from the robot’s own pictures",
        turned=False,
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


def hue(number):
    return HUES[number - 1] if 1 <= number <= len(HUES) else PLAIN


def camera(page, picture, boxes, left, top, wide, radius=8):
    """The camera picture with its boxes, and on each the name that the memory gave it."""
    scale, high = wide / picture.width, max(12, min(22, wide / 20))
    page.paste(picture, left, top, wide, scale * picture.height, radius)
    for x0, y0, x1, y1, name in sorted(boxes, key=lambda b: b[4] == "A"):
        color = RED if name == "A" else hue(name)
        at = [left + scale * x0, top + scale * y0, left + scale * x1, top + scale * y1]
        page.box(at, 3, outline=color, width=high / (6 if name == "A" else 9))
        if name:
            page.tag(at[0], max(top, at[1] - high), name, color, high)


def crop(picture, box, room=0.35):
    """The square around a box, with some of what lies around it."""
    half = (0.5 + room) * max(box[2] - box[0], box[3] - box[1])
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return picture.crop([round(v) for v in (x - half, y - half, x + half, y + half)])


def framed(page, picture, x, y, size, color, width=3):
    """A cutting in a coloured frame."""
    page.paste(picture, x, y, size, size, 8)
    page.box([x, y, x + size, y + size], 8, outline=color, width=width)


def from_above(page, above, picture, step, frame, left, top, wide, view=True, marks=1.0):
    """The furniture from above with the places of A in order, the other objects, and the view."""
    scale = wide / above.wide
    page.paste(picture, left, top, wide, scale * above.high, 8)
    corner, edge = np.array([left, top]), (left, top, left + wide, top + scale * above.high)

    def put(xy):
        return corner + scale * above.spot(np.array(xy, float))

    if view:
        # what the camera sees of the level on which A stands, up to a little above the middle
        k, pose = frame.k_color, frame.world_from_camera
        w, h = 2 * k[0, 2], 2 * k[1, 2]
        edges = np.array([[0, h, 1], [0, 0.42 * h, 1], [w, 0.42 * h, 1], [w, h, 1]])
        rays = edges @ np.linalg.inv(k).T @ pose[:3, :3].T
        ends = pose[:3, 3] + rays * ((step["at"][2] - pose[2, 3]) / rays[:, 2])[:, None]
        shape = [tuple(put(p[:2])) for p in ends]
        page.veil(shape, YELLOW, 0.13, edge)
        shape = [tuple(np.clip(p, edge[:2], edge[2:])) for p in shape]
        page.line([*shape, shape[0]], YELLOW, 2)
    r = 11 * marks
    for number, x, y, now, gone in step["others"]:
        (x, y), color = put([x, y]), hue(number)
        page.ring(x, y, r + 1.5, fill="white")
        page.ring(x, y, r, fill=color if now else "white", outline=color, width=3 * marks)
        page.text(x, y, str(number), 12 * marks, "white" if now else color, "mm", "bold")
        if gone:
            page.line([(x - r, y - r), (x + r, y + r)], color, 3 * marks)
    spots = [put(p[1:]) for p in step["path"]]
    for a, b in pairwise(spots):
        way = b - a
        length = np.hypot(*way)
        if length < 34 * marks:
            continue
        a, b = a + 15 * marks * way / length, b - 20 * marks * way / length
        side, back = np.array([-way[1], way[0]]) / length, b - 12 * marks * way / length
        for color, more in (("white", 1.5), (RED, 0)):  # a white rim, so that it can be seen
            page.line([a, back], color, 3 * marks + 2 * more)
            head = (b + more * way / length, back + (7 * marks + more) * side)
            head = (*head, back - (7 * marks + more) * side)
            page.pen.polygon([tuple(FINE * p) for p in head], fill=color)
    for (visit, *_), (x, y) in list(zip(step["path"], spots, strict=True))[:-1]:
        page.ring(x, y, r + 1.5, fill="white")
        page.ring(x, y, r, fill="white", outline=RED, width=3 * marks)
        page.text(x, y, str(visit + 1), 12 * marks, RED, "mm", "bold")
    x, y = spots[-1]
    now = step["state"] == "observed_now"
    page.ring(x, y, 18.5 * marks, fill="white")
    page.ring(x, y, 17 * marks, fill=RED if now else "white", outline=RED, width=4 * marks)
    page.text(x, y, "A", 17 * marks, "white" if now else RED, "mm", "bold")


def strip(page, told, i, left, top, wide, high=15, size=13):
    """All moments so far: what was said, and below it where the answer was wrong."""
    steps, visits, gap = told["steps"], sorted({s["visit"] for s in told["steps"]}), 8
    room = (wide - gap * (len(visits) - 1)) / len(steps)
    start = left
    for v in visits:
        mine = [n for n, s in enumerate(steps) if s["visit"] == v]
        bar = Page(max(1, round(room * len(mine))), high, head=0)
        bar.box([0, 0, *bar.size], fill=FAINT)
        for k, n in enumerate(mine):
            s, x = steps[n], start + room * k
            if n <= i:
                color = STATES[s["state"] if s["says"] else "unknown"][0]
                bar.box([room * k, 0, room * (k + 1), high], fill=color)
                if s["says"] and not s["right"]:
                    page.box([x, top + high + 2, x + room, top + high + 6], fill=RED)
        page.paste(bar.image, start, top, room * len(mine), high, 4)
        if i in mine:
            at = start + room * (mine.index(i) + 0.5)
            page.line([(at, top - 3), (at, top + high + 8)], NAVY, 2)
            page.ring(at, top - 4, 4.5, fill="white", outline=NAVY, width=2.5)
        words = f"visit {v + 1}"
        page.text(start, top + high + 9, words, size, INK if i in mine else SOFT)
        start += room * len(mine) + gap


def since(t):
    """A moment, counted from the first picture. One visit came 42 hours after the others."""
    return f"{t:.0f} s" if t < 7200 else f"{t / 3600:.1f} h"


def ago(seconds):
    if seconds < 90:
        return f"{seconds:.0f} s ago"
    return f"{seconds / 60:.0f} min ago" if seconds < 5400 else f"{seconds / 3600:.0f} h ago"


def place(at, between=", "):
    """The first two coordinates, as a reader writes them."""
    return f"x = {at[0]:.2f} m{between}y = {at[1]:.2f} m".replace("-", "−")


def progress(page, visits, now):
    """In the header: one dot a visit, and which one it is."""
    right, step = page.size[0] - 24, 26
    words = f"visit {now + 1} of {len(visits)}"
    wide, y = page.long(words, 15, "half"), HEAD / 2
    page.text(right, y, words, 15, "white", "rm", "half")
    first = right - wide - 18 - step * (len(visits) - 1)
    page.line([(first, y), (first + step * (len(visits) - 1), y)], (88, 138, 200), 2)
    for k, v in enumerate(visits):
        fill = "white" if v == now else SKY if v < now else (28, 76, 140)
        page.ring(first + step * k, y, 7 if v == now else 5, fill=fill, outline=SKY, width=1.5)


def answered(page, s, look, limit):
    """The answer of this moment: where, when, how sure, and whether that was enough to say it."""
    x, y, right = look.answer
    color, words = STATES[s["state"] if s["says"] else "unknown"]
    page.head(x, y + 2, "ANSWER")
    if s["says"]:
        page.chip(right, y, words, color, 13, anchor="r")
        when = "now" if s["state"] == "observed_now" else ago(s["t"] - s["seen"][1])
        page.text(x, y + 26, place(s["at"], ",  "), 27, INK, face="half")
        page.text(x, y + 64, when, 21, SOFT)
    else:
        page.chip(right, y, "not sure enough to say it", color, 13, anchor="r")
        page.text(x, y + 20, "unknown", 33, GREY, face="half")
        page.text(x, y + 66, "best guess: " + place(s["at"]), 16, SOFT)
    x, y, bar = look.sure
    page.text(x, y, f"{s['confidence']:.0%} sure", 17, INK, face="half")
    page.meter(x, y + 30, bar, s["confidence"], color, 11, limit)
    page.text(x + bar * limit, y + 49, f"answers above {limit:.0%}", 12, SOFT, "ma")


def reasons(page, told, i, look):
    """Why, and whether it was right; the second is known only to the one who draws."""
    s, (x, y, right) = told["steps"][i], look.reasons
    page.head(x, y, "WHY")
    page.text(x, y + 19, s["why"][0].upper() + s["why"][1:], 18, INK, face="half")
    visits = [v + 1 for v, *_ in s["path"]]
    many = ("place", "visit") if len(visits) == 1 else ("places", "visits")
    places = f"{len(visits)} {many[0]} taken for A so far, in {many[1]} "
    page.text(x, y + 46, places + ", ".join(map(str, dict.fromkeys(visits))), 16, SOFT)
    page.line([(x, y + 77), (right, y + 77)], EDGE, 1)
    page.head(x, y + 84, "CHECKED AFTERWARDS WITH THE LABELS OF THE DATA SET")
    page.sign(x + 10, y + 116, s["right"], 19)
    words = "The answer is " if s["says"] else "The guess would be "
    words, color = words + ("right" if s["right"] else "wrong"), GREEN if s["right"] else RED
    page.text(x + 27, y + 115, words, 17, color, "lm", "half")
    given = [t["right"] for t in told["steps"][: i + 1] if t["says"]]
    words = f"so far {len(given)} of {i + 1} answered, {sum(given)} right"
    page.text(right, y + 115, words, 16, SOFT, "rm")


def draw(told, i, picture, above, first, last, frame):
    """The page after picture i. `first`, `last`: cuttings of A when asked and when last seen."""
    s, look = told["steps"][i], LAYOUTS[told["room"]]
    page, visits = Page(W, H, look.cards), sorted({s["visit"] for s in told["steps"]})
    note = f"A is the {called(told['thing'])} boxed in visit {told['steps'][0]['visit'] + 1}. "
    page.title("“Where was A last seen?”", note + "Asked again after every picture.")
    progress(page, visits, s["visit"])

    left, top, wide, high = CAMERA
    camera(page, picture, s["boxes"], left, top, wide)
    clock = f"{since(s['t'])} after the first picture"
    page.glass(left + 8, top + high - 34, clock, 15)

    x, y, size, across, down = look.evidence
    for k, (cut, words) in enumerate(((first, "asked about this"), (last, "seen here last"))):
        framed(page, cut, x + across * k, y + down * k, size, RED)
        page.text(x + across * k + size / 2, y + down * k + size + 5, words, 14, SOFT, "ma")

    answered(page, s, look, told["limit"])
    reasons(page, told, i, look)
    x, y, wide, high = look.map
    from_above(page, above, Image.fromarray(above.image), s, frame, x, y, wide)
    page.glass(x + 8, y + high - 31, look.words, 13)
    page.glass(x + wide - 8, y + 8, SOURCE, 11, share=0.5, anchor="r")
    strip(page, told, i, 20, STRIP, 850)
    legend(page, 890, STRIP - 3)
    return page.done()


def legend(page, left, top, step=128, size=13, rows=2):
    found = [*((c, w.split(",")[0].removesuffix(" since")) for c, w in STATES.values())]
    for k, (color, words) in enumerate([*found, (RED, "answer is wrong")]):
        x, y = left + step * (k // rows), top + (size + 9) * (k % rows)
        page.ring(x + 6, y + 9, 6, fill=color)
        page.text(x + 18, y + 9, words, size, INK, "lm")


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


def saved(page, file, larger=1.0):
    """`larger`: saved with more pixels, for pages with many small pictures."""
    size = tuple(round(larger * v) for v in page.size)
    page.done(size).save(file, quality=88, subsampling=0)
    print(f"{file}: {size[0]} x {size[1]}, {file.stat().st_size / 1e6:.1f} MB")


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
    wide, high, left, step = 400, 300, 28, 328
    chosen = [
        max((f for f in frames if f.visit == v), key=lambda f: len(f.boxes))
        for v in sorted({f.visit for f in frames})[:visits]
    ]
    readings = np.concatenate([d[d > 0] for f in chosen for d in [f.images()[1]]])
    near, end = np.round(np.percentile(readings, [1, 99]), 1)
    below = 68 + len(chosen) * step
    cards = [(16, 68 + step * v, 1248, 316) for v in range(len(chosen))]
    sheet = Page(W, below + 40, cards)
    sheet.title("What the method is given", "moment by moment, and nothing else")
    for v, f in enumerate(chosen):
        top, second = 76 + v * step, left + wide + 12
        color, depth = f.images()
        camera(sheet, Image.fromarray(color), [[*b.xyxy, 0] for b in f.boxes], left, top, wide)
        for b in f.boxes:
            at = [left + wide / color.shape[1] * b.xyxy[0], top + high / color.shape[0] * b.xyxy[1]]
            sheet.tag(at[0], max(top, at[1] - 17), b.box_id, PLAIN, 17)
        sheet.paste(far(depth, near, end), second, top, wide, high, 8)
        eye, ahead = f.world_from_camera[:3, 3], f.world_from_camera[:3, 2]
        down, x = np.degrees(np.arcsin(-ahead[2])), second + wide + 20
        sheet.chip(x, top + 2, f"visit {f.visit + 1}", NAVY, 14)
        lines = (
            ("TIME", f"{f.t:.2f} s after the first picture"),
            ("CAMERA, AS THE ROBOT BELIEVES IT", "at {:.2f}, {:.2f}, {:.2f} m".format(*eye)),
            ("", f"looking {down:.0f}° down"),
            ("BOXES, WITH NEW NAMES IN EVERY PICTURE", ", ".join(b.box_id for b in f.boxes[:6])),
            ("", ", ".join(b.box_id for b in f.boxes[6:12])),
        )
        y = top + 44
        for head, words in lines:
            if head:
                sheet.head(x, y + 8, head)
                y += 30
            sheet.text(x, y, words, 18)
            y += 26
    sheet.text(left, below + 8, "colour picture with boxes", 15, SOFT)
    x = left + wide + 12
    sheet.text(x, below + 8, f"distance: {near:.1f} m", 15, SOFT)
    ramp = far(np.tile(np.linspace(near, end, 200), (12, 1)), near, end)
    x += sheet.long(f"distance: {near:.1f} m") + 8
    sheet.paste(ramp, x, below + 13, 130, 12, 6)
    sheet.text(x + 138, below + 8, f"{end:.1f} m,   grey: no reading", 15, SOFT)
    sheet.text(W - 24, below + 8, SOURCE if room in LAYOUTS else "", 13, SOFT, "ra")
    saved(sheet, out.with_name(f"{out.name}_given.jpg"))


def called(name):
    """The name of a thing in the data set, for the reader: 025_mug is a mug."""
    return name.partition("_")[2].replace("_", " ").replace("cups", "cup") or name


def largest(room, data):
    """Frame and box that show a thing best in a visit, by name and visit: its largest box, away
    from the border if there is one. In the order of the first boxes."""
    frames, _ = frames_of({"room": room}, data)
    truth, best = load_truth(data / "truth" / f"{room}.json"), {}
    for f in frames:
        for b in f.boxes:
            (x0, y0, x1, y1), k = b.xyxy, (truth.boxes[f.frame_id][b.box_id], f.visit)
            size = f.k_color[0, 2] * 2 - 6 > x1 and f.k_color[1, 2] * 2 - 6 > y1 > y0 > 3 < x0
            best[k] = max(best.get(k, ()), (size, (x1 - x0) * (y1 - y0), f.frame_id, b.xyxy))
    return {k: (name, box) for k, (_, _, name, box) in best.items()}


def things(room, data, out, cell=112, most=10):
    """OUT_things.jpg: what has to be recognised again. Every thing once per visit. The names are
    for the reader: the method has none."""
    frames, by_name = frames_of({"room": room}, data)
    truth, best = load_truth(data / "truth" / f"{room}.json"), largest(room, data)
    begin = {f.visit: f.t for f in reversed(frames)}
    begin = dict(sorted(begin.items()))
    names = list(dict.fromkeys(name for name, _ in best))  # in the order of their first box
    rows, high = [names[i : i + most] for i in range(0, len(names), most)], len(begin) * cell + 44
    wide = 100 + cell * len(rows[0])
    cards = [(16, 68 + r * (high + 12), wide, high) for r in range(len(rows))]
    sheet = Page(wide + 32, 68 + len(rows) * (high + 12) + 28, cards)
    sheet.title("What has to be recognised again", "every thing once per visit; names for you only")
    for r, row in enumerate(rows):
        top = 68 + r * (high + 12)
        for v, t in begin.items():
            y = top + 36 + cell * v
            sheet.chip(28, y + cell / 2 - 16, f"visit {v + 1}", NAVY, 13)
            for n, name in enumerate(row):
                x = 110 + cell * n
                if (name, v) in best:
                    frame, box = best[name, v]
                    picture = crop(Image.fromarray(by_name[frame].images()[0]), box, room=0.1)
                    sheet.paste(picture, x, y, cell - 8, cell - 8, 8)
                else:
                    words = "not there" if truth.objects[name].at(t) is None else "no box"
                    sheet.box(
                        [x, y, x + cell - 8, y + cell - 8], 8, fill=WASH, outline=EDGE, width=1
                    )
                    sheet.text(x + cell / 2 - 4, y + cell / 2 - 4, words, 14, SOFT, "mm")
        for n, name in enumerate(row):
            x = 110 + cell * n + cell / 2 - 4
            sheet.text(x, top + 9, called(name), 14, INK, "ma", "half")
    sheet.text(
        sheet.size[0] - 24, sheet.size[1] - 28, SOURCE if room in LAYOUTS else "", 13, SOFT, "ra"
    )
    saved(sheet, out.with_name(f"{out.name}_things.jpg"), 1.6)


BESIDE = (
    ("A robot passes by, three pictures a second.", INK, "half"),
    ("In between somebody moves things.", INK, "half"),
    ("", INK, "plain"),
    ("Yellow: the boxes the method gets.", INK, "plain"),
    ("They have no names, and some are missing.", INK, "plain"),
    ("", INK, "plain"),
    ("Pictures: E. Langer, ObChange, TU Wien,", SOFT, "plain"),
    ("CC BY 4.0", SOFT, "plain"),
)
BOARD = (16, 68, 418, 364, 412, 352)  # left, top, steps to the next card, and its size


def abreast(visits, share):
    """One picture of every visit, taken at the same share of its time, with its boxes."""
    left, top, across, down, wide, high = BOARD
    cards = tuple((left + k % 3 * across, top + k // 3 * down, wide, high) for k in range(6))
    page = Page(W, H, cards)
    page.title("The same furniture in every visit", "What has changed?")
    for k, own in enumerate(visits):
        f, (x, y, *_) = own[round(share * (len(own) - 1))], cards[k]
        color, x, y = f.images()[0], x + 8, y + 8
        w, h = wide - 16, 0.75 * (wide - 16)
        page.paste(Image.fromarray(color), x, y, w, h, 8)
        for b in f.boxes:
            at = [w / color.shape[1] * v + (x, y)[i % 2] for i, v in enumerate(b.xyxy)]
            page.box(at, 3, outline=YELLOW, width=2.5)
        page.text(x + 4, y + h + 20, f"Visit {k + 1}", 17, INK, "lm", "half")
        page.text(x + w - 4, y + h + 20, f"{since(f.t)} after the first picture", 15, SOFT, "rm")
    x, y, *_ = cards[5]
    for i, (words, color, face) in enumerate(BESIDE):
        page.text(x + 24, y + 46 + 32 * i, words, 17, color, "la", face)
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
    visits, look = sorted({s["visit"] for s in steps}), LAYOUTS[told["room"]]
    wide, row_high = (W - 32 - 16 - 6 * (columns - 1)) / columns, 210
    sheet = Page(W, 68 + row_high * len(visits) + 24, [
        (16, 68 + row_high * r, W - 32, row_high - 12) for r in range(len(visits))
    ])  # fmt: skip
    note = "A: the thing that is asked about. Numbers: what the memory takes for one thing"
    sheet.title("How the pictures come in", note)
    above = Above([f for f in frames if f.visit == 0], look)
    if look.turned:  # wide maps one under the other, others side by side
        size = above.wide, above.high
        spots = [(24, 76 + (size[1] + 28) * r) for r in range(len(visits))]
    else:
        across = (W - 32 - 12 * (len(visits) - 1)) / len(visits)
        size = across - 16, (across - 16) * above.high / above.wide
        spots = [(24 + (across + 12) * r, 76) for r in range(len(visits))]
    end = spots[-1][1] + size[1] + 8
    cards = [(x - 8, y - 8, size[0] + 16, size[1] + 16) for x, y in spots]
    maps = Page(W, end + 32, cards)
    maps.title(f"Where the {called(told['thing'])} was, after every visit", look.words.lower())
    for row, v in enumerate(visits):
        mine = [s for s in steps if s["visit"] == v and s["boxes"]]
        top = 76 + row * row_high
        for n, i in enumerate(np.linspace(0, len(mine) - 1, columns).round().astype(int)):
            s, left = mine[i], 24 + n * (wide + 6)
            picture = Image.fromarray(by_name[s["frame"]].images()[0])
            camera(sheet, picture, s["boxes"], left, top + 24, wide, 5)
            sheet.text(left + wide - 2, top + 3, since(s["t"]), 13, SOFT, "ra")
        sheet.text(26, top, f"Visit {v + 1}", 16, INK, face="half")
        for f in [f for f in frames if f.visit == v][::STRIDE]:
            above.add(f)
        s, (left, top) = [s for s in told["steps"] if s["visit"] == v][-1], spots[row]
        picture, frame = Image.fromarray(above.image), by_name[s["frame"]]
        marks = 1.0 if look.turned else 0.62
        from_above(maps, above, picture, s, frame, left, top, size[0], False, marks)
        maps.chip(left + 8, top + 8, f"after visit {v + 1}", NAVY, 14)
    for page in (sheet, maps):
        page.text(W - 24, page.size[1] - 24, SOURCE, 13, SOFT, "ra")
    saved(sheet, out.with_name(f"{out.name}_frames.jpg"), 1.6)
    saved(maps, out.with_name(f"{out.name}_above.jpg"), 1.0 if look.turned else 1.6)


def counted(told):
    """How many answers were right, how many wrong, and how often it said "unknown"."""
    said = [s["right"] for s in told["steps"] if s["says"]]
    rest = len(told["steps"]) - len(said)
    return (
        (sum(said), "right", GREEN),
        (len(said) - sum(said), "wrong", RED),
        (rest, "“unknown”", GREY),
    )


def tally(told):
    counts = ", ".join(f"{number} {words}" for number, words, _ in counted(told))
    return f"{len(told['steps'])} answers: {counts}"


def summary(told, data, out):
    """OUT.jpg: A in every visit, its way through the room, and all answers in order of time."""
    frames, by_name = frames_of(told, data)
    steps, visits = told["steps"], sorted({s["visit"] for s in told["steps"]})
    look, gap = LAYOUTS[told["room"]], 12
    if look.turned:  # the visits in a row, the map below
        across, wide = len(visits), (W - 32 - gap * (len(visits) - 1)) / len(visits)
    else:  # the visits in two columns and the count in the next cell, the map beside them
        across, wide = 2, 270
    high, rows = 0.75 * (wide - 16) + 68, -(-len(visits) // across)
    cells = [
        (16 + k % across * (wide + gap), 68 + k // across * (high + gap), wide, high)
        for k in range(rows * across)
    ]
    below, scale = 68 + rows * (high + gap), look.map[3] / look.map[2]
    if look.turned:
        room = (16, below, W - 32, (W - 48) * scale + 16)
        below += room[3] + gap
    else:
        left = 16 + across * (wide + gap)
        room = (left, 68, W - 16 - left, below - gap - 68)
    page = Page(W, below + 92 + 28, [*cells, room, (16, below, W - 32, 92)])
    words = f"A is a {called(told['thing'])}: every visit, and all answers"
    page.title("“Where was A last seen?”", told.get("note", words))
    page.text(W - 24, HEAD / 2, tally(told), 16, "white", "rm", "half")
    for v, (x, y, *_) in zip(visits, cells, strict=False):
        s = [s for s in steps if s["visit"] == v][-1]
        found = by_name[s["view"][0]].visit == v
        name, box = s["view"] if found else (s["frame"], None)
        picture = Image.fromarray(by_name[name].images()[0])
        camera(page, picture, [[*box, "A"]] if box else [], x + 8, y + 8, wide - 16)
        y += 0.75 * (wide - 16) + 15
        page.text(x + 12, y, f"Visit {v + 1}", 17, INK, face="half")
        page.text(x + wide - 12, y + 2, since(by_name[name].t), 15, SOFT, "ra")
        words = ("found at " if found else "remembered at ") + "{:.2f}, {:.2f} m".format(*s["at"])
        page.text(x + 12, y + 24, words.replace("-", "−"), 15, SOFT)
    for x, y, *_ in cells[len(visits) :][:1]:
        page.head(x + 20, y + 18, f"ALL {len(steps):,} ANSWERS")
        for k, (number, words, color) in enumerate(counted(told)):
            page.ring(x + 28, y + 75 + 58 * k, 8, fill=color)
            page.text(x + 48, y + 74 + 58 * k, f"{number}", 34, INK, "lm", "half")
            page.text(x + 124, y + 78 + 58 * k, words, 19, SOFT, "lm")
    above = Above([f for f in frames if f.visit == 0], look)
    for f in [f for f in frames if f.visit == visits[-1]][::STRIDE]:
        above.add(f)
    picture, frame = Image.fromarray(above.image), by_name[steps[-1]["frame"]]
    wide = min(room[2] - 16, (room[3] - 16) / scale)
    at = room[0] + (room[2] - wide) / 2, room[1] + (room[3] - wide * scale) / 2
    from_above(page, above, picture, steps[-1], frame, *at, wide, False)
    strip(page, told, len(steps) - 1, 30, below + 26, 800, 20, 15)
    legend(page, 862, below + 16, 136, 14, 3)
    page.text(W - 24, page.size[1] - 24, SOURCE, 13, SOFT, "ra")
    saved(page, out.with_suffix(".jpg"), 1.5)


def main(config, data, room, thing, out, *only):
    tried = "robot_refit" in Path(config).parts  # other settings than those of the test
    config, data, out = read_config(Path(config)), Path(data), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if "again" in only:
        told = json.loads(out.with_suffix(".json").read_text())
    else:
        told = story(config, data, room, thing)
    if tried:
        told["note"] = f"{called(thing)}; weights from the other robot room, tried after the test"
    print(f"{room}, {thing}: {tally(told)}")
    if "picture" in only:
        return summary(told, data, out)
    if "again" not in only:
        out.with_suffix(".json").write_text(json.dumps(told), newline="\n")
    given(room, data, out)
    things(room, data, out)
    beside(room, data, out)
    summary(told, data, out)
    stills(told, data, out)
    clip(told, data, out)


def drawn(told, data, chosen, folder):
    """The pages of these moments, as files in order of time."""
    jobs = [(told, data, v, chosen, Path(folder)) for v in {s["visit"] for s in told["steps"]}]
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(pages, jobs))
    return [Path(folder) / f"{i:05}.jpg" for i in chosen]


def few(chosen, many=90):
    """About so many of them, in even steps, with the last one."""
    return [*chosen[:: max(1, len(chosen) // many)], chosen[-1]]


def clip(told, data, out):
    """OUT.mp4 with every moment worth showing, and OUT.webp with about 90 of them."""
    steps, by_name = told["steps"], frames_of(told, data)[1]
    with tempfile.TemporaryDirectory() as folder:
        files = drawn(told, data, moving(steps, by_name), folder)
        shown, file = video.Stored([*files, *[files[-1]] * 25]), out.with_suffix(".mp4")
        fps = 10 if len(files) < 700 else 20  # about a minute
        size = video.write(shown, file, fps, bitrate=1_000_000, wait=900)
        print(f"{file}: {len(files)} of {len(steps)} moments, {size / 1e6:.1f} MB")
        size = (960, 600)
        small = [p.resize(size, Image.Resampling.LANCZOS) for p in video.Stored(few(files))]
    video.webp(small, [200] * (len(small) - 1) + [3000], out.with_suffix(".webp"), 70)


if __name__ == "__main__":
    main(*sys.argv[1:])
