"""What the corrected label rule changed (docs/DECISIONS.md, D35). Needs git, but no data.

Compares the committed judgements from before the correction with the present ones: which labels
differ, and which figures. Any other difference, in an answer or a figure, stops the script.
Usage: python report/label_change.py RUN_DIR [RUN_DIR ...]
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from records import load

from psm.eval.score import metrics
from psm.io import read_jsonl

BEFORE = "e809d86"  # the last commit with the old rule
FIGURES = {
    "correct_abstention": "Correct “unknown”",
    "unsupported_wrong": "Unsupported and wrong",
    "unsupported_lucky": "Unsupported, lucky",
    "missed_answers": "Missed answers",
    "unanswerable_share": "Cannot be answered",
}
LABEL = {"supported", "reason", "assumption_broken"}


def compare(run: Path) -> None:
    with tempfile.TemporaryDirectory() as name:
        old_run = Path(name)
        text = subprocess.run(
            ["git", "show", f"{BEFORE}:{run.as_posix()}/judged.jsonl"],
            check=True,
            capture_output=True,
        ).stdout
        (old_run / "judged.jsonl").write_bytes(text)
        before, old = read_jsonl(old_run / "judged.jsonl"), load(old_run)
    after, new = read_jsonl(run / "judged.jsonl"), load(run)
    changed = []
    for a, b in zip(before, after, strict=True):
        if a != b:
            keys = {k for k in a if a[k] != b[k]}
            if a["query_id"] != b["query_id"] or not keys <= LABEL:
                raise SystemExit(f"FAILED: {b['query_id']} changed in {keys - LABEL}")
            changed.append(f"{b['query_id']} ({b['reason'] or 'answerable'})")
    print(f"{run.as_posix()}: {len(changed)} of {len(after)} labels changed")
    if not changed:
        print("No figure changed.\n")
        return
    print(f"  {', '.join(changed)}\n")
    print(f"| System | {' | '.join(FIGURES.values())} |\n|{' --- |' * (len(FIGURES) + 1)}")
    for system in new:
        a, b = metrics(old[system]), metrics(new[system])
        if any(repr(a[k]) != repr(b[k]) for k in a if k not in FIGURES):
            raise SystemExit(f"FAILED: another figure of {system} changed as well")
        cells = [f"{100 * a[k]:.1f} → {100 * b[k]:.1f}" for k in FIGURES]
        print(f"| {system} | {' | '.join(cells)} |")
    print("\nIn %. Answers, coverage, accuracy, AURC, ECE, Brier and positions are the same.\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    for folder in sys.argv[1:]:
        compare(Path(folder))
