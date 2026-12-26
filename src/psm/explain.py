"""Show one answer with its evidence frames. Uses observations only."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from psm.schema import Answer, Question
from psm.store import View

HEIGHT = 240


def evidence_sheet(view: View, question: Question, answer: Answer, out: Path) -> None:
    """One picture per cited frame: query boxes in red (A) and blue (B), other boxes in grey."""
    asked = {question.box_a: ("A", (220, 30, 30))}
    if question.box_b:
        asked[question.box_b] = ("B", (30, 80, 230))
    tiles = []
    names = dict.fromkeys([r.frame_id for r in asked] + list(answer.evidence))
    for name in names:
        frame = view.frame(name)
        image = Image.fromarray(frame.images()[0])
        pen = ImageDraw.Draw(image)
        for box in frame.boxes:
            mark = next(
                (m for r, m in asked.items() if (r.frame_id, r.box_id) == (name, box.box_id)), None
            )
            pen.rectangle(
                box.xyxy, outline=mark[1] if mark else (150, 150, 150), width=3 if mark else 1
            )
            if mark:
                pen.text((box.xyxy[0] + 5, box.xyxy[1] + 4), mark[0], fill=mark[1])
        image = image.resize((round(image.width * HEIGHT / image.height), HEIGHT))
        tile = Image.new("RGB", (image.width + 6, HEIGHT + 18), "white")
        tile.paste(image, (0, 18))
        ImageDraw.Draw(tile).text((2, 3), f"{name}  t={frame.t:g}", fill="black")
        tiles.append(tile)
    sheet = Image.new("RGB", (sum(t.width for t in tiles), HEIGHT + 18), "white")
    x = 0
    for tile in tiles:
        sheet.paste(tile, (x, 0))
        x += tile.width
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
