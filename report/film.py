"""The project in a bit over two minutes, as one video: a robot, a decision, the method, results.

    python report/film.py [OUT.mp4]        needs the robot's pictures, ROBOT and CLIP below

Nothing is typed by hand that was measured: charts and numbers come from the functions that build
the report, the scenes of the robot from robot/show.py and robot/decide.py. No sound; every scene
says in words what it shows.
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageSequence

sys.path[:0] = [str(Path(__file__).parent), "robot"]
import build  # noqa: E402
import shown  # noqa: E402
import video  # noqa: E402
from decide import HIGH as HIGH_ONE  # noqa: E402
from show import FINE, INK, SOFT, Page, abreast, called  # noqa: E402

from psm.io import read_room  # noqa: E402
from psm.store import AsOfStore  # noqa: E402

OUT, FPS = Path("showcase/film.mp4"), 10
ROBOT = Path("showcase/robot_mug")  # what robot/show.py and robot/decide.py wrote
CLIP = Path("data_robot/obs/robot_kitchen")  # a few pictures of every visit, robot/replay.py
BLUE, BAND, GREY = (11, 61, 116), (238, 244, 251), (128, 136, 148)
WIDE, HIGH = 1280, 800
LOOK = "body{margin:0;background:#fff} svg{display:block} text{font-family:'Segoe UI',Arial}"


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


def put(page, picture, x, y, wide):
    """A picture on the page; returns its height there."""
    high = wide * picture.height / picture.width
    size = round(FINE * wide), round(FINE * high)
    fine = picture.convert("RGB").resize(size, Image.Resampling.LANCZOS)
    page.image.paste(fine, (round(FINE * x), round(FINE * y)))
    return high


def titled(title, words=""):
    page = Page(WIDE, HIGH)
    page.text(48, 34, title, 32, BLUE)
    page.text(48, 82, words, 20, SOFT)
    return page


def said(page, words, y=724):
    """The sentence that says what the scene shows, in a band at the foot."""
    page.box([0, y, WIDE, HIGH], fill=BAND)
    for k, row in enumerate(words.split("\n")):
        page.text(48, y + 14 + 27 * k, row, 20, INK)
    return page


def opening():
    page, x = Page(WIDE, HIGH), WIDE / 2
    page.text(x, 270, "Persistent spatial memory", 54, BLUE, "mm")
    page.text(x, 350, "A camera visits a room several times.", 27, INK, "mm")
    page.text(x, 390, "Is this the same thing as before? Where is it now?", 27, INK, "mm")
    words = "If the pictures cannot settle it, the answer is “unknown”."
    page.text(x, 470, words, 21, SOFT, "mm")
    return [(page, 4.5)]


def alike():
    """The example of the report's first page, picture by picture."""
    hard = "The hard case. Only the pictures seen so far may be used. A synthetic room."
    found = [
        "“{}”  ({}).".format(
            *(build.example("Same object?", n, k) for k in ("Answer", "Confidence"))
        )
        for n in (0, 1)
    ]
    words = [
        "Visit 1.  Bin A stands beside a rack.",
        f"Visit 2.  A bin, B. Is it A? The place where A stood is not in view:  {found[0]}",
        f"{build.example_gap()} seconds later two bins are in view, one of them where A stood:  "
        + found[1],
    ]
    out = []
    for n in range(3):
        page = titled("Two things that look the same", hard)
        for k in range(n + 1):
            put(page, Image.open(f"report/figures/example_{k + 1}.jpg"), 48 + 398 * k, 190, 386)
            page.text(48, 520 + 44 * k, words[k], 21, INK if k == n else SOFT)
        out.append((page, 3.5 if n == 0 else 5))
    return out


def visits():
    """The robot's pictures of all visits side by side: what has changed?"""
    frames = AsOfStore(read_room(CLIP)[0]).view(float("inf")).frames
    rows = [[f for f in frames if f.visit == v] for v in sorted({f.visit for f in frames})]
    count = max(map(len, rows))
    return [(abreast(rows, n / (count - 1)), 0.8) for n in range(count)]


def things():
    """Every thing once per visit: the same mug, dark and bright, from the front and the side."""
    page = Page(WIDE, HIGH)
    sheet = Image.open(ROBOT.with_name(f"{ROBOT.name}_things.jpg"))
    put(page, sheet, (WIDE - sheet.width) / 2, (HIGH - sheet.height) / 2, sheet.width)
    return [(page, 7)]


def robot():
    """The real recording: the summary, then the short clip."""
    steps = json.loads(ROBOT.with_suffix(".json").read_text())["steps"]
    source = "Public recordings, not made for this project: ObChange, TU Wien, CC BY 4.0"
    page = titled("What the memory says, picture by picture", source)
    put(page, Image.open(ROBOT.with_suffix(".jpg")), 40, 130, 1200)
    many, minutes = steps[-1]["visit"] + 1, steps[-1]["t"] / 60
    words = f"{many} visits in {minutes:.0f} minutes. After every picture: where was the mug, A, "
    words += "last seen?\nRed below the bar: the answer is wrong. It takes a red bowl for the mug, "
    said(page, words + "and has the mug again at the end.")
    clip = ImageSequence.Iterator(Image.open(ROBOT.with_suffix(".webp")))
    clip = [p.convert("RGB").resize((WIDE, HIGH), Image.Resampling.LANCZOS) for p in clip]
    return [(page, 7), *((p, 0.2) for p in clip[:-1]), (clip[-1], 3)]


def verdict(d, first):
    """Whether a decision is right; if not, what spoke for the wrong thing more than for A."""
    if d["right"]:
        return "Here it is right."
    taken = d["candidates"][0]
    mine = next(c for c in d["candidates"] if c["really"] == first[0]["really"])
    why = {"distance": "is nearer", "colours": "is closer in colour"}
    why = [w for k, w in why.items() if taken["parts"][k] > mine["parts"][k]]
    words = f"Here it is wrong: it takes the {called(mine['really'])} for the "
    return words + f"{called(taken['really'])}, which {' and '.join(why)}."


def decision():
    base = ROBOT.name + "_decisions"
    whole = Image.open(ROBOT.with_name(f"{base}.jpg")).convert("RGB")
    found = json.loads(ROBOT.with_name(f"{base}.json").read_text())["decisions"]
    out = []
    for n, d in enumerate(found[:2]):
        words = "Every earlier thing is a candidate. What speaks for and against each is added up."
        page = titled("How a decision is taken", words)
        put(page, whole.crop((0, HIGH_ONE * n, whole.width, HIGH_ONE * (n + 1))), 0, 180, WIDE)
        words = f"{d['compared']} earlier things are compared. "
        words += f"{d['explanations']} explanations of all places together are weighed, "
        words += "not only this pair.\n"
        said(page, words + verdict(d, found[0]["candidates"]))
        out.append((page, 8))
    return out


def method():
    page = titled("How it works")
    put(page, drawn(shown.architecture(), 860), 210, 98, 860)
    words = "No learned embedding: two identical bins look the same to any network. "
    words += "What counts is colour, size, place and time.\n"
    said(page, words + "Runs on a laptop CPU, without a neural network.")
    return [(page, 9)]


def overturned():
    out, clip = [], Image.open("report/figures/overturn.gif")
    for n, p in enumerate(ImageSequence.Iterator(clip)):
        words = "And an old question, asked again, still gets its old answer. A synthetic room."
        page = titled("New pictures can overturn a match", words)
        put(page, p.convert("RGB"), 140, 128, 1000)
        out.append((page, min(2.5, p.info.get("duration", 330) / 1000) if n else 1.5))
    return out


def results():
    page = titled("Results", "Final test, run once, in rooms that no version had used before")
    put(page, drawn(shown.result(), 1184), 48, 150, 1184)
    ahead = build.lead(build.RUNS / build.REAL / "compare.txt", "persistence_map")
    words = "First in real and in synthetic rooms. On real rooms the strongest rival is "
    words += f"{ahead} behind.\n"
    words += "In brackets: 95% intervals. The two maps follow the published rules of HiPer and "
    said(page, words + "ConceptGraphs; they are not those systems.")
    return [(page, 10)]


def on_the_robot():
    """Both rooms: as submitted, and tried after the test (robot/refit.py): with what the other
    robot room teaches, and with a learned look as well."""
    page = titled(
        "And on the robot’s recordings?",
        "Best guess right, of 120 questions in each room. Dark: run once, with everything frozen.",
    )
    for k, (room, name) in enumerate((("kitchen", "Kitchen"), ("living", "Living area"))):
        left = 48 + 610 * k
        page.text(left, 140, name, 24, INK)
        for n, system in enumerate(build.FOUR):
            top, color = 182 + 116 * n, BLUE if system == "ours" else GREY
            page.text(left, top, re.sub("<.*?>", "", build.label(system)), 18, INK)
            for m, settings in enumerate(("main", "refit", "looks")):
                right = int(build.robot(room, system, "right", settings, "{0}"))
                y = top + 25 + 27 * m
                page.box([left, y, left + 4 * right, y + 23], fill=pale(color, m))
                page.text(left + 4 * right + 8, y + 12, str(right), 18, INK, "lm")
    for left, m, words in (
        (48, 0, "as submitted"),
        (208, 1, "after the test: learned in the other robot room"),
        (636, 2, "after the test: and with a learned look (DINOv2)"),
    ):
        page.box([left, 660, left + 26, 680], fill=pale(BLUE, m))
        page.text(left + 34, 670, words, 18, INK, "lm")
    words = "Here it is not better than the simple methods. Most things are carried around between "
    words += (
        "visits,\nand it had learned in rooms where most things stay. With weights from a similar "
    )
    said(page, words + f"room and a learned look: {build.both('ours', 'looks')}.")
    return [(page, 13)]


def pale(color, step):
    """The colour, and two lighter steps of it."""
    return tuple(round(v + (255 - v) * (0, 0.45, 0.72)[step]) for v in color)


def limits():
    page = titled("What it cannot do yet")
    usual, detector = (build.ours_with(k, "At 80%") for k in ("usual", "detector"))
    sides = build.pct(build.SYNTHETIC, "ours", "selective_accuracy", "left_right")
    missed = build.pct(build.REAL, "ours", "missed_answers")
    robot = [build.both("ours", settings) for settings in ("looks", "main")]
    for n, (head, words) in enumerate(
        (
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
    ):
        page.text(48, 170 + 122 * n, head, 26, INK)
        page.text(48, 210 + 122 * n, words, 21, SOFT)
    return [(page, 8)]


def closing():
    page = titled("Try it", "On a laptop, without downloads beyond the pinned packages")
    for n, (command, words) in enumerate(
        (
            ("uv sync --locked", "installs it"),
            ("uv run psm replay --small", "answers a small clip again and compares every answer"),
            ("uv run python robot/replay.py", "the same with pictures of the real robot"),
            ("uv run psm serve", "a page: choose a moment, click two boxes, ask"),
        )
    ):
        page.box([48, 180 + 92 * n, 560, 232 + 92 * n], fill=BAND)
        page.text(66, 206 + 92 * n, command, 21, INK, "lm")
        page.text(590, 206 + 92 * n, words, 20, SOFT, "lm")
    page.text(48, 610, "All numbers, limits and failures: report/report.pdf", 21, INK)
    page.text(48, 648, "The same work as a paper of ten pages: ieee_paper/paper.pdf", 21, INK)
    return [(page, 6)]


SCENES = (
    opening,
    visits,
    things,
    robot,
    decision,
    alike,
    overturned,
    method,
    results,
    on_the_robot,
    limits,
    closing,
)


def main(out=OUT, *only):
    pictures = []
    for scene in [s for s in SCENES if not only or s.__name__ in only]:
        for page, seconds in scene():
            picture = page if isinstance(page, Image.Image) else page.done()
            pictures += [picture] * max(1, round(FPS * seconds))
    size = video.write(pictures, Path(out), FPS, bitrate=700_000)
    print(f"{out}: {len(pictures) / FPS:.0f} s, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:])
