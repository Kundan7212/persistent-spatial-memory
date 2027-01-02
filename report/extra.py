"""Tables added after an independent review (docs/DECISIONS.md D33). They change no answer.

answers: runs chosen systems on a data folder. "raw" leaves out calibration and the fitted
         threshold, so a system answers as it was built. "not_told" runs ours without knowing that
         nothing moves during a 3RScan visit, with its own curves fitted on development rooms.
tables:  by case, the baselines as built, outdated places, what disagreements are about, and how
         well "unknown" is used when all systems answer equally often.
without: the questions for which no look-alike had been seen, from the committed answers alone.
types:   the same comparison for each type of question, from the committed answers alone (D54).
cases:   by case for all six systems, our variant with one explanation included, from the committed
         answers alone (D55).
Usage: python report/extra.py answers raw|not_told CONFIG DATA_DIR OUT_DIR
       python report/extra.py tables CONFIG DATA_DIR RUN_DIR RAW_RUN > FILE
       python report/extra.py without|types|cases RUN_DIR > FILE
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from compare_systems import SAMPLES

from psm.cli import read_config, settings_of
from psm.eval.cases import disagreements, right
from psm.eval.evidence import SAME_PLACE
from psm.eval.report import judge_run, write_report
from psm.eval.score import accuracy_at, metrics
from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room
from psm.perception import Perceiver
from psm.runner import answer_all, load_questions

BASELINES = ("last_sighting", "latest_view")  # the two the assignment asks for
SHOWN = ("ours", "persistence_map", "greedy_map", "last_sighting")
CASES = ("moved", "appeared", "removed", "look_alike", "missed_detection")
NOT_TOLD = Path("runs/v3_not_told_3rscan/decision.json")
LEVELS = (0.4, 0.5, 0.6, 0.7, 0.8)


def one(job):
    folder, questions, names, settings = job
    log, perceive = read_room(folder)[0], Perceiver()
    return {
        n: [a.record() for a in answer_all(n, log, questions, settings, perceive)] for n in names
    }


def answers(kind: str, config: dict, data: Path, out: Path) -> None:
    names = BASELINES if kind == "raw" else ("ours",)
    if kind == "raw":
        config.pop("decision")
    else:
        config["memory"] = config["memory"] | {"moves_within_visit": True}
        config["decision"] = {"ours": json.loads(NOT_TOLD.read_text())}
    out.mkdir(parents=True)
    rooms = load_questions(data / "queries.jsonl")
    jobs = [(data / "obs" / r, q, names, settings_of(config)) for r, q in rooms.items()]
    with ProcessPoolExecutor(4) as pool:
        found = list(pool.map(one, jobs))
    for n in names:
        lines = [x + "\n" for room in found for x in room[n]]
        file = f"predictions_{n if kind == 'raw' else 'ours_not_told'}.jsonl"
        (out / file).write_text("".join(lines), newline="\n")
    write_report(data, out, config["scoring"])


def percent(x) -> str:
    return "-" if x is None or np.isnan(x) else f"{100 * x:.1f}%"


def at_80(job):
    rooms, draws = job
    found = [accuracy_at([r for i in d for r in rooms[i]], 0.8) for d in draws]
    return np.array([np.nan if x is None else x for x in found], dtype=float)


def by_case(judged, tags, seed):
    names = sorted({r.room for r in judged["ours"]})
    rng = np.random.default_rng(seed)
    draws = [np.arange(len(names)), *rng.integers(len(names), size=(SAMPLES, len(names)))]
    jobs = [
        ([[r for r in judged[s] if r.room == k and c in tags[r.query_id]] for k in names], draws)
        for c in CASES
        for s in SHOWN
    ]
    with ProcessPoolExecutor(4) as pool:
        found = iter(list(pool.map(at_80, jobs)))
    print("\n## Accuracy at 80% coverage by case (a question can have several)\n")
    print("| Case | Questions | " + " | ".join(SHOWN) + " | ours minus persistence_map |")
    print("| --- " * (len(SHOWN) + 3) + "|")
    for c in CASES:
        values = {s: next(found) for s in SHOWN}
        count = sum(c in tags[r.query_id] for r in judged["ours"])
        gap = 100 * (values["ours"] - values["persistence_map"])
        low, high = np.nanpercentile(gap[1:], [2.5, 97.5])
        cells = " | ".join(percent(values[s][0]) for s in SHOWN)
        print(f"| {c} | {count} | {cells} | {gap[0]:+.1f} ({low:+.1f} to {high:+.1f}) |")


def compared(run, heading, parts):
    """The same comparison for other parts of the questions: {name of the part: which rows}."""
    from records import load

    judged = load(run)
    seed = json.loads((run / "metrics.json").read_text())["scoring"]["seed"]
    names = sorted({r.room for r in judged["ours"]})
    rng = np.random.default_rng(seed)
    draws = [np.arange(len(names)), *rng.integers(len(names), size=(SAMPLES, len(names)))]
    kept = {(p, s): [r for r in judged[s] if parts[p](r)] for p in parts for s in SHOWN}
    jobs = [([[r for r in rows if r.room == k] for k in names], draws) for rows in kept.values()]
    with ProcessPoolExecutor(4) as pool:
        values = dict(zip(kept, pool.map(at_80, jobs), strict=True))
    print(f"{len(names)} rooms, {SAMPLES} resamples of whole rooms")
    print(f"\n## Accuracy at 80% coverage {heading}\n")
    print("| Case | Questions | " + " | ".join(SHOWN) + " | ours minus persistence_map |")
    print("| --- " * (len(SHOWN) + 3) + "|")
    for p in parts:
        gap = 100 * (values[p, "ours"] - values[p, "persistence_map"])
        low, high = np.nanpercentile(gap[1:], [2.5, 97.5])
        cells = " | ".join(percent(values[p, s][0]) for s in SHOWN)
        count = len(kept[p, "ours"])
        print(f"| {p} | {count} | {cells} | {gap[0]:+.1f} ({low:+.1f} to {high:+.1f}) |")


def every_system(run):
    """By case for all six systems. The tables above leave out our own variant and latest view."""
    from records import load

    judged = load(run)
    tags = {q["query_id"]: q["case_tags"] for q in read_jsonl(run / "queries.jsonl")}
    names = ("ours", "single_hypothesis", *SHOWN[1:], "latest_view")
    print("## Accuracy at 80% coverage by case, all six systems\n")
    print("| Case | Questions | " + " | ".join(names) + " |")
    print("| --- " * (len(names) + 2) + "|")
    parts = {c: lambda r, c=c: c in tags[r.query_id] for c in CASES}
    parts["no_look_alike"] = lambda r: not r.ambiguous
    for c, belongs in parts.items():
        kept = {s: [r for r in judged[s] if belongs(r)] for s in names}
        cells = " | ".join(percent(accuracy_at(kept[s], 0.8)) for s in names)
        print(f"| {c} | {len(kept['ours'])} | {cells} |")


def equal_share(judged):
    """Every system answers its surest share of the questions. Is "unknown" said where the frames
    cannot settle the question, and not where they can?"""
    print("\n## At an equal share of answers\n")
    print("| System | Share answered | Right | Correct 'unknown' | Needless 'unknown' |")
    print("| --- | --- | --- | --- | --- |")
    for name in ("ours", "single_hypothesis", *SHOWN[1:]):
        rows = judged[name]
        guesses = sorted(
            (r for r in rows if r.has_guess), key=lambda r: (-r.confidence, r.query_id)
        )
        for level in LEVELS:
            given = guesses[: round(level * len(rows))]
            if len(given) < round(level * len(rows)):
                print(f"| {name} | {level:.0%} | - | - | - |")
                continue
            said = {r.query_id for r in given}
            silent = {
                k: np.mean([r.query_id not in said for r in rows if r.supported is k])
                for k in (False, True)
            }
            cells = (np.mean([r.correct for r in given]), silent[False], silent[True])
            print(f"| {name} | {level:.0%} | " + " | ".join(percent(x) for x in cells) + " |")


def as_built(data, raw, scoring):
    print("\n## The required baselines as built, without calibration or fitted threshold\n")
    print("| System | Part | Answered | Accuracy of answers | Correct 'unknown' |")
    print("| --- | --- | --- | --- | --- |")
    judged = judge_run(data, raw, scoring)
    for name in BASELINES:
        for part in ("all", "same_object", "left_right", "last_seen"):
            m = metrics([r for r in judged[name] if part in ("all", r.type)])
            keys = ("coverage", "selective_accuracy", "correct_abstention")
            print(f"| {name} | {part} | " + " | ".join(percent(m[k]) for k in keys) + " |")


def outdated(judged, queries, data):
    """Left/right answers although A or B had moved or left since it was last boxed."""
    print("\n## Outdated places: answered left/right questions where A or B had moved or left\n")
    print("| System | Answered | Outdated | Of these wrong | First wrong ones |")
    print("| --- | --- | --- | --- | --- |")
    rooms = {q["room"] for q in queries}
    truths = {r: load_truth(data / "truth" / f"{r}.json") for r in rooms}
    times = {r: {f.frame_id: f.t for f in read_room(data / "obs" / r)[0]._frames} for r in rooms}

    def changed(q, box):
        truth, when, t = truths[q["room"]], times[q["room"]], q["t"]
        thing = truth.boxes[box["frame_id"]][box["box_id"]]
        seen = max(when[f] for f, b in truth.boxes.items() if when[f] <= t and thing in b.values())
        then, now = truth.objects[thing].center(seen), truth.objects[thing].center(t)
        return now is None or np.linalg.norm(now - then) > SAME_PLACE

    old = {
        q["query_id"]
        for q in queries
        if q["type"] == "left_right" and (changed(q, q["box_a"]) or changed(q, q["box_b"]))
    }
    for name, rows in judged.items():
        given = [r for r in rows if r.type == "left_right" and r.answered]
        late = [r for r in given if r.query_id in old]
        wrong = sorted(
            (r for r in late if not r.correct), key=lambda r: (-r.confidence, r.query_id)
        )
        first = ", ".join(r.query_id for r in wrong[:3]) or "-"
        print(f"| {name} | {len(given)} | {len(late)} | {len(wrong)} | {first} |")
    print(f"\n{len(old)} left/right questions are of this kind.")


def guesses(judged, run):
    print("\n## Disagreements between ours and single_hypothesis\n")
    saved = {
        s: {a["query_id"]: a for a in read_jsonl(run / f"predictions_{s}.jsonl")}
        for s in ("ours", "single_hypothesis")
    }
    mine, other = saved["ours"], saved["single_hypothesis"]
    split = disagreements(judged["ours"], judged["single_hypothesis"], mine, other)
    rows = [r for part in split.values() for r in part]
    same = sum(mine[r.query_id]["guess"] == other[r.query_id]["guess"] for r in rows)
    print(f"{len(rows)} questions; in {same} both have the same best guess and only one gives it.")
    print("Questions where the best guesses themselves differ, first of each kind by query ID:\n")
    theirs = {r.query_id: r for r in judged["single_hypothesis"]}
    differ = sorted(
        (r for r in judged["ours"] if mine[r.query_id]["guess"] != other[r.query_id]["guess"]),
        key=lambda r: r.query_id,
    )
    only = {
        "only ours right": [r for r in differ if r.correct and not theirs[r.query_id].correct],
        "only the other right": [r for r in differ if theirs[r.query_id].correct and not r.correct],
    }
    print(f"- guesses differ: {len(differ)}")
    for name, found in only.items():
        print(f"- {name}: {len(found)}, first {found[0].query_id if found else 'none'}")
    good = sum(right(r) for r in rows)
    print(f"- of the {len(rows)} different answers, ours is right in {good}")


if __name__ == "__main__":
    if sys.argv[1] == "answers":
        answers(sys.argv[2], read_config(Path(sys.argv[3])), Path(sys.argv[4]), Path(sys.argv[5]))
    elif sys.argv[1] == "without":
        plain = {"no_look_alike": lambda r: not r.ambiguous}
        compared(Path(sys.argv[2]), "where no look-alike had been seen", plain)
    elif sys.argv[1] == "types":
        types = ("same_object", "left_right", "last_seen")
        parts = {t: lambda r, t=t: r.type == t for t in types}
        compared(Path(sys.argv[2]), "by type of question", parts)
    elif sys.argv[1] == "cases":
        every_system(Path(sys.argv[2]))
    else:
        config, data, run, raw = read_config(Path(sys.argv[2])), *map(Path, sys.argv[3:6])
        queries, judged = (
            read_jsonl(data / "queries.jsonl"),
            judge_run(data, run, config["scoring"]),
        )
        rooms = len({q["room"] for q in queries})
        print(f"{rooms} rooms, {len(queries)} questions, {SAMPLES} resamples of whole rooms")
        by_case(judged, {q["query_id"]: q["case_tags"] for q in queries}, config["scoring"]["seed"])
        equal_share(judged)
        as_built(data, raw, config["scoring"])
        outdated(judged, queries, data)
        guesses(judged, run)
