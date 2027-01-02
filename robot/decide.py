"""How a decision is taken on real pictures: which earlier thing is this one, and why?

    python robot/decide.py CONFIG DATA ROOM THING OUT [again]

At the end of each visit the picture shows the place where THING stands now, the earlier things that
the memory compares it with, what speaks for and against each (log-odds, as fitted before; more is
better), and how much of the weight of all explanations takes the two for one thing. A thing may
have stood at several places before: the one by which it is recognised is shown. One explanation can
take two of the earlier things for one, so the shares may add up to more than 100%. The labels
choose which place is shown, give the names and say whether the decision is right; the method knows
none of this.
Writes OUT_decisions.jpg and OUT_decisions.json. With "again" the saved decisions are drawn once
more, and nothing is computed.
"""

import json
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
from look import EDGE, GREEN, GREY, INK, NAVY, RED, SOFT, Page
from PIL import Image
from show import (
    LAYOUTS,
    SOURCE,
    called,
    crop,
    framed,
    frames_of,
    hue,
    numbered,
    place,
    since,
    whole,
)

from psm.cli import read_config, settings_of
from psm.eval.truth import load_truth
from psm.io import read_room
from psm.memory.identity import FEATURES, hypotheses, left_at, was_left
from psm.memory.system import Memory
from psm.perception import Perceiver
from psm.schema import BoxRef, Question
from psm.store import AsOfStore

MOST = 5  # things shown beside each other
ROW, ABOVE = 46, 78  # of a card: one earlier thing, and what stands above the first
HIGH = ABOVE + ROW * MOST + 54  # one decision
TOP, STEP = 68, HIGH + 12  # where the first card begins, and the way to the next
PARTS = {  # what is written over a column, and the inputs it sums
    "start": ["bias"],
    "colours": ["color"],
    "size, height": ["height", "footprint", "base"],
    "distance": ["away"],
    "old place empty": ["left"],
}
COLUMNS = (*PARTS, "never moved")
PALE = (186, 196, 210)
NAMES = (
    "The names, and “right” or “wrong”, are for the reader. The method sees boxes without names."
)


def evidence(link, a, b):
    """What speaks for "b is a": as if it had moved, part by part; what is won by the chance that
    it never moved; and the sum that the memory uses."""
    f = {**link.compare(a, b), "left": float(was_left(a))}
    *weights, bias = link.s.weights["moved"]
    value = {n: w * f[n] for w, n in zip(weights, FEATURES["moved"], strict=True)} | {"bias": bias}
    parts = {k: round(sum(value[n] for n in names), 2) for k, names in PARTS.items()}
    odds = float(link.odds(a, b, left_at(a)))
    return parts | {"never moved": round(odds - sum(value.values()), 2)}, round(odds, 2)


def by_which(places):
    """The earlier place by which a thing is recognised: of those that go with the place now in
    nearly as many explanations as the best one, the one with the strongest evidence of its own."""
    most = max(p["share"] for p in places)
    return max((p for p in places if p["share"] >= 0.9 * most), key=lambda p: p["odds"])


def decisions(config, data, room, thing):
    """One entry for every later visit in which the thing was seen."""
    log, _ = read_room(data / "obs" / room)
    truth, store = load_truth(data / "truth" / f"{room}.json"), AsOfStore(log)
    frames = store.view(float("inf")).frames
    shown = [(f, b) for f in frames for b, o in truth.boxes[f.frame_id].items() if o == thing]
    (first, box), known, out = shown[0], {}, []
    memory = Memory(settings_of(config).of("ours"), Perceiver())
    question = Question("shown", room, first.t, "last_seen", BoxRef(first.frame_id, box))
    size = {
        (f.frame_id, b.box_id): (whole(b.xyxy, f), f.frame_id, b) for f in frames for b in f.boxes
    }

    def best_view(of, stay):
        _, name, b = max((size[k] for k, i in of.items() if i == stay), key=lambda x: x[:2])
        return [name, list(b.xyxy)]

    for visit in sorted({f.visit for f, _ in shown} - {first.visit}):
        end = [f for f in frames if f.visit == visit][-1]
        memory.answer(store.view(end.t), replace(question, t=end.t))
        stays, of, link = memory.now.stays, memory.now.of, memory.link
        now = of[next((f.frame_id, b) for f, b in reversed(shown) if f.visit == visit)]
        start, number = of[(first.frame_id, box)], numbered(stays, link, known)
        kept = hypotheses(stays, [start, now], link)
        boxes = defaultdict(Counter)
        for (frame, name), i in of.items():
            boxes[i][truth.boxes[frame][name]] += 1
        really = {i: c.most_common(1)[0][0] for i, c in boxes.items()}
        places = defaultdict(list)
        for s in (s for s in stays if s.visit < visit):
            parts, odds = evidence(link, s, stays[now])
            share = round(sum(h.weight for h in kept if s.index in h.group(now)), 4)
            name = "A" if number[s.index] == number[start] else number[s.index]
            places[name].append(
                {
                    "name": name,
                    "really": really[s.index],
                    "visit": s.visit,
                    "view": best_view(of, s.index),
                    "metres": round(float(np.linalg.norm(s.center - stays[now].center)), 2),
                    "parts": parts,
                    "odds": odds,
                    "share": share,
                }
            )
        found = [by_which(own) for own in places.values()]
        found.sort(key=lambda c: (-c["share"], -c["odds"]))
        alone = sum(h.weight for h in kept if all(stays[i].visit >= visit for i in h.group(now)))
        before = {really[s.index] for s in stays if s.visit < visit}
        new = found[0]["share"] < alone
        out.append(
            {
                "right": thing not in before if new else found[0]["really"] == thing,
                "visit": visit,
                "t": stays[now].start,
                "view": best_view(of, now),
                "at": [round(float(v), 2) for v in stays[now].center],
                "candidates": found[:MOST],
                "compared": len(found),
                "new": round(alone, 4),
                "explanations": len(kept),
            }
        )
    return {"room": room, "thing": thing, "decisions": out}


def signed(value):
    """A number with its sign, as a reader writes it; a rounded zero has none."""
    words = f"{value:+.1f}".replace("-", "−")
    return "0.0" if words[1:] == "0.0" else words


def draw(told, data, out):
    """One card for every visit: the place now on the left, the earlier things on the right."""
    _, by_name = frames_of(told, data)
    show = lambda name: Image.fromarray(by_name[name].images()[0])  # noqa: E731
    cards = [(16, TOP + STEP * n, 1248, HIGH) for n in range(len(told["decisions"]))]
    page = Page(1280, TOP + STEP * len(cards) + 26, cards)
    page.title(
        "How a decision is taken", "What speaks for and against every earlier thing, added up"
    )
    columns, zero, scale = [636 + 68 * k for k in range(len(COLUMNS))], 1092, 8.5
    for d, (_, top, *_) in zip(told["decisions"], cards, strict=True):
        framed(page, crop(show(d["view"][0]), d["view"][1]), 30, top + 48, 176, RED, 3.5)
        words = f"Visit {d['visit'] + 1}, {since(d['t'])}: something stands here. What is it?"
        page.text(30, top + 11, words, 19, INK, face="half")
        page.text(118, top + 232, place(d["at"]), 14, SOFT, "ma")
        for x, part in zip(columns, COLUMNS, strict=True):
            first, _, second = part.rpartition(" ")
            page.text(x, top + 44, first, 13, SOFT, "ra")
            page.text(x, top + 59, second, 13, SOFT, "ra")
        page.text(zero, top + 59, "sum, log-odds", 13, SOFT, "ma")
        page.text(1250, top + 59, "same thing", 13, SOFT, "ra")
        for i, c in enumerate(d["candidates"]):
            y, color = top + ABOVE + ROW * i, RED if c["name"] == "A" else hue(c["name"])
            if i % 2 == 0:
                page.box([222, y, 1256, y + ROW], 6, fill=(244, 248, 252))
            framed(page, crop(show(c["view"][0]), c["view"][1]), 230, y + 3, 40, color, 2)
            page.tag(280, y + 13, c["name"], color)
            words = f"{called(c['really'])}, visit {c['visit'] + 1}, {c['metres']:.2f} m"
            page.text(314, y + 23, words, 16, INK, "lm")
            for x, value in zip(columns, c["parts"].values(), strict=True):
                page.text(x, y + 23, signed(value), 16, SOFT, "rm")
            long = max(-7.0, min(7.0, c["odds"])) * scale
            fill = GREEN if long > 0 else PALE
            page.box([min(zero, zero + long), y + 14, max(zero, zero + long), y + 32], 3, fill=fill)
            at = zero + max(long, 0) + 7
            page.text(at, y + 23, signed(c["odds"]), 16, INK, "lm", "half")
            page.text(1250, y + 23, f"{c['share']:.0%}", 18, INK, "rm", "half")
        foot = top + ABOVE + ROW * len(d["candidates"])
        page.line([(zero, top + ABOVE), (zero, foot)], GREY, 1)
        page.line([(222, foot + 5), (1256, foot + 5)], EDGE, 1)
        best = d["candidates"][0]
        words = f"It is {best['name']}, by {best['share']:.0%} of the weight of "
        words += f"{d['explanations']} explanations; something new: {d['new']:.0%}"
        if best["share"] < d["new"]:
            words = f"Something new, by {d['new']:.0%} of the weight of {d['explanations']} "
            words += f"explanations; {best['name']}: {best['share']:.0%}"
        wide = page.chip(230, foot + 14, "Decision", NAVY, 14)
        page.text(230 + wide + 12, foot + 26, words, 18, INK, "lm", "half")
        said = "right" if d["right"] else "wrong"
        page.text(1250, foot + 26, said, 18, GREEN if d["right"] else RED, "rm", "half")
        page.sign(1250 - page.long(said, 18, "half") - 16, foot + 26, d["right"], 20)
    y = page.size[1] - 30
    page.text(24, y, NAMES, 14, SOFT)
    page.text(1256, y, SOURCE if told["room"] in LAYOUTS else "", 13, SOFT, "ra")
    file = out.with_name(f"{out.name}_decisions.jpg")
    page.done().save(file, quality=90, subsampling=0)
    print(f"{file}: {page.size[0]} x {page.size[1]}, {file.stat().st_size / 1e6:.1f} MB")


def main(config, data, room, thing, out, *again):
    data, out = Path(data), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    file = out.with_name(f"{out.name}_decisions.json")
    if again:
        return draw(json.loads(file.read_text()), data, out)
    told = decisions(read_config(Path(config)), data, room, thing)
    file.write_text(json.dumps(told, indent=1) + "\n", newline="\n")
    draw(told, data, out)


if __name__ == "__main__":
    main(*sys.argv[1:])
