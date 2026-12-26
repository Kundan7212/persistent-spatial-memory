"""Development check of our method's building blocks against true identities.

1. Do boxes join the right stay, and how many pieces does an object fall into?
2. Are boxes without depth recognised correctly by their outline?
3. Is "seen empty" right, and why are places known from one or two boxes not trusted?
4. Does a later look-alike predict a wrong "last seen" answer?
Reads ground truth; development rooms only.
Usage: python scripts/check_memory.py CONFIG DATA_DIR
"""

import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from psm.cli import read_config, settings_of
from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room
from psm.memory.identity import hypotheses
from psm.memory.system import Memory
from psm.perception import Perceiver
from psm.schema import parse_question
from psm.store import AsOfStore


def one(job):
    config, data, room, asked = job
    truth = load_truth(data / "truth" / f"{room}.json")
    store = AsOfStore(read_room(data / "obs" / room)[0])
    system, count, rivals = Memory(settings_of(read_config(config)), Perceiver()), Counter(), []
    for q, label in sorted(asked, key=lambda x: x[0]["t"]):
        question = parse_question(q)
        answer = system.answer(store.view(question.t), question)
        key = (question.box_a.frame_id, question.box_a.box_id)
        if answer.guess is None:
            continue
        stay = system.book.stays[system.book.of[key]]
        kept = hypotheses(system.book.stays, [stay.index], system.linker)
        where = system._where(store.view(question.t), stay, kept)
        score = system.linker.alike(where.stay, where.rival) if where.rival else None
        on_time = abs(answer.guess["t"] - label["truth"]["t"]) <= truth.time_tolerance
        rivals.append((score is not None, on_time))
    everything = store.view(np.inf)
    for frame in everything.frames[system.read :]:
        system.book.add(frame, system.perceive(frame), system.perceive.look(frame))
    book, owners = system.book, defaultdict(Counter)
    for (frame, box), s in book.of.items():
        if (frame, box) not in book.outline_only:
            owners[s][truth.boxes[frame][box]] += 1
    owner = {s: c.most_common(1)[0][0] for s, c in owners.items()}
    pieces = Counter((book.stays[s].visit, o) for s, o in owner.items())
    count["boxes"] = sum(map(len, truth.boxes.values()))
    count["with depth"] = sum(sum(c.values()) for c in owners.values())
    count["right stay"] = sum(c.most_common(1)[0][1] for c in owners.values())
    count["stays"], count["objects x visits"] = len(owner), len(pieces)
    count["outline only"] = len(book.outline_only)
    count["outline right"] = sum(
        truth.boxes[f][b] == owner[book.of[(f, b)]] for f, b in book.outline_only
    )
    for s in book.stays:
        thing = truth.objects[owner[s.index]]
        stood = thing.at(s.end)
        for t, _ in s.empty:
            if t <= s.end or thing.uncertain(t):
                continue
            size = "1-2 boxes" if len(s.frames) < 3 else "3+ boxes"
            count[f"empty, {size}, {'wrong' if thing.at(t) == stood else 'right'}"] += 1
    return count, rivals


if __name__ == "__main__":
    config, data = Path(sys.argv[1]), Path(sys.argv[2])
    labels = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
    rooms = defaultdict(list)
    for q in read_jsonl(data / "queries.jsonl"):
        if q["type"] == "last_seen":
            rooms[q["room"]].append((q, labels[q["query_id"]]))
    with ProcessPoolExecutor(4) as pool:
        done = list(pool.map(one, [(config, data, r, v) for r, v in sorted(rooms.items())]))
    c = sum((x for x, _ in done), Counter())
    print(f"{len(rooms)} rooms, {c['boxes']} boxes, {c['with depth']} with usable depth")
    print(f"boxes in a stay of the right object: {100 * c['right stay'] / c['with depth']:.1f}%")
    print(f"stays per object and visit: {c['stays'] / c['objects x visits']:.2f}")
    if c["outline only"]:
        share = 100 * c["outline right"] / c["outline only"]
        print(f"recognised by outline alone: {c['outline only']}, right {share:.1f}%")
    for size in ("1-2 boxes", "3+ boxes"):
        right, wrong = c[f"empty, {size}, right"], c[f"empty, {size}, wrong"]
        print(f"'place seen empty' frames, stay known from {size}: {right} right, {wrong} wrong")
    pairs = [x for _, r in done for x in r]
    for rival in (True, False):
        found = [ok for has, ok in pairs if has == rival]
        name = "a later look-alike exists" if rival else "no later look-alike"
        print(f"last seen, {name}: {len(found)} queries, right time {100 * np.mean(found):.0f}%")
