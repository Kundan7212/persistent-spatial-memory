"""Facts behind the explanations in the report, looked up after a held-out run. Changes nothing.

1. How far confidence is above the share that is right, per system.
2. "Unknown" answers whose best guess was turned around by calibration (D27).
3. Questions with a change no observer could detect, per room.
4. For the given "same object?" questions: how the two objects compare, as our method saw them,
   and where they really stood.
Usage: python report/notes.py CONFIG DATA RUN [QUESTION ...] > OUT
"""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from psm.cli import read_config, settings_of
from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room
from psm.memory.identity import FEATURES, hypotheses
from psm.memory.system import ALIKE, Memory
from psm.perception import Perceiver
from psm.schema import parse_question
from psm.store import AsOfStore


def share(values):
    return f"{100 * sum(values) / len(values):.1f}%" if values else "-"


def confidence(judged):
    print("## Confidence against truth, best guesses to all questions\n")
    print("| System | Guesses | Mean confidence | Right | Difference |")
    print("| --- | --- | --- | --- | --- |")
    for name in sorted(judged[0]["systems"]):
        x = [j["systems"][name] for j in judged if j["systems"][name]["has_guess"]]
        c, r = (100 * sum(g[k] for g in x) / len(x) for k in ("confidence", "correct"))
        print(f"| {name} | {len(x)} | {c:.1f}% | {r:.1f}% | {c - r:+.1f} |")


def turned(judged, answers, limit):
    """`decide` holds a turned guess back whatever its confidence, so these are at or above it."""
    held = [
        j
        for j in judged
        if (a := answers[j["query_id"]])["value"] == "unknown"
        and a["guess"] in ("same", "different")
        and a["confidence"] >= limit
    ]
    needless = [
        j for j in judged if j["supported"] and answers[j["query_id"]]["value"] == "unknown"
    ]
    could = [j for j in held if j["supported"]]
    right = [j for j in could if j["systems"]["ours"]["correct"]]
    print("\n## Guesses of ours turned around by calibration and therefore not given\n")
    print(f"{len(held)} questions; {len(could)} answerable, turned guess right in {len(right)}")
    kinds = Counter(j["type"] for j in needless)
    print(f"needless 'unknown' in all: {len(needless)}")
    print("\n".join(f"  {k}: {n}" for k, n in kinds.most_common()))


def undetectable(judged):
    rooms = Counter(j["room"] for j in judged if j["assumption_broken"])
    print("\n## Questions with a change no observer could detect\n")
    print(f"{sum(rooms.values())} of {len(judged)}:", dict(rooms.most_common()))


def at_edge(d, memory):
    width, height = memory.perceive._look[d.frame_id].size
    x0, y0, x1, y1 = d.xyxy
    return x0 <= 1 or y0 <= 1 or x1 >= width - 2 or y1 >= height - 2


def boxes_of(stay, memory):
    seen = [d for _, frame in stay.frames for d in memory.perceive._done[frame]]
    return [d for d in seen if memory.book.of.get((d.frame_id, d.box_id)) == stay.index]


def far(place, start):
    """Distances only: true positions of 3RScan objects are not ours to publish."""
    return ", ".join(f"{float(np.linalg.norm(place - c)):.2f} m from {n}" for n, c in start.items())


def content(stay, memory, truth, start):
    """Which objects the boxes of a stay really show, and where the method saw it."""
    inside = Counter(truth.boxes[d.frame_id][d.box_id] for d in boxes_of(stay, memory))
    named = [f"{n} {o} ({truth.objects[o].label})" for o, n in inside.most_common()]
    where = far(stay.points.mean(axis=0), start)
    return f"visit {stay.visit}, boxes really of {', '.join(named)}; seen {where}"


def one(config, data, q):
    settings = settings_of(config)
    memory = Memory(settings.of("ours"), Perceiver())
    truth = load_truth(data / "truth" / f"{q['room']}.json")
    log, _ = read_room(data / "obs" / q["room"])
    said = memory.answer(AsOfStore(log).view(q["t"]), parse_question(q))
    print(f"\n## {q['query_id']}, t={q['t']:g}: ours says {said.value} ({said.reason})")
    asked = [(q[x]["frame_id"], q[x]["box_id"]) for x in ("box_a", "box_b") if q[x]]
    stays = [memory.book.stays[memory.book.of[k]] for k in asked]
    best = hypotheses(memory.book.stays, [s.index for s in stays], memory.linker)[0]
    names = [truth.boxes[f][b] for f, b in asked]
    start = {
        f"{side}'s first true place": np.array(truth.objects[n].placements[0].center)
        for side, n in zip("AB", dict.fromkeys(names), strict=False)
    }
    for side, name, stay in zip("AB", names, stays, strict=False):
        print(f"\n{side} is {name} ({truth.objects[name].label}). Where it really stood:")
        for p in truth.objects[name].placements:
            print(f"  t={p.t0:g} to {p.t1:g}: {far(np.array(p.center), start)}")
        boxes = boxes_of(stay, memory)
        tall, cut = [d.height for d in boxes], sum(at_edge(d, memory) for d in boxes)
        print(f"  its stay: {content(stay, memory, truth, start)}")
        print(f"  measured height {min(tall):.2f} to {max(tall):.2f} m in {len(boxes)} boxes")
        print(f"  {cut} of these boxes touch the edge of the image")
        for i in best.group(stay.index):
            if i != stay.index:
                print(f"  linked with: {content(memory.book.stays[i], memory, truth, start)}")
    if len(stays) == 2:
        f, w = memory.linker.compare(*stays), memory.linker.s.weights["moved"]
        parts = {n: round(w[i] * f[n], 2) for i, n in enumerate(FEATURES["moved"][:4])}
        total = sum(parts.values())
        print(f"\nlooks compared (0 is alike): {parts}, sum {total:.2f}, limit {ALIKE}")


def main():
    config, data, run = read_config(Path(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3])
    judged = [json.loads(x) for x in (run / "judged.jsonl").read_text("utf8").splitlines()]
    answers = {x["query_id"]: x for x in read_jsonl(run / "predictions_ours.jsonl")}
    confidence(judged)
    turned(judged, answers, settings_of(config).of("ours").threshold)
    undetectable(judged)
    questions = {q["query_id"]: q for q in read_jsonl(data / "queries.jsonl")}
    for name in sys.argv[4:]:
        one(config, data, questions[name])


if __name__ == "__main__":
    main()
