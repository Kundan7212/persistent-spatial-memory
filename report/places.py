"""Remembered, current or seen empty: what our method says about a place, and what was true.

Every answer about a place carries a status for each asked object: observed_now (the newest frame
shows it), remembered, or refuted (its last place has since been seen empty). This checks whether
the object really was at the reported place at the time of the question, and shows what the systems
answer to "left or right now?" for each status.
Added after the held-out run (docs/DECISIONS.md D37). Reads saved answers and changes none.
Usage: python report/places.py CONFIG DATA_DIR RUN_DIR > FILE
"""

import sys
from collections import Counter
from pathlib import Path

import numpy as np

from psm.cli import read_config
from psm.eval.report import judge_run
from psm.eval.truth import load_truth
from psm.io import read_jsonl

ORDER = ("observed_now", "remembered", "refuted")
FATES = ("there", "elsewhere or gone", "not recorded")
SHOWN = ("ours", "persistence_map", "greedy_map", "last_sighting", "latest_view")


def there_now(truth, answer, question, margin):
    """Is the asked object, at the time of the question, really at the place the answer reports?
    The same rule as in scoring: at most `margin` outside the object's true box."""
    box, t = question["box_a"], question["t"]
    thing = truth.objects[truth.boxes[box["frame_id"]][box["box_id"]]]
    if thing.uncertain(t):
        return "not recorded"
    i = thing.at(t)
    if i is None:
        return "elsewhere or gone"
    points = np.array(thing.placements[i].points)
    x = np.array(answer["guess"]["position"])
    outside = np.maximum(0, np.maximum(points.min(axis=0) - x, x - points.max(axis=0)))
    return "there" if np.linalg.norm(outside) <= margin + 1e-9 else "elsewhere or gone"


def fates(queries, answers, truths, margin):
    """How often each status went with each fate, over the "last seen" answers with a place."""
    out = Counter()
    for q in queries:
        a = answers[q["query_id"]]
        if q["type"] == "last_seen" and a["location_status"]:
            out[(a["location_status"]["a"], there_now(truths[q["room"]], a, q, margin))] += 1
    return out


def why_not_there(queries, answers, truths, margin):
    """Places called "in view now" where the object was not: was it really in that frame?"""
    wrong = [
        (q, a["guess"]["frame_id"])
        for q in queries
        if q["type"] == "last_seen"
        and (a := answers[q["query_id"]])["location_status"].get("a") == "observed_now"
        and there_now(truths[q["room"]], a, q, margin) == "elsewhere or gone"
    ]
    boxes = {r: t.boxes for r, t in truths.items()}
    asked = [boxes[q["room"]][q["box_a"]["frame_id"]][q["box_a"]["box_id"]] for q, _ in wrong]
    real = sum(
        thing in boxes[q["room"]][f].values() for thing, (q, f) in zip(asked, wrong, strict=True)
    )
    return len(wrong), real


def weakest(answer):
    """The status of a left/right answer is that of its less certain place."""
    found = answer["location_status"].values()
    return max(found, key=ORDER.index) if found else None


def share(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "-"


def tables(queries, saved, judged, truths, margin):
    """`saved` holds the answers of each system by query ID."""
    yield "\n## Is the object really at the reported place at the time of the question?\n"
    yield "All 'last seen' questions with a place, best guesses included.\n"
    yield "| System | Status | Places | " + " | ".join(FATES) + " | Share there |"
    yield "| --- " * 7 + "|"
    for name in SHOWN:
        count = fates(queries, saved[name], truths, margin)
        for s in ORDER:
            n = [count[(s, f)] for f in FATES]
            if sum(n):
                cells = " | ".join(map(str, n))
                yield f"| {name} | {s} | {sum(n)} | {cells} | {share(n[0], n[0] + n[1])} |"
    answers = saved["ours"]
    wrong, real = why_not_there(queries, answers, truths, margin)
    yield f"\nours, observed_now but not there: {wrong}. In {real} of them the object was boxed in"
    yield f"that frame and the place was off; in {wrong - real} another object was taken for it."
    kind = {
        q["query_id"]: weakest(answers[q["query_id"]]) for q in queries if q["type"] == "left_right"
    }
    yield "\n## Left or right now, by the status our method gives\n"
    yield "The same questions for every system. A pair takes the weaker of its two statuses.\n"
    yield "| Status | System | Questions | Can be answered | Answers given | Of these right |"
    yield "| --- " * 6 + "|"
    for s in ORDER:
        for name in SHOWN:
            rows = [r for r in judged[name] if kind.get(r.query_id) == s]
            given = [r for r in rows if r.answered]
            yield (
                f"| {s} | {name} | {len(rows)} | {sum(r.supported for r in rows)} "
                f"| {len(given)} | {sum(r.correct for r in given)} |"
            )
    none = sum(v is None for v in kind.values())
    yield f"\n{none} left/right questions have no status, because no place was found for a box."


if __name__ == "__main__":
    config, data, run = read_config(Path(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3])
    queries = read_jsonl(data / "queries.jsonl")
    rooms = sorted({q["room"] for q in queries})
    truths = {r: load_truth(data / "truth" / f"{r}.json") for r in rooms}
    saved = {
        s: {a["query_id"]: a for a in read_jsonl(run / f"predictions_{s}.jsonl")} for s in SHOWN
    }
    judged, margin = judge_run(data, run, config["scoring"]), config["scoring"]["box_margin"]
    print(f"{len(rooms)} rooms, {len(queries)} questions")
    print("\n".join(tables(queries, saved, judged, truths, margin)))
