"""Write configs/frozen.yaml: the position tolerance and both limits, in one place to read.

The runs read the same values from the files named in it; tests/test_frozen.py compares them.
Usage: python scripts/write_frozen.py
"""

from pathlib import Path

import yaml

from psm.cli import read_config

if __name__ == "__main__":
    tiers = {t: read_config(Path(f"configs/{t}_heldout.yaml")) for t in ("3rscan", "synthetic")}
    margins = {c["scoring"]["box_margin"] for c in tiers.values()}
    assert len(margins) == 1
    values = {
        "position_tolerance_m": margins.pop(),
        "confidence_threshold": {
            t: {n: d["threshold"] for n, d in c["decision"].items()} for t, c in tiers.items()
        },
        "settled_threshold": {
            t: {n: d.get("settled", 0.0) for n, d in c["decision"].items()}
            for t, c in tiers.items()
        },
        "read_from": [f"configs/{t}_heldout.yaml" for t in tiers]
        + [f"configs/{k}_{t}.json" for k in ("decision", "identity") for t in tiers],
    }
    text = (  # a chance below either limit gives "unknown"
        "# Settings chosen on development rooms and fixed by the tag freeze-v3.\n"
        "# Written by scripts/write_frozen.py. How they were chosen: EVAL_PROTOCOL.md section 10.\n"
        "# Tolerance: metres a 'last seen' position may lie outside the object's true box.\n"
    )
    Path("configs/frozen.yaml").write_text(
        text + yaml.safe_dump(values, sort_keys=False), newline="\n"
    )
