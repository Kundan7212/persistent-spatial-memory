"""Encode every prepared object with the released Living Scenes encoder and match visits.

Same steps as `eval_3rscan_matching` in the authors' eval_3rscan.py: objects with at least 1024
points, farthest point sampling to 1024, first visit matched against each later visit.
Saves matches and similarities, so scoring needs no PyTorch.

Usage: python match.py LIVING_SCENES_DIR WEIGHTS PREPARED_DIR OUTPUT_JSON [SHARD SHARDS]
Run in the Living Scenes environment.
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from common import load

MIN_POINTS = 1024  # from eval_3rscan.py


def main():
    repo, weights, prepared, out = sys.argv[1:5]
    shard, shards = (int(x) for x in sys.argv[5:7]) if len(sys.argv) > 5 else (0, 1)
    if shards > 1:
        torch.set_num_threads(max(1, 8 // shards))
    model, greedy = load(repo, weights)
    prepared, start, rows = Path(prepared), time.time(), []
    rooms = json.loads((prepared / "rooms.json").read_text())[shard::shards]

    def encode(visit):
        clouds = np.load(prepared / f"{visit}.npz")
        ids, codes = [], []
        for name in clouds.files:
            points = torch.from_numpy(clouds[name]).float()
            if len(points) < MIN_POINTS:
                continue
            with torch.no_grad():
                code = model.encode_fps(points.T[None], torch.ones(1, 1, len(points)).bool())
            ids.append(int(name[1:]))
            codes.append(code["z_inv"])
        return ids, torch.cat(codes) if codes else None

    for n, room in enumerate(rooms):
        ref_ids, ref = encode(room["visits"][0])
        for visit in room["visits"][1:]:
            ids, codes = encode(visit)
            if ref is None or codes is None:
                continue
            a, b = (torch.nn.functional.normalize(c, dim=1) for c in (ref, codes))
            match = greedy(ref, codes)["matches0"].tolist()
            rows.append(
                {
                    "room": room["room"],
                    "visit": visit,
                    "first": ref_ids,
                    "later": ids,
                    "greedy": match,
                    "similarity": np.round((a @ b.T).numpy(), 5).tolist(),
                }
            )
        print(f"{n + 1}/{len(rooms)} rooms, {time.time() - start:.0f} s", flush=True)
    Path(out).write_text(json.dumps(rows) + "\n", newline="\n")


if __name__ == "__main__":
    main()
