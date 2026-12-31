"""How a decision is taken on real pictures: which earlier thing is this one, and why?

    python robot/decide.py CONFIG DATA ROOM THING OUT

At the end of each visit the picture shows the place where THING stands now, the earlier things that
the memory compares it with, what speaks for and against each (log-odds, as fitted before; more is
better), and how much of the weight of all explanations takes the two for one thing. A thing may
have stood at several places before: the one by which it is recognised is shown. One explanation can
take two of the earlier things for one, so the shares may add up to more than 100%. The labels
choose which place is shown, give the names and say whether the decision is right; the method knows
none of this.
Writes OUT_decisions.jpg and OUT_decisions.json.
"""

import json
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
from PIL import Image
from show import (
    FAINT,
    FINE,
    INK,
    RED,
    SOFT,
    Page,
    called,
    crop,
    frames_of,
    hue,
    numbered,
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
ROW, HEAD = 46, 62  # of the sheet: one earlier thing, and what stands above the first
HIGH = ROW * MOST + 104  # one decision
PARTS = {  # what is written over a column, and the inputs it sums
    "start": ["bias"],
    "colours": ["color"],
    "size, height": ["height", "footprint", "base"],
    "distance": ["away"],
    "old place empty": ["left"],
}
COLUMNS = (*PARTS, "never moved")
GREEN, PALE = (22, 128, 90), (190, 196, 206)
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


def draw(told, data, out):
    """One band for every visit: the place now on the left, the earlier things on the right."""
    _, by_name = frames_of(told, data)
    show = lambda name: Image.fromarray(by_name[name].images()[0])  # noqa: E731
    page = Page(1280, HIGH * len(told["decisions"]) + 34)
    columns = [640 + 70 * k for k in range(len(COLUMNS))]
    zero, scale = 1100, 9
    for n, d in enumerate(told["decisions"]):
        top = 12 + HIGH * n
        page.paste(crop(show(d["view"][0]), d["view"][1]), 24, top + 30, 190, 190)
        page.box([24, top + 30, 214, top + 220], outline=RED, width=FINE * 4)
        words = f"Visit {d['visit'] + 1}, {since(d['t'])}: something stands at"
        page.text(24, top, f"{words} x {d['at'][0]:.2f}, y {d['at'][1]:.2f} m. What is it?", 20)
        for x, part in zip(columns, COLUMNS, strict=True):
            first, _, second = part.rpartition(" ")
            page.text(x, top + 24, first, 15, SOFT, "ra")
            page.text(x, top + 40, second, 15, SOFT, "ra")
        page.text(zero - 60, top + 40, "sum, log-odds", 15, SOFT)
        page.text(1256, top + 40, "same thing", 15, SOFT, "ra")
        page.line(
            [(zero, top + HEAD - 2), (zero, top + HEAD + ROW * len(d["candidates"]))], FAINT, 1
        )
        for i, c in enumerate(d["candidates"]):
            y, color = top + HEAD + ROW * i, RED if c["name"] == "A" else hue(c["name"])
            page.paste(crop(show(c["view"][0]), c["view"][1]), 250, y, 42, 42)
            page.box([250, y, 292, y + 42], outline=color, width=FINE * 2)
            page.tag(302, y + 11, c["name"], color)
            words = f"{called(c['really'])}, visit {c['visit'] + 1}, {c['metres']:.2f} m"
            page.text(336, y + 21, words, 17, INK, "lm")
            for x, value in zip(columns, c["parts"].values(), strict=True):
                page.text(x, y + 21, f"{value:+.1f}", 17, SOFT, "rm")
            long = max(-7.0, min(7.0, c["odds"])) * scale
            fill = GREEN if long > 0 else PALE
            page.box([min(zero, zero + long), y + 12, max(zero, zero + long), y + 30], fill=fill)
            at, side = (zero + long + 6, "lm") if long > 0 else (zero + 6, "lm")
            page.text(at, y + 21, f"{c['odds']:+.1f}", 17, INK, side)
            page.text(1256, y + 21, f"{c['share']:.0%}", 19, INK, "rm")
        best = d["candidates"][0]
        words = f"it is {best['name']}, by {best['share']:.0%} of the weight of "
        words += f"{d['explanations']} explanations; something new: {d['new']:.0%}"
        if best["share"] < d["new"]:
            words = f"something new, by {d['new']:.0%} of the weight of {d['explanations']} "
            words += f"explanations; {best['name']}: {best['share']:.0%}"
        words, y = f"Decision: {words}.", top + HEAD + ROW * len(d["candidates"]) + 4
        page.text(250, y, words, 19)
        said, color = ("Right", GREEN) if d["right"] else ("Wrong", RED)
        page.text(1256, y, said, 19, color, "ra")
    page.text(24, page.size[1] - 26, NAMES, 15, SOFT)
    file = out.with_name(f"{out.name}_decisions.jpg")
    page.done().save(file, quality=90, subsampling=0)
    print(f"{file}: {page.size[0]} x {page.size[1]}, {file.stat().st_size / 1e6:.1f} MB")


def main(config, data, room, thing, out):
    data, out = Path(data), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    told = decisions(read_config(Path(config)), data, room, thing)
    text = json.dumps(told, indent=1) + "\n"
    out.with_name(f"{out.name}_decisions.json").write_text(text, newline="\n")
    draw(told, data, out)


if __name__ == "__main__":
    main(*sys.argv[1:])
