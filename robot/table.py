"""The robot test in counts, room by room (docs/DECISIONS.md D52): two rooms allow no intervals.

python robot/table.py DATA RUN [RUN ...]    writes counts.md and counts.json into every RUN
python robot/table.py check [RUN ...]       counts again from the committed records, without data
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
import records

from psm.eval.report import judge_run
from psm.eval.score import accuracy_at
from psm.io import read_jsonl

NAMES = {
    "ours": "Ours",
    "single_hypothesis": "Ours, one explanation",
    "persistence_map": "HiPer-style",
    "greedy_map": "ConceptGraphs-style",
    "last_sighting": "Last sighting",
    "latest_view": "Latest view",
}
KINDS = ("same_object", "left_right", "last_seen")
CASES = {  # what happened to A or B; a question can be in several rows
    "moved": "moved",
    "removed": "gone when the question is asked",
    "appeared": "not there in the first visit",
    "none": "none of these three",
    "missed_detection": "not boxed in a picture that shows it",
}
HEAD = (
    "System", "Best guess right", *(f"… {k.replace('_', ' ')}" for k in KINDS),
    "Right at 80% coverage", "Answered", "of these right", "“Unknown” when nothing settles it",
    "Needless “unknown”",
)  # fmt: skip


def tags_of(folder):
    """What happened to the things of every question, as noted when the questions were drawn."""
    out = {q["query_id"]: set(q["case_tags"]) for q in read_jsonl(folder / "queries.jsonl")}
    changes = {"moved", "removed", "appeared"}
    return {n: tags | (set() if tags & changes else {"none"}) for n, tags in out.items()}


def count(rows, tags):
    """Numbers of questions, and the share that is right at 80% coverage as in all other tests."""
    said = [r for r in rows if r.answered]
    settled = [r for r in rows if r.supported]
    of_case = {c: [r for r in rows if c in tags[r.query_id]] for c in CASES}
    return {
        "questions": len(rows),
        "right": sum(r.correct for r in rows),
        "by_kind": {
            k: [sum(r.correct for r in rows if r.type == k), sum(r.type == k for r in rows)]
            for k in KINDS
        },
        "by_case": {c: [sum(r.correct for r in own), len(own)] for c, own in of_case.items()},
        "at_80": None if (share := accuracy_at(rows, 0.8)) is None else round(share, 4),
        "answered": len(said),
        "answered_right": sum(r.correct for r in said),
        "unsettled": len(rows) - len(settled),
        "unknown_unsettled": sum(not r.answered for r in rows if not r.supported),
        "settled": len(settled),
        "unknown_settled": sum(not r.answered for r in settled),
    }


def tell(judged, tags):
    """All counts, for a program and for a reader."""
    rooms = sorted({r.room for r in judged["ours"]})
    found = {
        room: {n: count([r for r in judged[n] if r.room == room], tags) for n in NAMES}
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
                "not reached" if c["at_80"] is None else f"{c['at_80']:.1%}",
                f"{c['answered']} of {c['questions']}",
                f"{c['answered_right']} of {c['answered']}",
                f"{c['unknown_unsettled']} of {c['unsettled']}",
                f"{c['unknown_settled']} of {c['settled']}",
            ]
            text += "| " + " | ".join(cells) + " |\n"
        text += "\nBest guess right, by what happened to the things asked about:\n\n"
        text += "| A or B … | Questions | " + " | ".join(NAMES.values()) + " |\n"
        text += "|---" * (2 + len(NAMES)) + "|\n"
        for case, words in CASES.items():
            cells = [str(c["by_case"][case][0]) for c in systems.values()]
            text += f"| {words} | {systems['ours']['by_case'][case][1]} | {' | '.join(cells)} |\n"
    return json.dumps(found, indent=1) + "\n", text


def check(*runs):
    for run in map(Path, runs or sorted(p.parent for p in Path("runs").glob("robot_*/counts.md"))):
        judged = records.load(run)
        records.same_answers(run, judged)
        for name, new in zip(("counts.json", "counts.md"), tell(judged, tags_of(run)), strict=True):
            if (run / name).read_text(encoding="utf-8") != new:
                raise SystemExit(f"FAILED: {run}: {name} says something else")
        print(f"{run.as_posix()}: counts.md and counts.json written again, equal")


def main(data, *runs):
    if data == "check":
        return check(*runs)
    for run in map(Path, runs):
        info = json.loads((run / "run.json").read_text())
        judged = judge_run(Path(data), run, info["config"]["scoring"])
        found, text = tell(judged, tags_of(Path(data)))
        (run / "counts.md").write_text(text, encoding="utf-8", newline="\n")
        (run / "counts.json").write_text(found, newline="\n")
        print(f"{run}\n{text}")


if __name__ == "__main__":
    main(*sys.argv[1:])
