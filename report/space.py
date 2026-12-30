"""What tells one object from two? Pairs of places from the 12 real development rooms (D51).

A place seen in one visit is compared with every place of another visit, by three measures:
  colour    distance of the two colour histograms, the only looks that the submitted method uses
  learned   distance of the learned vectors tried in D47, which the submitted method does not use
  all       the log-odds of the submitted method: colour, size, height, overlap, distance and
            whether the old place was seen empty; weights fitted without the room itself (D48)
Reads the truth, to know which pairs are one object. Nothing here is used to answer questions.
Usage: python report/space.py > runs/v3_facts/space.txt   (also writes space.json for the drawing)
"""

import json
import multiprocessing
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from features import COLOURS, DATA, WithFeatures

from psm.eval.truth import load_truth
from psm.io import read_room
from psm.memory.identity import Linker, MemorySettings, hypotheses, left_at
from psm.memory.stays import StayBook
from psm.store import AsOfStore

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from fit_identity import NEAR, SAME_PLACE, auc, weight_of

WEIGHTS = Path("runs/v3_clean_facts/left_out_3rscan.json")
OUT = Path("runs/v3_facts/space.json")
MEASURES = ("colour", "learned", "all")
GROUPS = {
    "moved": "it moved, against things elsewhere",
    "stayed": "it stayed, against things within 1 m",
    "any": "all together",
}
LEAST, BINS = -8.0, 48  # the drawing puts all log-odds below LEAST at its left end


def pairs_of(room):
    """A row for every pair of places from two visits, and one for every place of a later visit."""
    truth = load_truth(DATA / "truth" / f"{room}.json")
    log = read_room(DATA / "obs" / room)[0]
    book, perceive, owners = StayBook(), WithFeatures(keep_colours=True), defaultdict(Counter)
    for frame in AsOfStore(log).view(np.inf).frames:
        book.add(frame, perceive(frame), perceive.look(frame))
        for box, thing in truth.boxes[frame.frame_id].items():
            if (frame.frame_id, box) in book.of:
                owners[book.of[(frame.frame_id, box)]][thing] += 1
    stays, owner = book.stays, [owners[s.index].most_common(1)[0][0] for s in book.stays]
    vectors = [s.color[COLOURS:] / np.linalg.norm(s.color[COLOURS:]) for s in stays]
    for s in stays:
        s.color = s.color[:COLOURS]
    weights = json.loads(WEIGHTS.read_text())[room]
    linker = Linker(MemorySettings(weights, moves_within_visit=False))
    pairs, choices = [], []
    for j, b in enumerate(stays):
        earlier = [i for i, a in enumerate(stays) if a.visit < b.visit]
        rows = {}
        for i in earlier:
            a, f = stays[i], linker.compare(stays[i], b)
            one, two = truth.objects[owner[i]], truth.objects[owner[j]]
            same = owner[i] == owner[j]
            if same:
                there = np.linalg.norm(one.center(a.end) - two.center(b.end)) < SAME_PLACE
            else:
                there = f["center"] < NEAR
            rows[i] = {
                "group": "stayed" if there else "moved",
                "same": same,
                "alike": not same and one.look == two.look,
                "weight": weight_of(a, b),
                "colour": -f["color"],
                "learned": float(vectors[i] @ vectors[j]) - 1,
                "all": linker.odds(a, b, left_at(a)),
            }
        pairs += rows.values()
        if any(r["same"] for r in rows.values()):
            right = {m: rows[max(rows, key=lambda i: rows[i][m])]["same"] for m in MEASURES}
            odds = {i: r["all"] for i, r in rows.items()}
            first = preferred(stays, b, odds, linker)
            right["explanations"] = first is not None and rows[first]["same"]
            right["group"] = (
                "stayed"
                if any(r["same"] and r["group"] == "stayed" for r in rows.values())
                else "moved"
            )
            choices.append(right | {"among": len(rows)})
    return pairs, choices


def preferred(stays, b, odds, linker):
    """The earlier place that the kept explanations prefer for `b`. A group of places stands for
    the one in it that fits `b` best. None if every explanation takes `b` for a new object."""
    share = defaultdict(float)
    for h in hypotheses(stays, [b.index], linker):
        earlier = [i for i in h.group(b.index) if i in odds]
        if earlier:
            share[max(earlier, key=odds.get)] += h.weight
    return max(share, key=share.get) if share else None


def main():
    rooms = sorted(p.name for p in (DATA / "obs").iterdir())
    with ProcessPoolExecutor(5, multiprocessing.get_context("spawn")) as pool:
        done = list(pool.map(pairs_of, rooms))
    pairs, choices = ([r for room in done for r in room[i]] for i in (0, 1))
    column = {k: np.array([r[k] for r in pairs]) for k in pairs[0]}
    print(
        f"Reads the truth. {len(rooms)} real development rooms, {len(pairs)} pairs of places from"
    )
    print("different visits. Chance that a pair of one object scores higher than a pair of two")
    print("objects (AUC: 0.5 is a coin, 1 is perfect), these being all of them or look-alikes.\n")
    print("| Pairs | Measure | One object | Two objects | AUC | Look-alikes | AUC against them |")
    print("| --- " * 7 + "|")
    drawn = {}
    for group, words in GROUPS.items():
        inside = (column["group"] == group) | (group == "any")
        same, alike, w = (column[k][inside] for k in ("same", "alike", "weight"))
        for measure in MEASURES:
            x, only = column[measure][inside], same | alike
            both = auc(x, same.astype(float), w), auc(x[only], same[only].astype(float), w[only])
            cells = [words, measure, same.sum(), (~same).sum(), f"{both[0]:.2f}"]
            print("| " + " | ".join(map(str, [*cells, alike.sum(), f"{both[1]:.2f}"])) + " |")
            if group == "any":
                shown = np.maximum(x, LEAST)
                edges = np.linspace(shown.min(), shown.max(), BINS + 1)
                kinds = {"one": same, "alike": alike, "other": ~same & ~alike}
                counts = {
                    k: np.histogram(shown[p], edges, weights=w[p])[0] for k, p in kinds.items()
                }
                drawn[measure] = {
                    "edges": np.round(edges, 4).tolist(),
                    "auc": [round(v, 6) for v in both],
                    "right": round(float(np.mean([c[measure] for c in choices])), 6),
                    **{k: np.round(c / c.sum(), 5).tolist() for k, c in counts.items()},
                }
    among = np.mean([c["among"] for c in choices])
    print(f"\n{len(choices)} places whose object was seen in an earlier visit. Is the best of all")
    print(
        f"earlier places ({among:.0f} on average) the same object? (rank-1 of re-identification)\n"
    )
    print("| Best by | All | It stayed | It moved |")
    print("| --- " * 4 + "|")
    for measure in (*MEASURES, "explanations"):
        cells = []
        for group in ("any", "stayed", "moved"):
            found = [c[measure] for c in choices if group in ("any", c["group"])]
            cells.append(f"{np.mean(found):.1%} of {len(found)}")
        print(f"| {measure} | " + " | ".join(cells) + " |")
    OUT.write_text(json.dumps(drawn) + "\n", newline="\n")


if __name__ == "__main__":
    main()
