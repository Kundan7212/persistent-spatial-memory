"""Table 2, instance matching recall on FlyingShapes, with the released weights and matcher.

Follows `eval_matching` in the authors' eval_flyingshape.py: encode every object of every scene,
match the first scan of a room against each later scan, and count object i matched to object i.
Also asks what changes if the greedy matcher is replaced by Hungarian matching, as in the paper.

Usage: python flyingshapes.py LIVING_SCENES_DIR WEIGHTS DATASET_DIR OUTPUT_JSON
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from common import load


def hungarian(sim):
    """Best one-to-one matching by successive shortest paths (small matrices, no SciPy here)."""
    cost = -np.asarray(sim, dtype=float)
    flip = cost.shape[0] > cost.shape[1]
    if flip:
        cost = cost.T
    n, m = cost.shape
    u, v, way, owner = np.zeros(n + 1), np.zeros(m + 1), np.zeros(m + 1, int), np.zeros(m + 1, int)
    for i in range(1, n + 1):
        owner[0], j0 = i, 0
        least, used = np.full(m + 1, np.inf), np.zeros(m + 1, bool)
        while owner[j0] != 0 or j0 == 0:
            used[j0] = True
            i0 = owner[j0]
            free = ~used
            free[0] = False
            now = cost[i0 - 1] - u[i0] - v[1:]
            better = free[1:] & (now < least[1:])
            least[1:][better] = now[better]
            way[1:][better] = j0
            j1 = int(np.flatnonzero(free)[np.argmin(least[free])])
            step = least[j1]
            u[owner[used]] += step
            v[used] -= step
            least[~used] -= step
            j0 = j1
            if owner[j0] == 0:
                break
        while j0:
            owner[j0] = owner[way[j0]]
            j0 = way[j0]
    match = np.full(n, -1)
    for j in range(1, m + 1):
        if owner[j]:
            match[owner[j] - 1] = j - 1
    if not flip:
        return match
    back = np.full(m, -1)
    back[match] = np.arange(n)
    return back


def main():
    repo, weights, data, out = sys.argv[1:5]
    model, greedy = load(repo, weights)
    scenes = sorted(p for p in Path(data).glob("*/*") if p.is_dir())
    rows, start = [], time.time()
    for scene in scenes:
        codes = []
        for scan in sorted(scene.glob("*.npz")):
            pc = torch.from_numpy(np.load(scan)["pc"]).float().transpose(-1, -2)
            with torch.no_grad():
                codes.append(model.encode(pc)["z_inv"])
        first = torch.nn.functional.normalize(codes[0], dim=1)
        for k, code in enumerate(codes[1:], 1):
            sim = (first @ torch.nn.functional.normalize(code, dim=1).T).numpy()
            rows.append(
                {
                    "scene": scene.relative_to(data).as_posix(),
                    "scan": k,
                    "objects": len(sim),
                    "greedy": greedy(codes[0], code)["matches0"].tolist(),
                    "hungarian": hungarian(sim).tolist(),
                }
            )
        if len(rows) % 40 == 0:
            print(f"{len(rows)} pairs after {time.time() - start:.0f} s", flush=True)
    Path(out).write_text(json.dumps(rows) + "\n", newline="\n")
    print(f"{len(scenes)} scenes, {len(rows)} scan pairs, {time.time() - start:.0f} s on CPU")
    for name in ("greedy", "hungarian"):
        right = [sum(m == i for i, m in enumerate(r[name])) for r in rows]
        total = [r["objects"] for r in rows]
        share = 100 * np.array(right) / np.array(total)
        levels = " ".join(f"@{x}: {100 * np.mean(share >= x):.2f}" for x in (25, 50, 75, 100))
        print(
            f"{name:10s} instance recall {100 * sum(right) / sum(total):.2f}  scene recall {levels}"
        )


if __name__ == "__main__":
    main()
