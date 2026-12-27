"""What if our disputed labelling rules were the other way round? (EVAL_PROTOCOL section 6)

Relabels the same questions with one rule reversed at a time and scores the same saved answers.
Accuracy cannot change, because it is judged against the world; what counts as answerable can.
Usage: python scripts/label_sensitivity.py CONFIG DATA_DIR RUN_DIR
"""

import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from psm.cli import read_config
from psm.eval.evidence import FLIPS, RoomEvidence
from psm.eval.make_queries import label
from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room
from psm.store import AsOfStore

SHOWN = ("last_sighting", "persistence_map", "ours", "single_hypothesis")


def one(job):
    data, room, queries = job
    truth = load_truth(data / "truth" / f"{room}.json")
    evidence = RoomEvidence(truth, AsOfStore(read_room(data / "obs" / room)[0]).view(1e18).frames)

    def sight(ref):
        frame, box = ref["frame_id"], ref["box_id"]
        return evidence.t[frame], frame, box, truth.boxes[frame][box]

    out = {}
    for flip in (None, *FLIPS):
        for q in queries:
            as_of = evidence.at(q["t"], frozenset([flip] if flip else []))
            b = sight(q["box_b"]) if q["box_b"] else None
            out[(flip, q["query_id"])] = label(as_of, q["type"], sight(q["box_a"]), b)["supported"]
    return out


if __name__ == "__main__":
    config, data, run = read_config(Path(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3])
    rooms = defaultdict(list)
    for q in read_jsonl(data / "queries.jsonl"):
        rooms[q["room"]].append(q)
    with ProcessPoolExecutor(4) as pool:
        jobs = [(data, r, qs) for r, qs in rooms.items()]
        supported = {k: v for part in pool.map(one, jobs) for k, v in part.items()}
    saved = {x["query_id"]: x["supported"] for x in read_jsonl(data / "truth" / "labels.jsonl")}
    if any(supported[(None, i)] != s for i, s in saved.items()):
        raise SystemExit("FAILED: relabelling with no rule reversed does not give the saved labels")
    judged = judge_run(data, run, config["scoring"])
    print("| Rule reversed | Labels changed | System | Correct 'unknown' | Unsupported and wrong |")
    print("| --- | --- | --- | --- | --- |")
    for flip in (None, *FLIPS):
        changed = sum(supported[(flip, i)] != s for i, s in saved.items())
        for name in SHOWN:
            m = metrics([replace(r, supported=supported[(flip, r.query_id)]) for r in judged[name]])
            print(
                f"| {flip or 'none'} | {changed} of {len(saved)} | {name} | "
                f"{100 * m['correct_abstention']:.1f}% | {100 * m['unsupported_wrong']:.1f}% |"
            )
    for flip, text in FLIPS.items():
        print(f"\n{flip}: {text}")
