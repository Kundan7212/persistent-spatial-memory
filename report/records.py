"""Query records and judged answers, so results can be checked without the 3RScan data.

export: reads a run and its data folder, writes queries.jsonl and judged.jsonl beside the answers.
        judged.jsonl says, per question and system, whether it was answered, right and supported.
        It holds no position, image or label from 3RScan.
check:  writes table.md and metrics.json again from these two files alone and compares them with the
        committed ones, intervals included. Also checks that the answers judged are the committed
        ones. Needs no data. Fails on any difference.
Usage: python report/records.py export CONFIG DATA_DIR RUN_DIR
       python report/records.py check [RUN_DIR ...]      (default: every run with judged.jsonl)
"""

import json
import math
import shutil
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

from psm.eval import report
from psm.eval.report import judge_run
from psm.eval.score import Row
from psm.io import read_jsonl

SHARED = ("query_id", "room", "type", "supported", "ambiguous", "small")
WHY = ("reason", "assumption_broken")  # of our support label, only counted in the table


def export(config: Path, data: Path, run: Path) -> None:
    from psm.cli import read_config

    lines: dict[str, dict] = {}
    labels = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
    for system, rows in judge_run(data, run, read_config(config)["scoring"]).items():
        for r in rows:
            values = asdict(r)
            start = {k: values[k] for k in SHARED} | {k: labels[r.query_id][k] for k in WHY}
            line = lines.setdefault(r.query_id, start | {"systems": {}})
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


def differs(a, b, where=""):
    """The first place where two saved results differ by more than rounding, or None."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return f"{where}: other entries"
        return next((d for k in a if (d := differs(a[k], b[k], f"{where}/{k}"))), None)
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return next((d for x, y in zip(a, b, strict=True) if (d := differs(x, y, where))), None)
    if isinstance(a, float) and isinstance(b, float):
        close = math.isclose(a, b, abs_tol=1e-9) or (math.isnan(a) and math.isnan(b))
        return None if close else f"{where}: {a} is not {b}"
    return None if a == b else f"{where}: {a} is not {b}"


def same_answers(run: Path, judged: dict[str, list[Row]]) -> None:
    """The answers judged are the committed ones."""
    for system, rows in judged.items():
        answers = {a["query_id"]: a for a in read_jsonl(run / f"predictions_{system}.jsonl")}
        for r in rows:
            a = answers[r.query_id]
            if (a["value"] != "unknown", a["confidence"]) != (r.answered, r.confidence):
                raise SystemExit(f"FAILED: {run}: {system} {r.query_id} was judged differently")


def check(run: Path) -> None:
    saved, judged = json.loads((run / "metrics.json").read_text()), load(run)
    same_answers(run, judged)
    with tempfile.TemporaryDirectory() as name:
        new = Path(name)
        (new / "truth").mkdir()
        shutil.copyfile(run / "queries.jsonl", new / "queries.jsonl")
        shutil.copyfile(run / "judged.jsonl", new / "truth" / "labels.jsonl")
        with patch.object(report, "judge_run", lambda *_: judged):
            report.write_report(new, new, saved["scoring"])
        wrong = differs(json.loads((new / "metrics.json").read_text()), saved, "metrics.json")
        if wrong:
            raise SystemExit(f"FAILED: {run}: {wrong}")
        lines = [(p / "table.md").read_text().splitlines() for p in (new, run)]
        if lines[0] != lines[1]:
            bad = next((b for a, b in zip(*lines, strict=False) if a != b), "other length")
            raise SystemExit(f"FAILED: {run}: table.md: {bad}")
    print(f"{run.as_posix()}: table.md and metrics.json written again, equal")


if __name__ == "__main__":
    if sys.argv[1] == "export":
        export(*map(Path, sys.argv[2:5]))
    else:
        runs = [Path(x) for x in sys.argv[2:]] or sorted(
            p.parent
            for p in Path("runs").glob("*/judged.jsonl")
            if (p.parent / "metrics.json").exists()  # the robot runs: robot/table.py check
        )
        for folder in runs:
            check(folder)
