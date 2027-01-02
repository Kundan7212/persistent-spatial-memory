"""The matching space on real pictures, and how often its best match is the same thing.

    python robot/matching.py CONFIG DATA ROOM REFIT OUT.jpg OUT.txt

What a place looks like to the method: the shares of 29 colours on the visible surface. Their square
roots are a point in 29 dimensions, and the colour distance of the method is the straight distance
of two such points, divided by the root of 2: 0 is the same mix, 1 is nothing in common. The picture
shows all places of ROOM on the plane through these points that keeps most of their spread (PCA),
each as a cutting of the camera picture, moved apart a little where they would hide each other, and
below it the 29 shares of three of them.
Beside it, and in OUT.txt for every room of DATA: for each thing found again on a later visit, is
the earlier place that fits best a place of the same thing? By colour, by a learned look (DINOv2,
report/box_features.py; no part of the method), by nearness, by the whole score as submitted
(CONFIG), and with the weights from the other room (REFIT/ROOM.yaml, made by robot/refit.py).
Reads the truth, for the names and to count. Made after the run; it chooses and changes nothing.
"""

import colorsys
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from cues import places
from look import BLUE, EDGE, GREY, INK, LINE, NAVY, RED, SOFT, Page
from PIL import Image
from show import LAYOUTS, SOURCE, called, crop, framed, hue, whole

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
from box_features import FEATURES

from psm.cli import read_config, settings_of
from psm.io import read_room
from psm.memory.identity import Linker, MemorySettings, left_at
from psm.perception import GREYS, HUES, SATS

BY = {
    "colour": "By colour only",
    "learned": "By a learned look only (DINOv2)",
    "nearness": "By nearness only",
    "submitted": "All evidence, as submitted",
    "other": "All, weights from the other room",
}
ROOMS = {"robot_kitchen": "Kitchen", "robot_living": "Living area"}
PALE, CUT = (176, 186, 200), 56
MAP = (48, 136, 784, 484)  # left, top, width, height
SHOWN = ("025_mug", "024_bowl", "005_tomato_soup_can")  # whose colours are drawn below


def learned_look(book, name):
    """One vector per place: the sum of the vectors of its boxes, of length 1."""
    saved = np.load(FEATURES / f"{name}.npz")
    of = dict(zip(saved["names"].tolist(), saved["vectors"], strict=True))
    total = np.zeros((len(book.stays), saved["vectors"].shape[1]))
    for (frame, box), i in book.of.items():
        total[i] += of[f"{frame}|{box}"]
    return total / np.linalg.norm(total, axis=1, keepdims=True)


def linker_of(file):
    return Linker(MemorySettings(**settings_of(read_config(Path(file))).of("ours").memory))


def matches(job):
    """How many things are found again in a room, and how often the best earlier place is right."""
    config, data, name, refit = job
    book, owner, _ = places(data, name)
    linkers = {"submitted": linker_of(config), "other": linker_of(refit / f"{name}.yaml")}
    right, found, look = Counter(), 0, learned_look(book, name)
    for j, b in enumerate(book.stays):
        early = [i for i, a in enumerate(book.stays) if a.visit < b.visit]
        if not any(owner[i] == owner[j] for i in early):
            continue
        found += 1
        inputs = {i: linkers["submitted"].compare(book.stays[i], b) for i in early}
        fit = {"colour": {i: -f["color"] for i, f in inputs.items()}}
        fit["learned"] = {i: float(look[i] @ look[j]) for i in early}
        fit["nearness"] = {i: -f["away"] for i, f in inputs.items()}
        for k, linker in linkers.items():
            fit[k] = {i: linker.odds(book.stays[i], b, left_at(book.stays[i])) for i in early}
        for k, values in fit.items():
            right[k] += owner[max(values, key=values.get)] == owner[j]
    return found, {k: right[k] for k in BY}


def plane(points):
    """The points on the plane that keeps most of their spread, and how much of it that is."""
    middle = points - points.mean(axis=0)
    _, d, axes = np.linalg.svd(middle, full_matrices=False)
    return middle @ axes[:2].T, float((d[:2] ** 2).sum() / (d**2).sum())


def apart(at, size, rounds=400):
    """The same points, pushed away from each other until squares of this size stand free."""
    at, home = at.copy(), at.copy()
    for _ in range(rounds):
        gap = at[:, None] - at[None]
        close = np.maximum(0, size - np.abs(gap).max(axis=2)) * (1 - np.eye(len(at)))
        side = np.abs(gap).argmax(axis=2)
        push = np.zeros_like(gap)
        i, j = np.nonzero(close)
        push[i, j, side[i, j]] = np.where(gap[i, j, side[i, j]] >= 0, 1, -1) * close[i, j]
        at += 0.25 * push.sum(axis=1) + 0.01 * (home - at)
    return at


def bars(page, color, left, top, wide=8.5, high=64):
    """The 29 shares as square roots, in the colours they stand for."""
    for k, share in enumerate(np.sqrt(color / color.sum())):
        if k < HUES * SATS:
            tone = colorsys.hsv_to_rgb((k // SATS + 0.5) / HUES, (0.45, 0.95)[k % SATS], 0.85)
        else:
            tone = [(k - HUES * SATS + 0.5) / GREYS] * 3
        fill = tuple(round(255 * v) for v in tone)
        x, tall = left + wide * k, max(1.0, high * share)
        page.box([x, top + high - tall, x + wide - 1.5, top + high], 1, fill=fill)
    page.line([(left, top + high), (left + wide * (HUES * SATS + GREYS), top + high)], GREY, 1)


def draw(data, name, told, out):
    book, owner, _ = places(data, name)
    frames = {f.frame_id: f for f in read_room(data / "obs" / name)[0]._frames}
    boxes = {(f, b.box_id): b for f, frame in frames.items() for b in frame.boxes}
    stays = book.stays
    page = Page(1280, 900, ((16, 68, 848, 644), (876, 68, 388, 644), (16, 724, 1248, 144)))

    def cutting(i):
        """The picture that shows the thing best at this place."""
        own = [k for k, stay in book.of.items() if stay == stays[i].index]
        best = max(own, key=lambda k: whole(boxes[k].xyxy, frames[k[0]]))
        return crop(Image.fromarray(frames[best[0]].images()[0]), boxes[best].xyxy, 0.12)

    points = np.array([np.sqrt(s.color / s.color.sum()) for s in stays])
    flat, kept = plane(points)
    left, top, wide, high = MAP
    span = np.ptp(flat, axis=0)
    scale = min((wide - CUT) / span[0], (high - CUT) / span[1])
    at = (flat - flat.min(axis=0)) * scale
    at += [left + (wide - scale * span[0]) / 2, top + (high - scale * span[1]) / 2]
    at = np.clip(apart(at, CUT + 5), [left, top], [left + wide, top + high])
    things = sorted(set(owner), key=lambda n: min(s.start for s, o in zip(stays, owner) if o == n))  # noqa: B905
    tones = {n: hue(k + 1) for k, n in enumerate(things)}

    page.title("The matching space of a real kitchen", "Near means alike in colour")
    words = f"{len(stays)} places from five visits. A line joins the places of one thing. The "
    page.text(32, 80, words + "method gets neither names nor lines.", 15, SOFT)
    for n in things:
        own = sorted((i for i, o in enumerate(owner) if o == n), key=lambda i: stays[i].start)
        if len(own) > 1:
            page.line([tuple(at[i]) for i in own], tones[n], 2.5)
    for i, s in enumerate(stays):
        x, y = at[i] - CUT / 2
        framed(page, cutting(i), x, y, CUT, tones[owner[i]])
        page.tag(x, y, s.visit + 1, tones[owner[i]], 17)
    page.line([(32, 656), (848, 656)], LINE, 1)
    for k, n in enumerate(things):
        x, y = 32 + 164 * (k % 5), 663 + 22 * (k // 5)
        page.ring(x + 6, y + 10, 6, fill=tones[n])
        page.text(x + 19, y + 10, called(n).removesuffix(" base"), 15, INK, "lm")

    x, y = 896, 84
    page.text(x, y, "A thing is found on a later visit.", 18, face="half")
    page.text(x, y + 24, "Is the best match the same thing?", 18, face="half")
    y += 64
    for room, (found, right) in told.items():
        wide = page.chip(x, y, ROOMS[room], NAVY, 13)
        page.text(x + wide + 10, y + 11, f"found again {found} times", 15, SOFT, "lm")
        for k, (kind, words) in enumerate(BY.items()):
            row = y + 30 + 38 * k
            page.text(x, row, words, 15)
            fill = BLUE if kind == "other" else RED if kind == "submitted" else PALE
            page.meter(x, row + 21, 300, right[kind] / found, fill, 11)
            page.text(x + 312, row + 26, f"{right[kind]}", 17, INK, "lm", "half")
        y += 234
    page.line([(x, y + 2), (1244, y + 2)], LINE, 1)
    for words in (
        "As submitted, nearness counts as much as in",
        "rooms where most things stay. Here most are",
        "carried away, so it misleads.",
    ):
        y += 19
        page.text(x, y - 8, words, 15, SOFT)

    page.text(32, 733, "How a place becomes a point", 17, face="half")
    words = "The shares of 29 colours on its surface, drawn as square roots. Distance: 0 is the "
    words += "same mix, 1 is nothing in common."
    page.text(266, 735, words, 15, SOFT)
    first = [
        min((i for i, o in enumerate(owner) if o == n), key=lambda i: stays[i].start) for n in SHOWN
    ]
    for k, i in enumerate(first):
        x = 32 + 412 * k
        framed(page, cutting(i), x, 772, 80, tones[owner[i]])
        bars(page, stays[i].color, x + 92, 782)
        if k:
            far = np.linalg.norm(points[i] - points[first[0]]) / np.sqrt(2)
            page.text(x + 348, 781, f"{far:.2f}", 20, face="half")
            page.text(x + 348, 808, "to the", 13, SOFT)
            page.text(x + 348, 824, "mug", 13, SOFT)
        if k < len(first) - 1:
            page.line([(x + 402, 772), (x + 402, 852)], EDGE, 1)
    page.text(1256, 875, SOURCE if name in LAYOUTS else "", 13, SOFT, "ra")
    page.done().save(out, quality=90, subsampling=0)
    print(f"{out}: {len(stays)} places, the plane keeps {kept:.0%} of their spread")
    return kept


def main(config, data, name, refit, out, facts):
    data, refit = Path(data), Path(refit)
    rooms = sorted(p.name for p in (data / "obs").iterdir())
    with ProcessPoolExecutor(2) as pool:
        told = dict(
            zip(rooms, pool.map(matches, [(config, data, r, refit) for r in rooms]), strict=True)
        )
    kept = draw(data, name, told, Path(out))
    lines = [
        "Reads the truth. For every thing found on a later visit that was seen before: is the",
        "earlier place that fits best a place of the same thing?\n",
        f"| Room | Found again | {' | '.join(BY.values())} |",
        "|---" * (2 + len(BY)) + "|",
        *(
            f"| {r} | {n} | {' | '.join(str(right[k]) for k in BY)} |"
            for r, (n, right) in told.items()
        ),
        f"\n{Path(out).name}: the plane keeps {kept:.0%} of the spread of the colours of {name}.",
    ]
    Path(facts).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
