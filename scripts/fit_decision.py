"""Fit every system's calibration and answer threshold on development rooms.

Input: a run without a `decision` block, so its confidences are the systems' own. For the tables,
each room is decided by curves and limits fitted on the other rooms; those answers go to OUT_DIR.
The values fitted on all rooms go to DECISION_JSON, for use on new rooms.
Rule for the limits: docs/EVAL_PROTOCOL.md section 10, the same for all systems.
Usage: python scripts/fit_decision.py CONFIG DATA_DIR RAW_RUN OUT_DIR DECISION_JSON [plain]
"plain" leaves out the offsets per reason, for comparison.
"""

import json
import sys
from pathlib import Path

from psm.calibrate import calibrated, choose_limits, decide, fit_curve
from psm.cli import read_config
from psm.eval.report import judge_run, write_report
from psm.io import read_jsonl
from psm.schema import rounded
from psm.systems import UNKNOWN, UNSETTLED, UNSURE
from psm.systems import cause as named

RIGHT = 0.9  # share of the given answers that must be right
DECLINED = 0.8  # share of the unanswerable questions that must get "unknown"


def cause(answer):
    return named(answer["reason"])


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


def limits_of(found, answers, right, settled):
    """The two limits for these answers, from what is `found` about each: guess, chance right,
    may it be given, chance settled."""
    usable = [i for i in answers if i in found and found[i][2]]
    never = sum(not settled[i] for i in answers) - sum(not settled[i] for i in usable)
    rows = [(found[i][1], right[i], found[i][3], settled[i]) for i in usable]
    return choose_limits(rows, never, RIGHT, DECLINED)


def left_out(answers, queries, right, settled, use_reasons=True):
    """Every answer decided by curves and limits that never saw its room.

    Also returns what these curves say about each guess, by query.
    """
    room = {q["query_id"]: q["room"] for q in queries}
    kind = {q["query_id"]: q["type"] for q in queries}
    guessed = [(kind[a["query_id"]], a) for a in answers if a["guess"] is not None]
    found, names = {}, sorted(set(room.values()))
    for r in names:
        rest = [(k, a) for k, a in guessed if room[a["query_id"]] != r]
        curves, settling = (curves_of(rest, y, use_reasons) for y in (right, settled))
        for k, a in guessed:
            i, why, c = a["query_id"], cause(a), a["confidence"]
            if room[i] == r:
                found[i] = (
                    *decide(curves, k, why, a["guess"], c, 0.0),
                    calibrated(settling, k, why, c),
                )
    limit = {r: limits_of(found, [i for i in room if room[i] != r], right, settled) for r in names}
    out = []
    for a in answers:
        i = a["query_id"]
        if i in found:
            (guess, p, may, q), (sure, clear, _) = found[i], limit[room[i]]
            before = "" if may and p >= sure and q >= clear else UNSETTLED
            before = UNSURE if not may or p < sure else before
            a = a | {
                "guess": guess,
                "confidence": rounded(p),
                "value": UNKNOWN if before else guess,
                "reason": before + cause(a),
            }
        out.append(a)
    return out, found


def fit_system(answers, queries, right, settled, use_reasons=True):
    """Left-out answers, the limits and curves for new rooms, and whether both targets were met."""
    kind = {q["query_id"]: q["type"] for q in queries}
    decided, found = left_out(answers, queries, right, settled, use_reasons)
    sure, clear, reached = limits_of(found, list(kind), right, settled)
    guessed = [(kind[a["query_id"]], a) for a in answers if a["guess"] is not None]
    curves, settling = (curves_of(guessed, y, use_reasons) for y in (right, settled))
    own = {"threshold": sure, "curves": curves, "settled": clear, "settled_curves": settling}
    return decided, own, reached


if __name__ == "__main__":
    config, data = read_config(Path(sys.argv[1])), Path(sys.argv[2])
    raw, out, target = Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5])
    queries, use_reasons = read_jsonl(data / "queries.jsonl"), "plain" not in sys.argv
    out.mkdir(parents=True, exist_ok=True)
    decision = {}
    for name, rows in judge_run(data, raw, config["scoring"]).items():
        right = {r.query_id: r.correct for r in rows}
        settled = {r.query_id: r.supported for r in rows}
        answers = read_jsonl(raw / f"predictions_{name}.jsonl")
        decided, decision[name], reached = fit_system(answers, queries, right, settled, use_reasons)
        lines = [json.dumps(a, sort_keys=True, separators=(",", ":")) + "\n" for a in decided]
        (out / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")
        note = "" if reached else f"  ({RIGHT:.0%} right and {DECLINED:.0%} declined: out of reach)"
        own = decision[name]
        print(f"{name}: right {own['threshold']:.4f}, settled {own['settled']:.4f}{note}")
    decision = {n: decision[n] for n in config["systems"]}
    target.write_text(json.dumps(decision, indent=1) + "\n", newline="\n")
    write_report(data, out, config["scoring"])
