"""The project in a bit over two minutes, as one video: a robot, a decision, the method, results.

    python report/film.py [OUT.mp4 [SCENE ...]]       needs the robot's recordings (robot/run.sh)

Nothing is typed by hand that was measured: charts and numbers come from the functions that build
the report, the scenes of the robot from robot/show.py and robot/decide.py. No sound; every scene
says in words what it shows. Also written as OUT.webp, which GitHub plays inside a page.
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path[:0] = [str(Path(__file__).parent), "robot"]
import animate  # noqa: E402
import build  # noqa: E402
import decide  # noqa: E402
import show  # noqa: E402
import shown  # noqa: E402
import video  # noqa: E402
from look import BLUE, FINE, GREEN, GREY, INK, NAVY, RED, SKY, SOFT, Page, mix, slope  # noqa: E402

from psm.io import read_room  # noqa: E402
from psm.store import AsOfStore  # noqa: E402

OUT, FPS = Path("showcase/film.mp4"), 10
ROBOT = Path("showcase/robot_mug")  # what robot/show.py and robot/decide.py wrote
ROOMS = Path("data/robot/rooms")
CLIP = Path("data_robot/obs/robot_kitchen")  # a few pictures of every visit, robot/replay.py
WIDE, HIGH, BAND = 1280, 800, 60
LOOK = "body{margin:0;background:#fff} svg{display:block}"


def drawn(svg, wide):
    """A drawing of the report as a picture, `wide` pixels wide, twice as fine."""
    w, h = (float(v) for v in re.search(r'viewBox="([^"]+)"', svg)[1].split()[2:])
    high = round(wide * h / w)
    with tempfile.TemporaryDirectory() as folder:
        page, out = Path(folder) / "page.html", Path(folder) / "page.png"
        page.write_text(
            f"<!doctype html><meta charset=utf-8><style>{LOOK}</style>"
            f'<div style="width:{wide}px">{svg}</div>',
            encoding="utf-8",
        )
        options = ["--headless", "--disable-gpu", "--hide-scrollbars"]
        options += [f"--force-device-scale-factor={FINE}", f"--window-size={wide},{high}"]
        browser = next(p for p in video.CHROME if Path(p).exists())
        command = [browser, *options, f"--screenshot={out}", page.as_uri()]
        subprocess.run(command, check=True, capture_output=True)
        return Image.open(out).convert("RGB")


def put(page, picture, x, y, wide, radius=0):
    """A picture on the page; returns its height there."""
    high = wide * picture.height / picture.width
    page.paste(picture, x, y, wide, high, radius)
    return high


def titled(title, words="", cards=()):
    page = Page(WIDE, HIGH, cards)
    page.title(title, words)
    return page


def said(page, *rows):
    """The sentence that says what the scene shows, in a band at the foot."""
    high = BAND if len(rows) == 1 else 34 + 27 * len(rows)
    page.box([0, HIGH - high, WIDE, HIGH], fill=NAVY)
    for k, row in enumerate(rows):
        y = HIGH - high / 2 + 27 * (k - (len(rows) - 1) / 2)
        page.text(WIDE / 2, y, row, 20, "white", "mm")
    return page


def cover():
    """A dark page for the beginning and the end."""
    page = Page(WIDE, HIGH, head=0)
    page.image.paste(slope(FINE * WIDE, FINE * HIGH), (0, 0))
    return page


def cuttings(thing="025_mug", room="robot_kitchen"):
    """A thing in every visit, where its picture is largest."""
    best, by_name = show.largest(room, ROOMS), show.frames_of({"room": room}, ROOMS)[1]
    best = [best[k] for k in sorted(k for k in best if k[0] == thing)]
    return [
        show.crop(Image.fromarray(by_name[name].images()[0]), box, room=0.1) for name, box in best
    ]


def opening():
    page = cover()
    page.text(80, 150, "Persistent spatial memory", 58, "white", face="half")
    page.text(
        82, 244, "A camera visits a room several times. Things are moved in between.", 25, SKY
    )
    page.text(82, 282, "Is this the same thing as before? Where is it now?", 25, SKY)
    size, step = 184, 232
    page.line([(82 + size / 2, 590), (82 + size / 2 + 4 * step, 590)], (88, 138, 200), 3)
    for k, cut in enumerate(cuttings()):
        x = 82 + step * k
        page.paste(cut, x, 372, size, size, 14)
        page.ring(x + size / 2, 590, 9, fill="white")
        page.text(x + size / 2, 608, f"visit {k + 1}", 18, SKY, "ma")
    words = "If the pictures cannot settle it, the answer is “unknown”."
    page.text(82, 690, words, 24, "white", face="half")
    return [(page, 6)]


def alike():
    """The example of the report's first page, picture by picture."""
    found = [
        [build.example("Same object?", n, k) for k in ("Answer", "Confidence")] for n in (0, 1)
    ]
    rows = [
        ("Visit 1", "Bin A stands beside a rack.", "", GREY),
        ("Visit 2", "A bin, B. Is it A? The place where A stood is not in view.", found[0], GREY),
        (
            f"{build.example_gap()} seconds later",
            "Two bins are in view, one of them where A stood.",
            found[1],
            GREEN,
        ),
    ]
    out = []
    for n in range(3):
        cards = [(16 + 420 * k, 72, 408, 560) for k in range(n + 1)]
        page = titled("Two things that look the same", "The hard case, in a synthetic room", cards)
        for k in range(n + 1):
            left, (head, words, answer, color) = 24 + 420 * k, rows[k]
            put(page, Image.open(f"report/figures/example_{k + 1}.jpg"), left, 80, 392, 9)
            page.text(left + 8, 388, head, 22, INK, face="half")
            for i, line in enumerate(wrapped(page, words, 18, 372)):
                page.text(left + 8, 422 + 26 * i, line, 18, SOFT)
            if answer:
                page.head(left + 8, 522, "SAME OBJECT?")
                page.text(left + 8, 540, answer[0], 40, color, face="bold")
                page.text(left + 376, 556, f"{answer[1]} sure", 20, INK, "ra", "half")
        words = "Only the pictures seen so far may be used. So it waits, until one settles it."
        out.append((said(page, words), 3.5 if n == 0 else 5.5))
    return out


def poster(out):
    """The first picture with a sign that it can be played, for the pages that link to the film."""
    page, x, y = opening()[0][0], 1144, 140
    page.ring(x, y, 62, fill="white")
    page.pen.polygon(
        [(FINE * (x + a), FINE * (y + b)) for a, b in ((-18, -30), (-18, 30), (34, 0))], BLUE
    )
    page.done().save(out, quality=90, subsampling=0)


def wrapped(page, words, size, wide):
    """The words in rows that fit."""
    rows = [""]
    for word in words.split():
        longer = f"{rows[-1]} {word}".strip()
        if page.long(longer, size) > wide:
            rows.append(word)
        else:
            rows[-1] = longer
    return rows


def visits():
    """The robot's pictures of all visits side by side: what has changed?"""
    frames = AsOfStore(read_room(CLIP)[0]).view(float("inf")).frames
    rows = [[f for f in frames if f.visit == v] for v in sorted({f.visit for f in frames})]
    count = max(map(len, rows))
    return [(show.abreast(rows, n / (count - 1)), 0.8) for n in range(count)]


def things():
    """Every thing once per visit: the same mug, dark and bright, from the front and the side."""
    page = Page(WIDE, HIGH)
    put(page, Image.open(ROBOT.with_name(f"{ROBOT.name}_things.jpg")), 0, 0, WIDE)
    words = "The mug, for example: upside down in visit 1, in the dark in visit 2."
    return [(said(page, words), 7)]


def robot():
    """The real recording: the summary, then the short clip."""
    told = json.loads(ROBOT.with_suffix(".json").read_text())
    steps, page = told["steps"], Page(WIDE, HIGH, head=0)
    whole = Image.open(ROBOT.with_suffix(".jpg"))
    wide = (HIGH - BAND) * whole.width / whole.height
    put(page, whole, (WIDE - wide) / 2, 0, wide)
    many, minutes = steps[-1]["visit"] + 1, steps[-1]["t"] / 60
    words = f"{many} visits in {minutes:.0f} minutes. In visit 4 it takes a red bowl for the mug, "
    said(page, words + "and has the mug again at the end.")
    with tempfile.TemporaryDirectory() as folder:
        chosen = show.few(show.moving(steps, show.frames_of(told, ROOMS)[1]))
        clip = [p.copy() for p in video.Stored(show.drawn(told, ROOMS, chosen, folder))]
    return [(page, 7), *((p, 0.2) for p in clip[:-1]), (clip[-1], 3)]


def verdict(d, first):
    """Whether a decision is right; if not, what spoke for the wrong thing more than for A."""
    if d["right"]:
        return "Here it is right."
    taken = d["candidates"][0]
    mine = next(c for c in d["candidates"] if c["really"] == first[0]["really"])
    why = {"distance": "is nearer", "colours": "is closer in colour"}
    why = [w for k, w in why.items() if taken["parts"][k] > mine["parts"][k]]
    words = f"Here it is wrong: it takes the {show.called(mine['really'])} for the "
    return words + f"{show.called(taken['really'])}, which {' and '.join(why)}."


def decision():
    base = ROBOT.name + "_decisions"
    whole = Image.open(ROBOT.with_name(f"{base}.jpg")).convert("RGB")
    found = json.loads(ROBOT.with_name(f"{base}.json").read_text())["decisions"]
    out = []
    for n, d in enumerate(found[:2]):
        page = titled("How a decision is taken", "What speaks for and against, added up")
        page.text(40, 92, "Every earlier thing is a candidate.", 27, INK, face="half")
        words = f"{d['compared']} are compared. {d['explanations']} explanations of what belongs "
        page.text(40, 136, words + "together are weighed, not only this pair.", 21, SOFT)
        top = decide.TOP + decide.STEP * n - 8
        put(page, whole.crop((0, top, whole.width, top + decide.HIGH + 16)), 0, 200, WIDE)
        words = "The method is given no names and no labels; they are written here for you."
        page.text(40, 606, words, 18, SOFT)
        out.append((said(page, verdict(d, found[0]["candidates"])), 8))
    return out


def method():
    page = titled("How it works", "", [(190, 72, 900, 646)])
    put(page, drawn(shown.architecture(), 1032), 204, 84, 872)
    words = "No learned look: two identical bins look the same to any network. "
    return [(said(page, words + "Runs on a laptop CPU."), 9)]


def overturned():
    return [(p, max(0.5, wait / 1000)) for p, wait in animate.pages()]


def results():
    page = titled("Results", "The final test, run once, in rooms that no version had used before", [
        (16, 72, 1248, 570),
    ])  # fmt: skip
    put(page, drawn(shown.result(), 1200), 40, 92, 1200)
    ahead = build.lead(build.RUNS / build.REAL / "compare.txt", "persistence_map")
    return [
        (
            said(
                page,
                f"First in real and in synthetic rooms. In real rooms the next best map is {ahead} "
                "behind (95% interval).",
                "The two maps follow the published rules of HiPer and ConceptGraphs; they are not "
                "those systems.",
            ),
            10,
        )
    ]


def on_the_robot():
    """Both rooms: as submitted, and tried after the test (robot/refit.py): with what the other
    robot room teaches, and with a learned look as well."""
    cards = [(16, 72, 618, 560), (646, 72, 618, 560)]
    page = titled(
        "And on the robot’s recordings?", "Best guess right, of 120 questions in each room", cards
    )
    for k, (room, name) in enumerate((("kitchen", "Kitchen"), ("living", "Living area"))):
        left = 36 + 630 * k
        page.text(left, 84, name, 24, INK, face="half")
        for n, system in enumerate(build.FOUR):
            top, color = 126 + 108 * n, BLUE if system == "ours" else GREY
            page.text(left, top, re.sub("<.*?>", "", build.label(system)), 18, INK)
            for m, settings in enumerate(("main", "refit", "looks")):
                right = int(build.robot(room, system, "right", settings, "{0}"))
                y = top + 25 + 24 * m
                page.box([left, y, left + 4.3 * right, y + 20], 5, fill=pale(color, m))
                page.text(left + 4.3 * right + 8, y + 10, str(right), 17, INK, "lm", "half")
    for left, m, words in (
        (36, 0, "as submitted, run once"),
        (244, 1, "after the test: learned in the other robot room"),
        (666, 2, "after the test: and with a learned look (DINOv2)"),
    ):
        page.box([left, 585, left + 24, 603], 5, fill=pale(BLUE, m))
        page.text(left + 31, 594, words, 16, INK, "lm")
    return [
        (
            said(
                page,
                "As submitted it is not better here. Most things are carried around, and it had "
                "learned in rooms where most things stay.",
                "With weights from a similar room and a learned look: "
                f"{build.both('ours', 'looks')} of 120.",
            ),
            13,
        )
    ]


def pale(color, step):
    """The colour, and two lighter steps of it."""
    return mix(color, (255, 255, 255), (0, 0.45, 0.72)[step])


def limits():
    usual, detector = (build.ours_with(k, "At 80%") for k in ("usual", "detector"))
    sides = build.pct(build.SYNTHETIC, "ours", "selective_accuracy", "left_right")
    missed = build.pct(build.REAL, "ours", "missed_answers")
    robot = [build.both("ours", settings) for settings in ("looks", "main")]
    told = (
        (
            "Another kind of room needs new weights, and a learned look",
            f"With both, {robot[0]} of 120 are right in the robot’s rooms, not {robot[1]}.",
        ),
        (
            "Boxes from a real detector",
            f"On development rooms it falls from {usual} to {detector}, "
            "and its lead is no longer clear.",
        ),
        (
            "“Left or right” is answered too boldly",
            f"In synthetic rooms {sides} of these answers are right; 90% was asked for.",
        ),
        (
            "Often too careful",
            f"In real rooms {missed} of the questions that could be answered stay “unknown”.",
        ),
    )
    page = titled("What it cannot do yet", "", [(16, 84 + 174 * n, 1248, 158) for n in range(4)])
    for n, (head, words) in enumerate(told):
        page.ring(72, 163 + 174 * n, 24, fill=RED)
        page.text(72, 162 + 174 * n, str(n + 1), 24, "white", "mm", "bold")
        page.text(122, 122 + 174 * n, head, 27, INK, face="half")
        page.text(122, 170 + 174 * n, words, 21, SOFT)
    return [(page, 9)]


def closing():
    page = cover()
    page.text(80, 92, "Try it", 50, "white", face="half")
    page.text(82, 172, "On a laptop, without downloads beyond the pinned packages", 23, SKY)
    for n, (command, words) in enumerate(
        (
            ("uv sync --locked", "installs it"),
            ("uv run psm replay --small", "answers a small clip again and compares every answer"),
            ("uv run python robot/replay.py", "the same with pictures of the real robot"),
            ("uv run python report/ask.py", "a page: choose a moment, click two boxes, ask"),
        )
    ):
        top = 244 + 92 * n
        page.box([80, top, 560, top + 62], 12, fill=(20, 56, 106), outline=(88, 138, 200), width=1)
        page.text(104, top + 30, command, 23, "white", "lm", "half")
        page.text(590, top + 30, words, 21, SKY, "lm")
    page.text(82, 660, "All numbers, limits and failures: report/report.pdf", 23, "white")
    return [(page, 7)]


PARTS = {  # of the film, with their scenes
    "The question": (opening, visits, things),
    "A real robot": (robot,),
    "How a decision is taken": (decision,),
    "Look-alikes": (alike,),
    "New pictures overturn a match": (overturned,),
    "The method": (method,),
    "Results": (results, on_the_robot),
    "Limits": (limits,),
    "Try it": (closing,),
}


def jumps(starts, page=Path("showcase/index.html")):
    """The buttons of the gallery that jump to a part of the film."""
    rows = [
        f'    <button data-at="{at:g}"><b>{at // 60:.0f}:{int(at % 60):02}</b>{name}</button>\n'
        for name, at in starts.items()
    ]
    before, rest = page.read_text(encoding="utf-8").split("<!--parts-->\n")
    after = rest.split("<!--/parts-->")[1]
    text = f"{before}<!--parts-->\n{''.join(rows)}    <!--/parts-->{after}"
    page.write_text(text, encoding="utf-8", newline="\n")


def main(out=OUT, *only):
    shown_, starts, out = [], {}, Path(out)
    for part, scenes in PARTS.items():
        starts[part] = sum(many for _, many in shown_) / FPS
        for scene in [s for s in scenes if not only or s.__name__ in only]:
            for page, seconds in scene():
                picture = page if isinstance(page, Image.Image) else page.done()
                shown_.append((picture, max(1, round(FPS * seconds))))
    pictures = [p for p, many in shown_ for _ in range(many)]
    size = video.write(pictures, out, FPS, bitrate=540_000, wait=900)
    print(f"{out}: {len(pictures) / FPS:.0f} s, {size / 1e6:.1f} MB")
    small = [p.resize((960, 600), Image.Resampling.LANCZOS) for p, _ in shown_]
    video.webp(small, [1000 * many // FPS for _, many in shown_], out.with_suffix(".webp"), 72)
    poster(out.with_suffix(".jpg"))
    if out == OUT and not only:
        jumps(starts)


if __name__ == "__main__":
    main(*sys.argv[1:])
