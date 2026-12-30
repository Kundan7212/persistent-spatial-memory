"""The stacking cups of the living area: is "c" of one visit the "i" of another? (D52, rule 21)

    python robot/cups.py DATA OUT        writes OUT.txt and OUT.jpg

Two visits call the four cups a, b, c, d, the others h, i, j. This measures every cup in the
pictures (width of its box times its distance) and draws the largest picture of each at one real
scale. The published widths are those of the object set: Calli et al., Benchmarking in Manipulation
Research: The YCB Object and Model Set, arXiv 1502.03143, table of objects. It lists ten sizes in
rising order, without letters; here a is taken for the first. No two cups are of one size.
"""

import json
import sys
from pathlib import Path

import numpy as np
from convert import LABELS, RENAMED, ROOMS, SCENES, called
from PIL import Image, ImageDraw

PUBLISHED = {f"065-{x}_cups": 55 + 5 * n for n, x in enumerate("abcdefghij")}  # mm
SIDE, EDGE, SIZE = 0.16, 8, 165  # metres shown, pixels a box keeps from the border, drawn pixels


def measured(data):
    """(cup, visit) -> its pictures: width in mm, distance, box, file"""
    room = data / "obs" / "robot_living"
    focal = json.loads((room / "manifest.json").read_text())["k_color"][0][0]
    found = {}
    for frame, e in json.loads((data / "exact" / "robot_living.json").read_text()).items():
        depth = None
        for cup, (x0, y0, x1, y1) in e["boxes"].items():
            if cup not in PUBLISHED or min(x0, y0) < EDGE or x1 > 640 - EDGE or y1 > 480 - EDGE:
                continue
            if depth is None:
                depth = np.asarray(Image.open(room / "depth" / f"{frame}.png")) / 1000
            u, v = round((x0 + x1) / 2), round((y0 + y1) / 2)
            near = depth[v - 4 : v + 5, u - 4 : u + 5]
            if (near > 0).any():
                away = float(np.median(near[near > 0]))
                visit = int(frame.rsplit("_v", 1)[1].split("_")[0])
                one = (1000 * (x1 - x0) * away / focal, away, (u, v), room / f"color/{frame}.jpg")
                found.setdefault((cup, visit), []).append(one)
    return focal, dict(sorted(found.items()))


def main(data, out):
    focal, found = measured(data)
    sheet = Image.new("RGB", (len(found) * (SIZE + 5), SIZE + 65), "white")
    pen = ImageDraw.Draw(sheet)
    text = "| Cup | Visit | Name in the data set | its published width, mm | Pictures | "
    text += "Width in the pictures, mm (median) | 10% to 90% |\n" + "|---" * 7 + "|\n"
    for n, ((cup, visit), ones) in enumerate(found.items()):
        own = called(LABELS / ROOMS["living"] / SCENES[visit])
        name = next(x for x in sorted(own) if RENAMED.get(x, x) == cup)
        low, wide, high = np.percentile([w for w, *_ in ones], [10, 50, 90])
        cells = [cup[4:5], visit + 1, name, PUBLISHED[name], len(ones), f"{wide:.0f}"]
        text += "| " + " | ".join(map(str, [*cells, f"{low:.0f} to {high:.0f}"])) + " |\n"
        _, away, (u, v), file = max(ones, key=lambda one: one[0] / one[1])
        half, left = SIDE / 2 * focal / away, n * (SIZE + 5)
        corners = [round(x) for x in (u - half, v - half, u + half, v + half)]
        crop = Image.open(file).crop(corners).resize((SIZE, SIZE), Image.Resampling.BICUBIC)
        sheet.paste(crop, (left, 60))
        words = f"visit {visit + 1}: “{name[4:5]}”\n{wide / 10:.1f} cm wide"
        pen.text((left + 3, 6), words, fill="black", font_size=17)
    out.with_suffix(".txt").write_text(text, encoding="utf-8", newline="\n")
    sheet.save(out.with_suffix(".jpg"), quality=92)
    print(text)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
