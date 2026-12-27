"""Query records and judged answers, so results can be checked without the 3RScan data.

export: reads a run and its data folder, writes queries.jsonl and judged.jsonl beside the answers.
        judged.jsonl says, per question and system, whether it was answered, right and supported.
        It holds no position, image or label from 3RScan.
check:  recomputes every table number in metrics.json from judged.jsonl alone, and that the answers
        judged are the committed ones. Needs no data. Fails on any difference.
Usage: python report/records.py export CONFIG DATA_DIR RUN_DIR
       python report/records.py check [RUN_DIR ...]      (default: every run with judged.jsonl)
"""

import json
import math
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

from psm.eval.report import SLICES, judge_run
from psm.eval.score import Row, metrics
from psm.io import read_jsonl

SHARED = ("query_id", "room", "type", "supported", "ambiguous", "small")


def export(config: Path, data: Path, run: Path) -> None:
    from psm.cli import read_config

    lines: dict[str, dict] = {}
    for system, rows in judge_run(data, run, read_config(config)["scoring"]).items():
        for r in rows:
            values = asdict(r)
            line = lines.setdefault(r.query_id, {k: values[k] for k in SHARED} | {"systems": {}})
            line["systems"][system] = {k: v for k, v in values.items() if k not in SHARED}
    text = "".join(json.dumps(x, separators=(",", ":")) + "\n" for x in lines.values())
    (run / "judged.jsonl").write_text(text, newline="\n")
    shutil.copyfile(data / "queries.jsonl", run / "queries.jsonl")


def load(run: Path) -> dict[str, list[Row]]:
    out: dict[str, list[Row]] = {}
    for x in read_jsonl(run / "judged.jsonl"):
        shared = {k: x[k] for k in SHARED}
        for system, values in x["systems"].items():
            out.setdefault(system, []).append(Row(**shared, **values))
    return out


def same(a: float | None, b: float | None) -> bool:
    return a == b or (a is not None and b is not None and math.isclose(a, b, abs_tol=1e-9))


def check(run: Path) -> None:
    saved = json.loads((run / "metrics.json").read_text())["metrics"]
    judged = load(run)
    if set(judged) != set(saved):
        raise SystemExit(f"FAILED: {run}: other systems than in metrics.json")
    count = 0
    for system, rows in judged.items():
        answers = {a["query_id"]: a for a in read_jsonl(run / f"predictions_{system}.jsonl")}
        for r in rows:
            a = answers[r.query_id]
            if (a["value"] != "unknown", a["confidence"]) != (r.answered, r.confidence):
                raise SystemExit(f"FAILED: {run}: {system} {r.query_id} was judged differently")
        for part, pick in SLICES.items():
            found = metrics([r for r in rows if pick(r)])
            wrong = [k for k in found if not same(found[k], saved[system][part][k])]
            if wrong:
                raise SystemExit(f"FAILED: {run}: {system}, {part}: {wrong}")
            count += len(found)
    print(f"{run.as_posix()}: {count} numbers recomputed, all equal")


if __name__ == "__main__":
    if sys.argv[1] == "export":
        export(*map(Path, sys.argv[2:5]))
    else:
        runs = [Path(x) for x in sys.argv[2:]] or sorted(
            p.parent for p in Path("runs").glob("*/judged.jsonl")
        )
        for folder in runs:
            check(folder)
