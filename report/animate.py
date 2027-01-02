"""The animation in the README: the replay in which new frames overturn a match (`psm overturn`).

Every number in it comes from the replay itself, step by step, as on the viewer's page. The last
picture asks the old question at its old time again, with all later frames present, and says that
the answer is the same; the script stops if it is not. Synthetic frames.
Usage: python report/animate.py
"""

import sys
from dataclasses import replace
from pathlib import Path

from PIL import Image
from viewer import collect

sys.path[:0] = [str(Path(__file__).parent.parent / "robot")]
import video  # noqa: E402
from look import BLUE, EDGE, GREY, HEAD, INK, LINE, RED, SKY, SOFT, Page  # noqa: E402

from psm.cli import OVERTURNED, read_config, settings_of  # noqa: E402
from psm.explain import words  # noqa: E402
from psm.io import read_jsonl, read_room  # noqa: E402
from psm.runner import answer_one  # noqa: E402
from psm.schema import parse_question  # noqa: E402
from psm.store import AsOfStore  # noqa: E402

OUT = Path("showcase/overturned.webp")
W, H = 1280, 800
CARDS = (
    (16, 68, 560, 424),
    (588, 68, 676, 196),
    (588, 276, 676, 216),
    (16, 504, 1248, 236),
)
COLOR = {"A": RED, "B": (30, 80, 230), "AB": (122, 42, 140), "": (238, 242, 247)}
STATE = {  # the colour of an answer, and its pale form for the row below the curve
    "same": (BLUE, (207, 224, 247)),
    "unknown": (GREY, (223, 229, 238)),
    "different": ((190, 110, 0), (251, 220, 176)),
}
LEFT, RIGHT, TOP, LOW = 78, 1244, 536, 690  # the curve


def chance(step):
    """That A and B are the same object, whichever way the best guess goes."""
    return step["confidence"] if step["guess"] == "same" else 1 - step["confidence"]


def says(step, limit):
    """What this replay shows while it gives this answer, in words."""
    if step["answer"] == "same":
        return ("Both sightings fit one object.",)
    if step["answer"] == "different":
        return ("Two racks stood side by side in visit 1, and both have", "been found again.")
    words = f"The best explanation is now: two racks. Its chance is {1 - chance(step):.0%};"
    return (words, f"it is said only from {limit:.0%} on.")


def frame(page, x, y, wide, shown, picture, letters):
    """A camera picture. `letters`: what each box shows, in the order of the boxes."""
    scale, high = wide / shown.width, max(13, wide / 25)
    page.paste(shown, x, y, wide, scale * shown.height, 9)
    for box, letter in zip(picture["boxes"], letters, strict=True):
        at = [x + scale * box[0], y + scale * box[1], x + scale * box[2], y + scale * box[3]]
        at = [max(at[0], x + 1), max(at[1], y + 1), min(at[2], x + wide - 1), at[3]]
        page.box(at, 3, outline=COLOR[letter], width=high / 6 if letter else 1.2)
    for box, letter in zip(picture["boxes"], letters, strict=True):
        if letter:
            name = {"AB": "A = B"}.get(letter, letter)
            at = x + scale * box[0], max(y, y + scale * box[1] - high)
            page.tag(*at, name, COLOR[letter], high)


def draw(found, images, i, note):
    """The page after step i."""
    page, steps, step = Page(W, H, CARDS), found["steps"], found["steps"][i]
    page.title(
        "“Do A and B show the same object?”", "Asked again after every picture of a second visit."
    )
    page.text(W - 24, HEAD / 2, "new evidence overturns a match", 15, SKY, "rm", "half")
    picture = found["pictures"][step["frame"]]
    frame(page, 24, 76, 544, images[step["frame"]], picture, step["taken"])
    words = f"newest picture: visit {step['visit'] + 1}, t = {step['t']:.1f} s"
    page.glass(32, 450, words, 15)
    for k, (letter, name) in enumerate(found["refs"].items()):
        x, picture = 596 + 330 * k, found["pictures"][name]
        boxes = [b[4] for b in picture["boxes"]]
        frame(page, x, 76, 240, images[name], picture, boxes)
        page.text(x + 250, 82, letter, 30, COLOR[letter], face="bold")
        page.text(x + 250, 122, "boxed in", 14, SOFT)
        visit = 1 + (picture["t"] >= steps[0]["t"])
        page.text(x + 250, 140, f"visit {visit}", 14, INK, face="half")
        page.text(x + 250, 162, f"{picture['t']:.1f} s", 14, SOFT)
    color, _ = STATE[step["answer"]]
    page.head(608, 290, "ANSWER")
    page.text(608, 306, step["answer"], 46, color, face="bold")
    share = chance(step)
    page.text(1244, 290, f"{share:.0%}", 30, INK, "ra", "half")
    page.text(1244, 330, "chance that they are the same", 14, SOFT, "ra")
    for k, row in enumerate(says(step, found["threshold"])):
        page.text(608, 380 + 24 * k, row, 18)
    page.meter(608, 450, 636, share, color, 12, found["threshold"])
    at = 608 + 636 * (1 - found["threshold"])
    page.line([(at, 445), (at, 467)], INK, 2)
    page.text(1244, 470, f"“same” needs {found['threshold']:.0%} or more", 12, SOFT, "ra")
    page.text(608, 470, f"“different” needs {1 - found['threshold']:.0%} or less", 12, SOFT)

    first, last, limit = steps[0]["t"], steps[-1]["t"], found["threshold"]
    across = lambda t: LEFT + (t - first) / (last - first) * (RIGHT - LEFT)  # noqa: E731
    up = lambda v: LOW - v * (LOW - TOP)  # noqa: E731
    page.head(32, 512, "CHANCE THAT A AND B ARE THE SAME, AFTER EVERY PICTURE")
    for v in (0, 0.5, 1):
        page.line([(LEFT, up(v)), (RIGHT, up(v))], LINE, 1)
        page.text(LEFT - 10, up(v), f"{v:.0%}", 13, SOFT, "rm")
    for v, rule, anchor in (
        (limit, f"“same” needs {limit:.0%} or more", "rd"),
        (1 - limit, f"“different” needs {1 - limit:.0%} or less", "la"),
    ):
        for x in range(LEFT, RIGHT, 12):
            page.line([(x, up(v)), (x + 6, up(v))], GREY, 1.2)
        x = RIGHT if anchor == "rd" else LEFT
        page.text(x, up(v) + (-3 if v == limit else 3), rule, 13, SOFT, anchor)
    start = 0
    page.box([LEFT, LOW + 12, RIGHT, LOW + 36], 7, fill=(240, 244, 250))
    for k in range(1, i + 2):
        if k == i + 1 or steps[k]["answer"] != steps[start]["answer"]:
            a, b = across(steps[start]["t"]), across(steps[min(k, i)]["t"])
            if b - a > 4:
                said = steps[start]["answer"]
                page.box([a, LOW + 12, b - 2, LOW + 36], 7, fill=STATE[said][1])
                if b - a > 90:
                    page.text((a + b) / 2, LOW + 24, said, 14, INK, "mm", "half")
            start = k
    points = [(across(s["t"]), up(chance(s))) for s in steps[: i + 1]]
    if len(points) > 1:
        page.veil([(LEFT, LOW), *points, (points[-1][0], LOW)], BLUE, 0.12)
        page.line(points, BLUE, 3)
    page.ring(*points[-1], 8, fill=BLUE, outline="white", width=2.5)
    if note:
        page.chip(W / 2 - page.long(note, 16, "half") / 2 - 10, 753, note, (20, 110, 78), 16)
    else:
        page.text(24, 758, "Replay it: uv run psm overturn", 14, SOFT)
        page.text(W - 24, 758, "a synthetic room", 14, SOFT, "ra")
    page.line([(16, 747), (1264, 747)], EDGE, 1)
    return page.done()


def pages():
    """Every picture of the animation, and for how many milliseconds it is shown."""
    config = read_config(OVERTURNED / "config.yaml")
    found, settings = collect(config, OVERTURNED, "overturned"), settings_of(config)
    question = parse_question(read_jsonl(OVERTURNED / "queries.jsonl")[0])
    log = read_room(OVERTURNED / "obs" / question.room)[0]
    frames = AsOfStore(log).view(float("inf")).frames
    images = {f.frame_id: Image.fromarray(f.images()[0]) for f in frames}
    steps = found["steps"]
    peak = max(
        range(len(steps)), key=lambda i: steps[i]["confidence"] * (steps[i]["answer"] == "same")
    )
    old = answer_one("ours", log, replace(question, t=steps[peak]["t"]), settings)
    if (words(old.value), round(old.confidence, 3)) != (
        steps[peak]["answer"],
        steps[peak]["confidence"],
    ):
        raise SystemExit("FAILED: the old question no longer gives its old answer")
    note = f"Asked again for t = {steps[peak]['t']:.1f} s, with every later picture known: still "
    note += f"“{words(old.value)}”, {old.confidence:.0%}. The past does not change."
    out = []
    for i, step in enumerate(steps):
        turn = i == 0 or step["answer"] != steps[i - 1]["answer"]
        out.append((draw(found, images, i, ""), 1800 if turn or i == peak else 380))
    out[-1] = out[-1][0], 1600
    return [*out, (draw(found, images, len(steps) - 1, note), 5500)]


def main():
    shown = pages()
    small = [p.resize((960, 600), Image.Resampling.LANCZOS) for p, _ in shown]
    video.webp(small, [wait for _, wait in shown], OUT, 80)


if __name__ == "__main__":
    main()
