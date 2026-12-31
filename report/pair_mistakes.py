"""Look-alike pairs after a new visit: is any of the two bins linked wrongly, and is that sure?

The exchange tables count "both swapped" and "one wrong" apart and give no interval for the
second. This adds them up, with the paired difference to ours from resampling whole rooms.
Added after the second held-out run (docs/DECISIONS.md D45, one explanation: D54). Reads saved
answers, changes none.
Usage: python report/pair_mistakes.py NAME=EXCHANGE_DIR ... > FILE
"""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from psm.eval.exchange import links, rates
from psm.io import read_jsonl

SHOWN = ("ours", "single_hypothesis", "persistence_map", "greedy_map", "last_sighting")
DRAWS = 2000


def mistakes(got, chosen):
    """Any mistake per system in %, at 80% coverage or the highest that every system reaches."""
    found = {s: [v[i] for i in chosen] for s, v in got.items()}
    reach = min([0.8] + [np.mean([x.confidence > 0 for x in v]) for v in found.values()])
    return reach, {s: 100 * sum(rates(v, reach)) for s, v in found.items()}


def main():
    print("| Rooms | System | Pairs | Coverage | Any mistake | Ours minus it, points |")
    print("| --- | --- | --- | --- | --- | --- |")
    for name, folder in (x.split("=") for x in sys.argv[1:]):
        folder = Path(folder)
        pairs = [p for p in read_jsonl(folder / "pairs.jsonl") if p["gap"] == "long"]
        got, rooms = {}, defaultdict(list)
        for i, p in enumerate(pairs):
            rooms[p["room"]].append(i)
        for s in SHOWN:
            saved = defaultdict(list)
            for a in read_jsonl(folder / f"predictions_{s}.jsonl"):
                saved[a["query_id"].rsplit("_", 1)[0]].append(a)
            got[s] = [links(sorted(saved[p["name"]], key=lambda a: a["query_id"])) for p in pairs]
        reach, value = mistakes(got, range(len(pairs)))
        rng, names = np.random.default_rng(0), sorted(rooms)
        draws = [
            mistakes(got, [i for r in rng.choice(names, len(names)) for i in rooms[r]])[1]
            for _ in range(DRAWS)
        ]
        for s in SHOWN:
            gap = "-"
            if s != "ours":
                low, high = np.percentile([d["ours"] - d[s] for d in draws], [2.5, 97.5])
                gap = f"{value['ours'] - value[s]:+.1f} ({low:+.1f} to {high:+.1f})"
            cells = [name, s, len(pairs), f"{100 * reach:.0f}%", f"{value[s]:.1f}%", gap]
            print("| " + " | ".join(map(str, cells)) + " |")


if __name__ == "__main__":
    main()
