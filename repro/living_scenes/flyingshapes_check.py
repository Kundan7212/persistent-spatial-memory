"""Check the FlyingShapes result from the saved matches and the dataset's own object IDs.

Usage: python flyingshapes_check.py DATASET_DIR MATCHES_JSON
"""

import json
import sys
from pathlib import Path

import numpy as np

PAPER = (88.75, 97.50, 78.00, 72.00)  # Table 2, "Ours": instance, scene @50, @75, @100

data, rows = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
counts, same_order, twins = {"greedy": [], "hungarian": []}, 0, 0
for r in rows:
    files = sorted((data / r["scene"]).glob("*.npz"))
    first, later = (np.load(files[k])["obj_id"].tolist() for k in (0, r["scan"]))
    same_order += first == later
    twins += len(set(first)) < len(first)
    for name in counts:
        right = sum(j >= 0 and later[j] == first[i] for i, j in enumerate(r[name]))
        counts[name].append((right, len(first)))
print(f"{len(rows)} pairs; objects listed in the same order in both scans: {same_order}")
print(f"pairs whose first scan contains the same shape twice: {twins}")
print("paper      instance {:.2f}  scene @50 {:.2f}  @75 {:.2f}  @100 {:.2f}".format(*PAPER))
for name, c in counts.items():
    c = np.array(c)
    share = 100 * c[:, 0] / c[:, 1]
    levels = "  ".join(f"@{x} {np.mean(share >= x):.2%}" for x in (50, 75, 100))
    print(f"{name:10s} instance {c[:, 0].sum()} of {c[:, 1].sum()} = {c[:, 0].sum() / c[:, 1].sum():.2%}"
          f"  scene {levels}")  # fmt: skip
scenes = sorted({r["scene"] for r in rows})
where = np.array([scenes.index(r["scene"]) for r in rows])
g, h = (np.bincount(where, np.array(counts[n])[:, 0]) for n in ("greedy", "hungarian"))
n = np.bincount(where, np.array(counts["greedy"])[:, 1])
pick = np.random.default_rng(0).integers(0, len(scenes), (10_000, len(scenes)))
gain = 100 * (h - g)[pick].sum(1) / n[pick].sum(1)
low, high = np.percentile(gain, [2.5, 97.5])
print(f"hungarian minus greedy: {100 * (h - g).sum() / n.sum():.2f} points,"
      f" 95% interval {low:.2f} to {high:.2f} (bootstrap over {len(scenes)} scenes)")  # fmt: skip
