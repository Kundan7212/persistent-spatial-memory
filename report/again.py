"""Makes a whole final test again, from nothing, and compares every part of it with the saved one:
pictures, questions, the answers of all six systems, the results table.

    python report/again.py           the 16 synthetic rooms, drawn anew: about two minutes, no data
    python report/again.py 3rscan    the 20 real rooms, out of the raw files of 3RScan, which cannot
                                     be passed on (scripts/download_3rscan.py heldout_v3
                                     --heldout-archives)

It works in a temporary folder and changes nothing. Settings and weights are the frozen ones. On
another kind of processor last digits may differ; then it names the parts that do.
"""

import json
import sys
import tempfile
from pathlib import Path

from psm import cli


def compared(out: Path, saved: Path) -> dict[str, bool]:
    """Every part of a test, and whether it came out as saved."""
    new, old = (json.loads((folder / "run.json").read_text()) for folder in (out, saved))
    same = {
        "settings and weights": new["config_sha256"] == old["config_sha256"],
        "pictures, depth, camera and boxes": new["observations_sha256"]
        == old["observations_sha256"],
        f"{old['queries']} questions": new["queries_sha256"] == old["queries_sha256"],
    }
    files = {f"answers of {s}": f"predictions_{s}.jsonl" for s in old["config"]["systems"]}
    for part, name in (files | {"results table": "table.md"}).items():
        texts = [(folder / name).read_text(encoding="utf-8") for folder in (out, saved)]
        same[part] = texts[0] == texts[1]
    return same


def again(tier: str) -> None:
    saved = Path(f"runs/heldout_v3_{tier}")
    with tempfile.TemporaryDirectory() as folder:
        rooms, out = Path(folder) / "rooms", Path(folder) / "answers"
        config = f"configs/{tier}_heldout.yaml"
        cli.main(["all", "--config", config, "--data", str(rooms), "--out", str(out)])
        parts = compared(out, saved)
    for part, equal in parts.items():
        print(f"{'equal' if equal else 'DIFFERENT'}: {part}")
    if not all(parts.values()):
        raise SystemExit(f"FAILED: not everything came out as saved in {saved.as_posix()}")
    print(f"the whole final test came out as saved in {saved.as_posix()}")


if __name__ == "__main__":
    again(sys.argv[1] if len(sys.argv) > 1 else "synthetic")
