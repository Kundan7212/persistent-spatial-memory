"""An easier page for the same label hand check as scripts/hand_check.py: one question at a time,
large pictures, a slider, and a map of where the camera stood. Same queries and answer format, so
`hand_check.py --compare` works on its answers. It shows every frame, where the first page shows
every second one: the labels use all frames, so the person checking them must see them all too.
It reads no labels. Queries in SOLVED were worked through with the checker as an example, so their
answers are never written out and do not count.

Usage: python report/hand_check/make_sheet.py [--data data/synthetic/dev] [--out DIR] [--count N]
The two sheets that were answered: the defaults, and --data data/3rscan/dev --count 10.
"""

import argparse
import base64
import io
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw

from psm.io import read_jsonl, read_room
from psm.schema import parse_question
from psm.store import AsOfStore

SOLVED = {"syn_dev_11_q019"}
RED, BLUE, GRAY = (230, 0, 0), (0, 60, 255), (190, 190, 190)


def quarter_turns(frames) -> int:
    """How far to turn pictures so that up is up. 3RScan stores its pictures sideways."""
    x, y = sum(f.world_from_camera[2, :2] for f in frames)  # room "up" along image right and down
    if abs(x) > abs(y):
        return 1 if x > 0 else 3
    return 2 if y > 0 else 0


def picture(frame, asked, turns) -> str:
    image = Image.fromarray(frame.images()[0])
    scale = min(400, image.width) / image.width
    image = image.resize((round(image.width * scale), round(image.height * scale)))
    pen = ImageDraw.Draw(image)
    for box in frame.boxes:
        color = asked.get((frame.frame_id, box.box_id))
        pen.rectangle([scale * v for v in box.xyxy], outline=color or GRAY, width=5 if color else 1)
    image = image.rotate(90 * turns, expand=True)
    data = io.BytesIO()
    image.save(data, "JPEG", quality=72)
    return base64.b64encode(data.getvalue()).decode()


def heading(frame, pixel) -> list[float]:
    """Direction on the floor, in room axes, of the ray through one pixel of this frame."""
    k = frame.k_color
    ray = [(pixel[0] - k[0, 2]) / k[0, 0], (pixel[1] - k[1, 2]) / k[1, 1], 1.0]
    x, y = (frame.world_from_camera[:3, :3] @ ray)[:2]
    size = max((x * x + y * y) ** 0.5, 1e-9)
    return [round(float(x / size), 3), round(float(y / size), 3)]


def build(data: Path, out: Path, count: int) -> None:
    records = read_jsonl(data / "queries.jsonl")
    random.Random(0).shuffle(records)
    logs, items = {}, []
    for record in records[:count]:
        q = parse_question(record)
        if q.room not in logs:
            logs[q.room] = read_room(data / "obs" / q.room)[0]
        view = AsOfStore(logs[q.room]).view(q.t)
        refs = {"a": q.box_a} | ({"b": q.box_b} if q.box_b else {})
        asked = {(r.frame_id, r.box_id): RED if n == "a" else BLUE for n, r in refs.items()}
        shown = view.frames
        turns = quarter_turns(shown)
        item = {"id": q.query_id, "type": q.type, "solved": q.query_id in SOLVED, "frames": []}
        for i, f in enumerate(shown):
            middle = (f.images()[0].shape[1] / 2, f.images()[0].shape[0] / 2)
            x, y = (round(float(v), 2) for v in f.world_from_camera[:2, 3])
            item["frames"].append(
                {
                    "v": f.visit,
                    "x": x,
                    "y": y,
                    "d": heading(f, middle),
                    "i": picture(f, asked, turns),
                }
            )
            for n, r in refs.items():
                if r.frame_id == f.frame_id:
                    x0, y0, x1, y1 = next(b.xyxy for b in f.boxes if b.box_id == r.box_id)
                    ray = heading(f, ((x0 + x1) / 2, (y0 + y1) / 2))
                    item[n] = {"f": i, "d": ray}
        items.append(item)
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    out.mkdir(parents=True, exist_ok=True)
    page = template.replace("/*DATA*/[]", json.dumps(items, separators=(",", ":")))
    (out / "sheet_easy.html").write_text(page, encoding="utf8")
    print(f"open {out / 'sheet_easy.html'}: {len(items)} questions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data/synthetic/dev"))
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--out", type=Path, default=Path("runs/hand_check"))
    a = parser.parse_args()
    build(a.data, a.out, a.count)
