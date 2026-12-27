"""Bonus B2: find matches our method believed and later dropped because of new frames.

Walks through every room, notes for each stay which earlier stay it is matched to, and lists every
match whose share of the kept explanations goes from at least 0.6 to at most 0.4 while neither box
changes stay. Truth is used only to say whether dropping it was correct.
Usage: python scripts/find_overturned.py CONFIG DATA_DIR
"""

import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from psm.cli import read_config, settings_of
from psm.eval.truth import load_truth
from psm.io import read_room
from psm.memory.identity import hypotheses
from psm.memory.system import Memory
from psm.perception import Perceiver
from psm.store import AsOfStore

STEP = 2  # frames between looks at the memory


def one(job):
    config, data, room = job
    system = Memory(settings_of(read_config(config)), Perceiver())
    truth = load_truth(data / "truth" / f"{room}.json")
    frames, book = AsOfStore(read_room(data / "obs" / room)[0]).view(1e18).frames, system.book
    believed, dropped = {}, []
    for n, frame in enumerate(frames):
        book.add(frame, system.perceive(frame), system.perceive.look(frame))
        if n % STEP:
            continue
        for b in book.stays:
            if b.visit != frame.visit and b.end < frame.t - 1100:
                continue  # settled long ago
            kept = hypotheses(book.stays, [b.index], system.linker)
            share = defaultdict(float)
            for h in kept:
                for a in h.group(b.index):
                    if a < b.index:
                        share[a] += h.weight
            for a in {a for a, x in believed if x == b.index} | set(share):
                if share[a] >= 0.6:
                    believed.setdefault((a, b.index), (frame.t, share[a]))
                elif share[a] <= 0.4 and (a, b.index) in believed:
                    since = believed.pop((a, b.index))
                    dropped.append((a, b.index, *since, frame.t, frame.frame_id, share[a]))
    owner = defaultdict(Counter)
    for (f, box), stay in book.of.items():
        owner[stay][truth.boxes[f][box]] += 1
    who = {s: c.most_common(1)[0][0] for s, c in owner.items()}
    out = []
    for a, b, t0, p0, t1, name, p1 in dropped:
        first, second = book.stays[a], book.stays[b]
        kind = "wrong match dropped" if who[a] != who[b] else "right match dropped"
        out.append(
            f"{kind}: {room} {who[a]} at {first.first_frame} with {who[b]} at "
            f"{second.first_frame}; believed {p0:.2f} at t={t0:g}, {p1:.2f} at t={t1:g} ({name})"
        )
    return out


if __name__ == "__main__":
    config, data = Path(sys.argv[1]), Path(sys.argv[2])
    rooms = sorted(p.name for p in (data / "obs").iterdir())
    with ProcessPoolExecutor(3) as pool:
        lines = [x for part in pool.map(one, [(config, data, r) for r in rooms]) for x in part]
    print("\n".join(sorted(lines)) or "none")
