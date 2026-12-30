"""The robot test in counts, room by room (docs/DECISIONS.md D52): two rooms allow no intervals.

python robot/table.py DATA RUN [RUN ...]        writes counts.md and counts.json into every RUN
"""

import json
import sys
from pathlib import Path

from psm.eval.report import judge_run

NAMES = {
    "ours": "Ours",
    "single_hypothesis": "Ours, one explanation",
    "persistence_map": "HiPer-style",
    "greedy_map": "ConceptGraphs-style",
    "last_sighting": "Last sighting",
    "latest_view": "Latest view",
}
KINDS = ("same_object", "left_right", "last_seen")
HEAD = (
    "System", "Best guess right", *(f"… {k.replace('_', ' ')}" for k in KINDS),
    "Answered", "of these right", "“Unknown” when nothing settles it", "Needless “unknown”",
)  # fmt: skip


def count(rows):
    """Numbers of questions only; every rate can be worked out from them."""
    said = [r for r in rows if r.answered]
    settled = [r for r in rows if r.supported]
    return {
        "questions": len(rows),
        "right": sum(r.correct for r in rows),
        "by_kind": {
            k: [sum(r.correct for r in rows if r.type == k), sum(r.type == k for r in rows)]
            for k in KINDS
        },
        "answered": len(said),
        "answered_right": sum(r.correct for r in said),
        "unsettled": len(rows) - len(settled),
        "unknown_unsettled": sum(not r.answered for r in rows if not r.supported),
        "settled": len(settled),
        "unknown_settled": sum(not r.answered for r in settled),
    }


def main(data, *runs):
    for run in map(Path, runs):
        info = json.loads((run / "run.json").read_text())
        judged = judge_run(Path(data), run, info["config"]["scoring"])
        rooms = sorted({r.room for r in judged["ours"]})
        found = {
            room: {n: count([r for r in judged[n] if r.room == room]) for n in NAMES}
            for room in rooms
        }
        text = "# The robot test in counts\n\nWritten by `robot/table.py`. Do not edit.\n"
        for room, systems in found.items():
            text += f"\n## {room}: {systems['ours']['questions']} questions\n\n"
            text += "| " + " | ".join(HEAD) + " |\n" + "|---" * len(HEAD) + "|\n"
            for name, c in systems.items():
                cells = [
                    NAMES[name],
                    f"{c['right']} of {c['questions']}",
                    *(f"{a} of {b}" for a, b in c["by_kind"].values()),
                    f"{c['answered']} of {c['questions']}",
                    f"{c['answered_right']} of {c['answered']}",
                    f"{c['unknown_unsettled']} of {c['unsettled']}",
                    f"{c['unknown_settled']} of {c['settled']}",
                ]
                text += "| " + " | ".join(cells) + " |\n"
        (run / "counts.md").write_text(text, encoding="utf-8", newline="\n")
        (run / "counts.json").write_text(json.dumps(found, indent=1) + "\n", newline="\n")
        print(f"{run}\n{text}")


if __name__ == "__main__":
    main(*sys.argv[1:])
