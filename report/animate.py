"""The animation in the README: the replay in which new frames overturn a match (`psm overturn`).

Every number in it comes from the replay itself, step by step, as on the viewer's page. The last
picture asks the old question at its old time again, with all later frames present, and says that
the answer is the same; the script stops if it is not. Synthetic frames.
Usage: python report/animate.py
"""

from dataclasses import replace
from pathlib import Path

from cases import BLUE, OTHER, RED
from PIL import Image, ImageDraw, ImageFont
from viewer import collect

from psm.cli import OVERTURNED, read_config, settings_of
from psm.explain import words
from psm.io import read_jsonl, read_room
from psm.runner import answer_one
from psm.schema import parse_question
from psm.store import AsOfStore

OUT = Path("report/figures/overturn.gif")
W, H, FINE = 840, 540, 2  # drawn twice as large, then made smaller
INK, SOFT, LINE, BOTH = (31, 41, 55), (107, 114, 128), (11, 61, 122), (128, 0, 160)
STRIP = {"same": (200, 218, 243), "unknown": (225, 229, 234), "different": (250, 222, 190)}
LEFT, RIGHT, TOP, LOW = 58, W - 20, 376, 482  # the curve
SAYS = {  # what this replay shows while it gives this answer, in words
    "same": ("Both sightings fit one object.",),
    "unknown": (
        "The best explanation is now: two racks.",
        "It is not trusted enough yet to say so.",
    ),
    "different": ("Two racks stood side by side in visit 1,", "and both have been found again."),
}


def chance(step):
    """That A and B are the same object, whichever way the best guess goes."""
    return step["confidence"] if step["guess"] == "same" else 1 - step["confidence"]


def font(size):
    return ImageFont.load_default(FINE * size)


class Page:
    def __init__(self):
        self.image = Image.new("RGB", (FINE * W, FINE * H), "white")
        self.pen = ImageDraw.Draw(self.image)

    def text(self, x, y, words, size=15, fill=INK, anchor="la"):
        self.pen.text((FINE * x, FINE * y), words, fill=fill, font=font(size), anchor=anchor)

    def line(self, points, fill, width=2):
        self.pen.line([(FINE * x, FINE * y) for x, y in points], fill=fill, width=FINE * width)

    def box(self, corners, **style):
        self.pen.rectangle([FINE * v for v in corners], **style)

    def frame(self, x, y, wide, shown, picture, letters):
        """A camera picture. `letters`: what each box shows, in the order of the boxes."""
        scale, size = wide / shown.width, [FINE * round(s * wide / shown.width) for s in shown.size]
        self.image.paste(shown.resize(size, Image.Resampling.LANCZOS), (FINE * x, FINE * y))
        for box, letter in zip(picture["boxes"], letters, strict=True):
            at = [x + scale * box[0], y + scale * box[1], x + scale * box[2], y + scale * box[3]]
            color = {"A": RED, "B": BLUE, "AB": BOTH}.get(letter, OTHER)
            self.box(at, outline=color, width=FINE * (3 if letter else 1))
            if letter:
                name = {"AB": "A = B"}.get(letter, letter)
                far = at[0] + (46 if letter == "AB" else 18)
                self.box([at[0], at[1], far, at[1] + 19], fill=color)
                self.text((at[0] + far) / 2, at[1] + 9.5, name, 13, "white", "mm")


def draw(found, images, i, note):
    """The page after step i."""
    page, steps, step = Page(), found["steps"], found["steps"][i]
    page.text(20, 14, found["question"], 19)
    page.text(20, 48, f"Newest frame, visit {step['visit'] + 1}, t = {step['t']:.1f}", 14, SOFT)
    page.frame(20, 70, 380, images[step["frame"]], found["pictures"][step["frame"]], step["taken"])
    for k, (letter, name) in enumerate(found["refs"].items()):
        x, picture = 424 + 202 * k, found["pictures"][name]
        page.text(x, 48, f"{letter}, boxed at t = {picture['t']:.1f}", 14, SOFT)
        page.frame(x, 70, 194, images[name], picture, [b[4] for b in picture["boxes"]])
    page.text(424, 232, step["answer"], 36)
    page.text(424, 280, f"chance that they are the same: {chance(step):.0%}", 16)
    for k, row in enumerate(SAYS[step["answer"]]):
        page.text(424, 308 + 20 * k, row, 14, SOFT)

    first, last, limit = steps[0]["t"], steps[-1]["t"], found["threshold"]
    across = lambda t: LEFT + (t - first) / (last - first) * (RIGHT - LEFT)  # noqa: E731
    up = lambda v: LOW - v * (LOW - TOP)  # noqa: E731
    for v in (0, 0.5, 1):
        page.line([(LEFT, up(v)), (RIGHT, up(v))], (229, 231, 235), 1)
        page.text(LEFT - 8, up(v), f"{v:.0%}", 12, SOFT, "rm")
    for v, rule, anchor in (
        (limit, "says “same” above", "ld"),
        (1 - limit, "“different” below", "la"),
    ):
        for x in range(LEFT, RIGHT, 10):
            page.line([(x, up(v)), (x + 5, up(v))], SOFT, 1)
        page.text(LEFT + 4, up(v) + (-2 if v == limit else 2), f"{rule} {v:.0%}", 12, SOFT, anchor)
    start = 0
    for k in range(1, i + 2):
        if k == i + 1 or steps[k]["answer"] != steps[start]["answer"]:
            a, b = across(steps[start]["t"]), across(steps[min(k, i)]["t"])
            if b - a > 4:
                fill = STRIP[steps[start]["answer"]]
                page.box([a, LOW + 8, b - 2, LOW + 26], fill=fill)
            if b - a > 70:
                page.text((a + b) / 2, LOW + 17, steps[start]["answer"], 12, INK, "mm")
            start = k
    points = [(across(s["t"]), up(chance(s))) for s in steps[: i + 1]]
    if len(points) > 1:
        page.line(points, LINE, 2)
    x, y = points[-1]
    page.pen.ellipse([FINE * v for v in (x - 5, y - 5, x + 5, y + 5)], fill=LINE)
    if note:
        page.box([0, H - 24, W, H], fill=(238, 244, 251))
        page.text(W / 2, H - 12, note, 13, INK, "mm")
    return page.image.resize((W, H), Image.Resampling.LANCZOS)


def few_colors(picture):
    """A small palette that always holds the colours with a meaning."""
    palette = picture.quantize(110).getpalette()[:330]
    for color in (RED, BLUE, BOTH, LINE, INK, SOFT, *STRIP.values(), (255, 255, 255)):
        palette += color
    table = Image.new("P", (1, 1))
    table.putpalette(palette)
    return picture.quantize(palette=table, dither=Image.Dither.NONE)


def main():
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
    note = f"Asked again for t = {steps[peak]['t']:.1f}, with every later frame known: still "
    note += f"“{words(old.value)}”, {old.confidence:.0%}. The past does not change."
    pages, wait = [], []
    for i, step in enumerate(steps):
        turn = i == 0 or step["answer"] != steps[i - 1]["answer"]
        pages.append(draw(found, images, i, ""))
        wait.append(1600 if turn or i == peak else 330)
    pages.append(draw(found, images, len(steps) - 1, note))
    wait[-1], wait = 1500, [*wait, 5000]
    pages = [few_colors(p) for p in pages]
    pages[0].save(OUT, save_all=True, append_images=pages[1:], duration=wait, loop=0, optimize=True)
    print(
        f"{OUT}: {len(pages)} pictures, {OUT.stat().st_size / 1e6:.1f} MB, {sum(wait) / 1000:.0f} s"
    )


if __name__ == "__main__":
    main()
