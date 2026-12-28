"""Show one answer in words and with its evidence frames. Uses observations only."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from psm.schema import Answer, Question
from psm.store import View
from psm.systems import UNKNOWN, UNSETTLED, cause

HEIGHT = 240
WHY = {
    "box_not_placed": "a box could not be placed, because it has no usable depth",
    "same_stay": "both boxes lie on one surface that stayed in place",
    "linked_stays": "most explanations say that the two sightings are one object",
    "could_have_moved": "nothing proves that it is not the same object, moved",
    "not_linked": "no explanation joins the two sightings",
    "seen_together": "both were boxed in one frame, so they are two objects",
    "seen_together_by_links": "sightings linked to them were boxed in one frame, so they are two",
    "two_places_in_one_visit": "they stood in two places in one still visit",
    "two_places_in_one_visit_by_links": "sightings linked to them stood in two places in one visit",
    "looks_different": "their size or colour differ too much",
    "last_stay": "this is the last place where it was seen",
    "later_lookalike": "something seen later could be the same object",
    "both_boxes_on_one_object": "both boxes seem to show one object",
    "current_places": "both places are known",
    "place_seen_empty": "a remembered place has been seen empty",
    "not_rechecked_this_visit": "a place has not been looked at again in this visit",
}
STATUS = {
    "observed_now": "in view now",
    "remembered": "remembered, not in view",
    "refuted": "seen empty since",
}


def words(value: Any) -> str:
    if isinstance(value, dict):
        x, y, z = value["position"]
        return f"at ({x:.2f}, {y:.2f}, {z:.2f}) m, t={value['t']:g}"
    return str(value)


def in_words(answer: Answer) -> str:
    """One sentence or two: the answer, how sure, why, and what is known of the places."""
    code = cause(answer.reason)
    why = WHY.get(code, code.replace("_", " "))
    if answer.value != UNKNOWN:
        text = f"{words(answer.value)}, {answer.confidence:.0%} sure: {why}."
    elif answer.guess is None:
        text = f"unknown: {why}."
    elif answer.reason.startswith(UNSETTLED):
        text = (
            f"unknown: what was seen so far probably cannot settle it. "
            f"Best guess {words(answer.guess)}, {answer.confidence:.0%} sure: {why}."
        )
    else:
        text = (
            f"unknown. Best guess {words(answer.guess)}, only {answer.confidence:.0%} sure: {why}."
        )
    places = [f"{k.upper()} {STATUS.get(v, v)}" for k, v in answer.location_status.items()]
    return " ".join(
        [text[0].upper() + text[1:], *([f"Places: {', '.join(places)}."] * bool(places))]
    )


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
