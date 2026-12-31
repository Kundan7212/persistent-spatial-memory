"""Why the frozen method links too much on the robot recordings. Made after the run (D52).

    python robot/cues.py NAME CONFIG DATA [NAME CONFIG DATA ...]

Every place where something stands in a later visit is compared with every place of the visits
before, by the parts of the frozen score and by the whole of it. Reads the truth, to know which
pairs are one thing; nothing here answers questions, and nothing was changed after looking at it.
"""

import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from fit_identity import SAME_PLACE, auc

from psm.cli import read_config, settings_of
from psm.eval.truth import load_truth
from psm.io import read_room
from psm.memory.identity import Linker, MemorySettings, hypotheses, left_at
from psm.memory.stays import StayBook
from psm.perception import Perceiver
from psm.store import AsOfStore

CUES = ("colour", "size", "closeness", "all of it")
KINDS = {
    "stayed": "stands where it stood",
    "moved": "has moved",
    "first": "never seen before",
}
HEAD = ("Rooms", "The thing", "Places", "linked rightly", "linked to another thing", "called new")


def places(data, name):
    """All places of a room at its end, and the true name of the thing at each."""
    truth = load_truth(data / "truth" / f"{name}.json")
    book, perceive, owners = StayBook(), Perceiver(), defaultdict(Counter)
    for frame in AsOfStore(read_room(data / "obs" / name)[0]).view(np.inf).frames:
        book.add(frame, perceive(frame), perceive.look(frame))
        for box, thing in truth.boxes[frame.frame_id].items():
            if (frame.frame_id, box) in book.of:
                owners[book.of[(frame.frame_id, box)]][thing] += 1
    return book, [owners[s.index].most_common(1)[0][0] for s in book.stays], truth


def room(job):
    """Pairs of places from two visits, and what becomes of every place of a later visit."""
    config, data, name = job
    book, owner, truth = places(data, name)
    stays = book.stays
    linker = Linker(MemorySettings(**settings_of(config).of("ours").memory))
    _, height, footprint = linker.s.weights["moved"][:3]
    pairs, fates = [], Counter()
    for j, b in enumerate(stays):
        earlier = [i for i, a in enumerate(stays) if a.visit < b.visit]
        if not earlier:
            continue
        for i in earlier:
            f = linker.compare(stays[i], b)
            one, two = truth.objects[owner[i]], truth.objects[owner[j]]
            away = np.exp(f["away"]) * 0.1
            if owner[i] == owner[j]:
                away = np.linalg.norm(one.center(stays[i].end) - two.center(b.end))
            if away < SAME_PLACE:
                continue  # a thing that stayed, or one that now stands exactly there
            pairs.append(
                (
                    owner[i] == owner[j],
                    -f["color"],
                    height * f["height"] + footprint * f["footprint"],
                    -f["away"],
                    linker.odds(stays[i], b, left_at(stays[i])),
                    away,
                )
            )
        share = defaultdict(float)
        for h in hypotheses(stays, [j], linker):
            before = [i for i in h.group(j) if stays[i].visit < b.visit]
            share[owner[max(before, key=lambda i: stays[i].end)] if before else None] += h.weight
        said = max(share, key=share.get)
        thing = truth.objects[owner[j]]
        last = max((stays[i].end for i in earlier if owner[i] == owner[j]), default=None)
        kind = "first"
        if last is not None:
            way = np.linalg.norm(thing.center(last) - thing.center(b.end))
            kind = "stayed" if way < SAME_PLACE else "moved"
        fates[kind, "new" if said is None else "right" if said == owner[j] else "wrong"] += 1
    return pairs, fates


def report(name, config, data):
    config, data = read_config(Path(config)), Path(data)
    rooms = sorted(p.name for p in (data / "obs").iterdir())
    with ProcessPoolExecutor(4) as pool:
        done = list(pool.map(room, [(config, data, r) for r in rooms]))
    table = np.array([p for pairs, _ in done for p in pairs], dtype=float)
    fates = sum((f for _, f in done), Counter())
    same, weight = table[:, 0], np.ones(len(table))
    found = [f"{auc(table[:, 1 + k], same, weight):.2f}" for k in range(len(CUES))]
    apart = f"{np.median(table[same == 0, 5]):.1f} m"
    cells = [name, len(rooms), int(same.sum()), int((1 - same).sum()), *found, apart]
    print("| " + " | ".join(map(str, cells)) + " |")
    count = {k: sum(n for (kind, _), n in fates.items() if kind == k) for k in KINDS}
    rows = []
    for kind, words in KINDS.items():
        told = [fates[kind, said] for said in ("right", "wrong", "new")]
        share = f"{count[kind]} ({count[kind] / sum(count.values()):.0%})"
        rows.append([name, words, share, *(str(n) for n in told)])
    return rows


def table(head):
    print("| " + " | ".join(head) + " |\n" + "|---" * len(head) + "|")


if __name__ == "__main__":
    print(
        "Reads the truth. Places from two visits, at least 15 cm apart: chance that a pair of one"
    )
    print("thing scores higher than a pair of two things (AUC; 0.5 is a coin, 1 is perfect).\n")
    table(("Rooms", "Number", "One thing", "Two things", *CUES, "Two things are apart (median)"))
    rows = [report(*sys.argv[i : i + 3]) for i in range(1, len(sys.argv), 3)]
    print(
        "\nPlaces found in a later visit, and what most of the weight of all explanations says:\n"
    )
    table(HEAD)
    for row in (r for group in rows for r in group):
        print("| " + " | ".join(row) + " |")
