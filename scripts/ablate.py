"""Take one part out of our method at a time (EVAL_PROTOCOL section 8).

Each version gets its own calibration and threshold, always from the other rooms, so a part only
counts if calibration cannot make up for it. "no_calibration" keeps the hand-set confidences and
the provisional threshold 0.5. The identity weights are those fitted without the room. Where a
part changes what is fitted, the weights are fitted again without it: files beside LEFT_OUT_JSON
with the part's name added.
Usage: python scripts/ablate.py CONFIG DATA_DIR LEFT_OUT_JSON RAW_RUN OUTPUT_DIR
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from fit_decision import fit_system

from psm.cli import read_config, settings_of
from psm.eval.report import judge_run, write_report
from psm.io import read_jsonl, read_room
from psm.perception import Perceiver
from psm.runner import answer_all, load_questions

WORKERS = 6
PARTS = {  # settings changed, and which weights
    "no_visibility": ({"visibility": False}, ""),
    "no_answerability": ({"answerability": False}, ""),
    "no_position_spread": ({"position_spread": False}, ""),
    "no_outlines": ({"outlines": False}, ""),
    "one_hop": ({"hops": 1}, ""),
    "fitted_on_pairs": ({}, "_pairs"),
    "sizes_as_measured": ({"cut_sizes": False}, "_sizes_as_measured"),
}


def one(job):
    folder, questions, configs = job
    log, perceive = read_room(folder)[0], Perceiver()
    return [
        [a.record() + "\n" for a in answer_all("ours", log, questions, settings_of(c), perceive)]
        for c in configs
    ]


def save(path, answers):
    lines = [json.dumps(a, sort_keys=True, separators=(",", ":")) + "\n" for a in answers]
    path.write_text("".join(lines), newline="\n")


if __name__ == "__main__":
    config, data = read_config(Path(sys.argv[1])), Path(sys.argv[2])
    fitted, raw, out = Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5]
    weights = {
        end: json.loads(fitted.with_stem(fitted.stem + end).read_text())
        for end in {end for _, end in PARTS.values()}
    }
    config.pop("decision", None)
    out, own = Path(out), Path(out) / "own_confidence"
    own.mkdir(parents=True, exist_ok=True)
    jobs = []
    for room, questions in load_questions(data / "queries.jsonl").items():
        versions = [
            config | {"memory": config["memory"] | {"weights": weights[end][room]} | changed}
            for changed, end in PARTS.values()
        ]
        jobs.append((data / "obs" / room, questions, versions))
    with ProcessPoolExecutor(WORKERS) as pool:
        done = list(pool.map(one, jobs))
    for i, name in enumerate(PARTS):
        lines = [line for room in done for line in room[i]]
        (own / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")
    for name in ("ours", "single_hypothesis"):
        text = (raw / f"predictions_{name}.jsonl").read_text()
        (own / f"predictions_{name}.jsonl").write_text(text, newline="\n")
    queries = read_jsonl(data / "queries.jsonl")
    for name, rows in judge_run(data, own, config["scoring"]).items():
        answers = read_jsonl(own / f"predictions_{name}.jsonl")
        if name == "ours":
            save(out / "predictions_no_calibration.jsonl", answers)
        right = {r.query_id: r.correct for r in rows}
        settled = {r.query_id: r.supported for r in rows}
        save(out / f"predictions_{name}.jsonl", fit_system(answers, queries, right, settled)[0])
    write_report(data, out, config["scoring"])
