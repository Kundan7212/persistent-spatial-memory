"""How much does our method gain from knowing that nothing moves during a 3RScan visit?

Only our two versions use this fact. Here ours is run without it, with the same left-out identity
weights and the same calibration procedure, and compared with the committed runs.
Development rooms only. Found by an independent review after the freeze (D33); no setting depends
on it. decision.json holds its curves and threshold for the same comparison on held-out rooms.
Usage: python report/told.py DATA_DIR OUT_DIR [LEFT_OUT_JSON USUAL_RUN]   (3RScan development rooms)
"""

import json
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from fit_decision import fit_system

from psm.cli import read_config, settings_of
from psm.eval.report import judge_run, write_report
from psm.io import read_jsonl, read_room
from psm.perception import Perceiver
from psm.runner import answer_all, load_questions

CONFIG, TIER = Path("configs/3rscan_dev.yaml"), "3rscan"


def one(job):
    folder, questions, settings = job
    log = read_room(folder)[0]
    return [a.record() + "\n" for a in answer_all("ours", log, questions, settings, Perceiver())]


def main(data: Path, out: Path, weights: Path, usual: Path) -> None:
    config = read_config(CONFIG)
    config.pop("decision")
    left_out = json.loads(weights.read_text())
    own = out / "own_confidence"
    own.mkdir(parents=True, exist_ok=True)
    jobs = []
    for room, questions in load_questions(data / "queries.jsonl").items():
        memory = config["memory"] | {"weights": left_out[room], "moves_within_visit": True}
        jobs.append((data / "obs" / room, questions, settings_of(config | {"memory": memory})))
    with ProcessPoolExecutor(4) as pool:
        lines = [line for room in pool.map(one, jobs) for line in room]
    (own / "predictions_ours_not_told.jsonl").write_text("".join(lines), newline="\n")
    rows = judge_run(data, own, config["scoring"])["ours_not_told"]
    answers = read_jsonl(own / "predictions_ours_not_told.jsonl")
    right = {r.query_id: r.correct for r in rows}
    decided, decision, _ = fit_system(answers, read_jsonl(data / "queries.jsonl"), right)
    (out / "decision.json").write_text(json.dumps(decision, indent=1) + "\n", newline="\n")
    text = "".join(json.dumps(a, sort_keys=True, separators=(",", ":")) + "\n" for a in decided)
    (out / "predictions_ours_not_told.jsonl").write_text(text, newline="\n")
    for name in ("ours", "persistence_map", "greedy_map", "last_sighting"):
        file = f"predictions_{name}.jsonl"
        shutil.copyfile(usual / file, out / file)
    write_report(data, out, config["scoring"])


if __name__ == "__main__":
    more = sys.argv[3:] or [f"runs/v3_facts/left_out_{TIER}.json", f"runs/v3_{TIER}_leave_one_out"]
    main(*(Path(x) for x in [*sys.argv[1:3], *more]))
