"""How far apart in size are objects that 3RScan lists as interchangeable? Development rooms only."""

import json
from pathlib import Path

import numpy as np

from psm.threerscan import load_metadata, object_labels

meta = load_metadata(Path("data/3rscan/meta/3RScan.json"))
ratios = []
for room in json.loads(Path("splits/3rscan_dev.json").read_text())["rooms"]:
    labels = object_labels(Path("data/3rscan/raw/dev") / room["room"])
    for group in meta[room["room"]]["ambiguity"]:
        for p in group:
            i, j = p["instance_source"], p["instance_target"]
            if i < j and i in labels and j in labels:
                a, b = (
                    np.maximum(np.sort(labels[k]["obb"]["axesLengths"]), 0.05) for k in (i, j)
                )
                ratios.append(np.maximum(a / b, b / a).max())
r = np.array(ratios)
print(f"{len(r)} listed pairs; {(r > 1.2).sum()} differ by more than a factor of 1.2 on some side,")
print(f"{(r > 1.5).sum()} by more than 1.5; largest {r.max():.2f}")
