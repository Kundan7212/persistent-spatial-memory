"""Development check of the "seen empty" rule on 3RScan. Reads ground truth; no system uses it.

An object that stayed put must never have its spot "seen empty" while it stands there. One that
left should often have its old spot seen empty, unless nobody looked.
Usage: python scripts/check_seen_empty.py data/3rscan/dev
"""

import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from psm.eval.evidence import EMPTY_FRAMES, RoomEvidence
from psm.eval.truth import load_truth
from psm.io import read_room
from psm.store import AsOfStore


def one(job: tuple[Path, str]) -> tuple[Counter, list[str]]:
    data, room = job
    truth = load_truth(data / "truth" / f"{room}.json")
    frames = AsOfStore(read_room(data / "obs" / room)[0]).view(np.inf).frames
    e, count, wrong = RoomEvidence(truth, frames), Counter(), []
    spans = {v: [f.t for f in frames if f.visit == v] for v in {f.visit for f in frames}}
    for oid, o in truth.objects.items():
        for k in range(len(o.placements)):
            for times in spans.values():
                if times[0] < o.placements[k].t0:
                    continue
                n = sum(times[0] <= t <= times[-1] for t in e.empty[(oid, k)])
                if o.uncertain(times[0]):
                    kind = "not in the scan, unexplained"
                elif o.at(times[0]) == k:
                    kind = "still there"
                    if n >= EMPTY_FRAMES:
                        size = np.ptp(np.array(o.placements[k].points), axis=0).round(2).tolist()
                        wrong.append(f"{room} {oid} {o.label} size {size}: {n} frames")
                else:
                    kind = "gone from there"
                count[(kind, n >= EMPTY_FRAMES)] += 1
    return count, wrong


if __name__ == "__main__":
    data = Path(sys.argv[1])
    rooms = sorted(p.name for p in (data / "obs").iterdir())
    total, wrong = Counter(), []
    with ProcessPoolExecutor(4) as pool:
        for c, w in pool.map(one, [(data, r) for r in rooms]):
            total += c
            wrong += w
    for kind in ("still there", "gone from there", "not in the scan, unexplained"):
        yes, no = total[(kind, True)], total[(kind, False)]
        share = 100 * yes / (yes + no)
        print(f"{kind:30s} spot-visits {yes + no:4d}  seen empty {yes} ({share:.1f}%)")
    print("seen empty although still there:")
    print("\n".join(f"  {w}" for w in wrong) or "  none")
