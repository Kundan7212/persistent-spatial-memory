"""Do left/right labels use a place that no picture showed? Found by the check of labels (D34).

The protocol promises: two worlds with the same pictures up to t get the same label (section 6).
The "too close" test breaks this. It uses where A and B truly are at t, also when one of them moved
out of view after its last picture. Here the test uses the places where both were last seen.
No answer and no setting depends on this label. Five figures about answering or not do.

Usage: python report/unseen.py DATA_DIR RUN_DIR
"""

import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from records import load

from psm.eval.evidence import TOO_CLOSE, RoomEvidence
from psm.eval.make_queries import label
from psm.eval.score import metrics
from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room
from psm.store import AsOfStore

FIGURES = {
    "correct_abstention": "Correct “unknown”",
    "unsupported_wrong": "Unsupported and wrong",
    "unsupported_lucky": "Unsupported, lucky",
    "missed_answers": "Missed answers",
    "unanswerable_share": "Cannot be answered",
}


def last_place(e, sight) -> float:
    """Left-right position at which the frames last showed this object."""
    last, _ = e.last_anchor(sight[0], sight[3])
    end = e.anchors[last].end
    oid = next(o for (t, o), i in e.of.items() if i == last and t == end)
    return float(e.room.truth.objects[oid].center(end)[0])


def as_seen(e, a, b) -> tuple[bool, str, float]:
    """(answerable, reason, A minus B in metres) from what the frames up to t showed."""
    reasons = [e.location_now(s[0], s[3]) for s in (a, b)]
    gap = last_place(e, a) - last_place(e, b)
    for r in ("identity_ambiguous", "seen_empty", "stale_not_rechecked"):
        if r in reasons:
            return False, r, gap
    return (False, "too_close", gap) if abs(gap) < TOO_CLOSE else (True, "", gap)


def one(job) -> list[dict]:
    data, room, queries = job
    truth = load_truth(data / "truth" / f"{room}.json")
    evidence = RoomEvidence(truth, AsOfStore(read_room(data / "obs" / room)[0]).view(1e18).frames)
    out = []
    for q in queries:
        e = evidence.at(q["t"])
        a, b = (
            (evidence.t[f], f, box, truth.boxes[f][box])
            for f, box in ((r["frame_id"], r["box_id"]) for r in (q["box_a"], q["box_b"]))
        )
        now = [truth.objects[s[3]].center(q["t"]) for s in (a, b)]
        apart = None if any(c is None for c in now) else float(now[0][0] - now[1][0])
        ok, reason, gap = as_seen(e, a, b)
        old = label(e, "left_right", a, b)
        out.append({"id": q["query_id"], "old": old, "ok": ok, "why": reason, "gap": gap})
        out[-1]["now"] = apart
    return out


def main(data: Path, run: Path) -> None:
    rooms = defaultdict(list)
    for q in read_jsonl(data / "queries.jsonl"):
        if q["type"] == "left_right":
            rooms[q["room"]].append(q)
    with ProcessPoolExecutor(4) as pool:
        rows = [r for part in pool.map(one, [(data, r, q) for r, q in rooms.items()]) for r in part]
    saved = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
    if any(saved[r["id"]] != {"query_id": r["id"], **r["old"]} for r in rows):
        raise SystemExit("FAILED: the labels made here are not the saved ones")
    flip = {r["id"]: r["ok"] for r in rows if r["ok"] != r["old"]["supported"]}
    print(f"{data.as_posix()}: {len(rows)} left/right questions, ", end="")
    print(f"{sum(r['old']['supported'] for r in rows)} called answerable.")
    print(f'Labels that change when "too close" uses the places last seen: {len(flip)}')
    for r in rows:
        if r["id"] in flip:
            true = "gone" if r["now"] is None else f"{r['now']:+.2f} m"
            print(
                f"  {r['id']}: A minus B was {r['gap']:+.2f} m when last seen, truly {true} when "
                f"asked; label '{r['old']['truth']}, {r['old']['reason'] or 'answerable'}' "
                f"would be '{r['why'] or 'answerable'}'"
            )
    side = {r["id"]: "left" if r["gap"] < 0 else "right" for r in rows}
    wrong = sum(r["ok"] and r["old"]["truth"] != side[r["id"]] for r in rows)
    print(f"Answerable by what was seen, though the true answer changed unseen: {wrong}")

    print(f"\nFigures of {run.as_posix()} in %, with the labels as saved and as corrected:\n")
    print(f"| System | {' | '.join(FIGURES.values())} |\n|{' --- |' * (len(FIGURES) + 1)}")
    for system, judged in load(run).items():
        old = metrics(judged)
        new = metrics([replace(r, supported=flip.get(r.query_id, r.supported)) for r in judged])
        if any(repr(old[k]) != repr(new[k]) for k in old if k not in FIGURES):
            raise SystemExit(f"FAILED: another figure of {system} changes as well")
        cells = [f"{100 * old[k]:.1f} → {100 * new[k]:.1f}" for k in FIGURES]
        print(f"| {system} | {' | '.join(cells)} |")
    print("\nAll other figures (coverage, accuracy, AURC, ECE, Brier, positions) stay the same.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    main(Path(sys.argv[1]), Path(sys.argv[2]))
