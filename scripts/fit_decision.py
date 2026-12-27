"""Fit every system's calibration and answer threshold on development rooms.

Input: a run without a `decision` block, so its confidences are the systems' own. For the tables,
each room is decided by curves and a threshold fitted on the other rooms; those answers go to
OUT_DIR. The values fitted on all rooms go to DECISION_JSON, for use on new rooms.
Rule for the threshold: docs/EVAL_PROTOCOL.md section 10, the same for all systems.
Usage: python scripts/fit_decision.py CONFIG DATA_DIR RAW_RUN OUT_DIR DECISION_JSON [plain]
"plain" leaves out the offsets per reason, for comparison.
"""

import json
import sys
from pathlib import Path

from psm.calibrate import choose_threshold, decide, fit_curve
from psm.cli import read_config
from psm.eval.report import judge_run, write_report
from psm.io import read_jsonl
from psm.schema import rounded
from psm.systems import UNKNOWN, UNSURE

TARGET = 0.9  # accuracy the answers given must reach


def cause(answer):
    return answer["reason"].removeprefix(UNSURE)


def curves_of(answers, right, use_reasons=True):
    """`answers` are (type, saved answer) pairs with a guess."""
    kinds = sorted({k for k, _ in answers})
    return {
        kind: fit_curve(
            [(a["confidence"], cause(a), right[a["query_id"]]) for k, a in answers if k == kind],
            use_reasons,
        )
        for kind in kinds
    }


def left_out(answers, queries, right, use_reasons=True):
    """Every answer decided by curves and a threshold that never saw its room.

    Also returns (confidence, right?) of each guess that could be given as an answer, by query.
    """
    room = {q["query_id"]: q["room"] for q in queries}
    kind = {q["query_id"]: q["type"] for q in queries}
    guessed = [(kind[a["query_id"]], a) for a in answers if a["guess"] is not None]
    found, usable = {}, {}
    for r in sorted(set(room.values())):
        rest = [(k, a) for k, a in guessed if room[a["query_id"]] != r]
        curves = curves_of(rest, right, use_reasons)
        for k, a in guessed:
            i = a["query_id"]
            if room[i] == r:
                found[i] = decide(curves, k, cause(a), a["guess"], a["confidence"], 0.0)
                if found[i][2]:
                    usable[i] = (found[i][1], right[i])
    limit = {
        r: choose_threshold([v for i, v in usable.items() if room[i] != r], TARGET)[0]
        for r in set(room.values())
    }
    out = []
    for a in answers:
        i = a["query_id"]
        if i in found:
            guess, p, may = found[i]
            said = may and p >= limit[room[i]]
            a = a | {
                "guess": guess,
                "confidence": rounded(p),
                "value": guess if said else UNKNOWN,
                "reason": cause(a) if said else UNSURE + cause(a),
            }
        out.append(a)
    return out, usable


def fit_system(answers, queries, right, use_reasons=True):
    """Left-out answers, plus the threshold and curves for new rooms."""
    kind = {q["query_id"]: q["type"] for q in queries}
    decided, usable = left_out(answers, queries, right, use_reasons)
    threshold, reached = choose_threshold(list(usable.values()), TARGET)
    guessed = [(kind[a["query_id"]], a) for a in answers if a["guess"] is not None]
    curves = curves_of(guessed, right, use_reasons)
    return decided, {"threshold": threshold, "curves": curves}, reached


if __name__ == "__main__":
    config, data = read_config(Path(sys.argv[1])), Path(sys.argv[2])
    raw, out, target = Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5])
    queries, use_reasons = read_jsonl(data / "queries.jsonl"), "plain" not in sys.argv
    out.mkdir(parents=True, exist_ok=True)
    decision = {}
    for name, rows in judge_run(data, raw, config["scoring"]).items():
        right = {r.query_id: r.correct for r in rows}
        answers = read_jsonl(raw / f"predictions_{name}.jsonl")
        decided, decision[name], reached = fit_system(answers, queries, right, use_reasons)
        lines = [json.dumps(a, sort_keys=True, separators=(",", ":")) + "\n" for a in decided]
        (out / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")
        note = "" if reached else f"  ({TARGET:.0%} accuracy is out of reach at any threshold)"
        print(f"{name}: threshold {decision[name]['threshold']:.4f}{note}")
    decision = {n: decision[n] for n in config["systems"]}
    target.write_text(json.dumps(decision, indent=1) + "\n", newline="\n")
    write_report(data, out, config["scoring"])
