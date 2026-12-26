"""Build a page for checking labels by eye. It shows only what the camera had seen by the query
time, and does not contain our labels. `--compare FILE` then measures agreement with the saved choices.

Usage: python scripts/hand_check.py [--data data/synthetic/dev] [--compare answers.txt]
"""

import argparse
import base64
import io
import json
import random
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw

from psm.io import read_jsonl, read_room
from psm.schema import parse_question
from psm.store import AsOfStore

CHOICES = {
    "same_object": ["same", "different", "cannot tell"],
    "left_right": ["left", "right", "cannot tell"],
    "last_seen": ["last seen in the marked frame", "cannot tell"],
}
ASK = {
    "same_object": "Do red box A and blue box B show the same object?",
    "left_right": "At the last frame shown, do the frames tell you where A and B both are NOW? "
    "Choose 'left' if you know both and A has the smaller room x.",
    "last_seen": "Is it certain which box is the last sighting of A, or could a look-alike be A?",
}


def picture(frame, asked, width=230):
    image = Image.fromarray(frame.images()[0])
    pen = ImageDraw.Draw(image)
    for box in frame.boxes:
        color = asked.get((frame.frame_id, box.box_id))
        pen.rectangle(box.xyxy, outline=color or (170, 170, 170), width=5 if color else 1)
    image = image.resize((width, round(image.height * width / image.width)))
    data = io.BytesIO()
    image.save(data, "JPEG", quality=75)
    return base64.b64encode(data.getvalue()).decode()


def build(data: Path, out: Path, count: int) -> None:
    records = read_jsonl(data / "queries.jsonl")
    random.Random(0).shuffle(records)
    parts, logs = [], {}
    for n, record in enumerate(records[:count], 1):
        q = parse_question(record)
        if q.room not in logs:
            logs[q.room] = read_room(data / "obs" / q.room)[0]
        view = AsOfStore(logs[q.room]).view(q.t)
        asked = {(q.box_a.frame_id, q.box_a.box_id): (230, 0, 0)}
        if q.box_b:
            asked[(q.box_b.frame_id, q.box_b.box_id)] = (0, 60, 255)
        named = {name for name, _ in asked}
        shown = [f for i, f in enumerate(view.frames) if i % 2 == 0 or f.frame_id in named]
        cells = []
        for f in shown:
            x, y = f.world_from_camera[:2, 3]
            mark = " class=q" if f.frame_id in named else ""
            cells.append(
                f"<figure{mark}><img src='data:image/jpeg;base64,{picture(f, asked)}'>"
                f"<figcaption>visit {f.visit}, t={f.t:g}, camera at x={x:.1f} y={y:.1f}</figcaption>"
                "</figure>"
            )
        radios = "".join(
            f"<label><input type=radio name={q.query_id} value='{c}'> {c}</label>"
            for c in CHOICES[q.type]
        )
        parts.append(
            f"<section><h2>{n}. {ASK[q.type]}</h2><p>{q.query_id}</p><div class=f>{radios}</div>"
            f"<div class=g>{''.join(cells)}</div></section>"
        )
    page = f"""<!doctype html><meta charset=utf8><title>Label hand check</title><style>
body{{font:15px system-ui;margin:20px;max-width:1250px}} .g{{display:flex;flex-wrap:wrap;gap:5px}}
figure{{margin:0;font-size:11px}} .q{{outline:3px solid orange}} section{{margin-bottom:50px}}
label{{margin-right:20px}} .f{{position:sticky;top:0;background:#fff;padding:8px 0}}</style>
<h1>Label hand check: {count} queries</h1>
<p>Frames run left to right in time and stop at the query time. Orange marks the frames the question
is about. Pick "cannot tell" when two stories would give the same pictures. Then press the button and
save the text as <code>runs/hand_check/answers.txt</code>.</p>{"".join(parts)}
<button onclick="o.value=[...document.querySelectorAll('input:checked')].map(i=>i.name+'\\t'+i.value)
.join('\\n')">Show my answers</button><br><textarea id=o rows=12 cols=80></textarea>"""
    out.mkdir(parents=True, exist_ok=True)
    (out / "sheet.html").write_text(page, encoding="utf8")
    print(f"open {out / 'sheet.html'}")


def compare(data: Path, answers: Path) -> None:
    labels = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
    tally = Counter()
    for line in answers.read_text().splitlines():
        name, choice = line.split("\t")
        ours, yours = labels[name]["supported"], choice != "cannot tell"
        tally["agree" if ours == yours else "disagree"] += 1
        if ours != yours:
            print(f"{name}: you said '{choice}', label is {json.dumps(labels[name])}")
    print(dict(tally))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data/synthetic/dev"))
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--count", type=int, default=30)
    a = parser.parse_args()
    if a.compare:
        compare(a.data, a.compare)
    else:
        build(a.data, Path("runs/hand_check"), a.count)
