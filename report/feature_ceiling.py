"""How much could a better look feature gain at most? READS GROUND TRUTH ON PURPOSE.

Not part of the method. Our method runs as frozen, but its three matching models get one more
input: whether the two things truly differ. That is an upper bound for what a learned image
feature could tell them, as long as the rest of the method stays as it is.
  kind  are they of different classes, such as a kettle and a toaster?
  look  do they look different? Only true twins count as alike.
Weights, curves and threshold are fitted again on the other rooms, by the usual procedure.
Development rooms only; added after the held-out run (docs/DECISIONS.md D37). No setting uses it.
Usage: python report/feature_ceiling.py run kind|look       (about 6 minutes each)
       python report/feature_ceiling.py table > runs/phase5_facts/feature_ceiling.txt
"""

import json
import multiprocessing
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from psm.cli import read_config, settings_of
from psm.eval.report import judge_run
from psm.eval.score import accuracy_at, metrics
from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room
from psm.memory import identity, stays
from psm.perception import Perceiver
from psm.runner import answer_all, load_questions

CONFIG, DATA = Path("configs/3rscan_dev.yaml"), Path("data/3rscan/dev")
OUT, USUAL = Path("runs/phase5_ceiling_3rscan"), Path("runs/phase4_3rscan_leave_one_out")
SAMPLES = 10_000


def add_hint(hint):
    """Give the matching models the true answer to "do these two differ?" as a first input."""
    truths, add, features = {}, stays.StayBook.add, identity.features

    def add_and_note(self, frame, found, look):
        add(self, frame, found, look)
        room = frame.frame_id.rsplit("_v", 1)[0]
        if room not in truths:
            truths[room] = load_truth(DATA / "truth" / f"{room}.json")
        for box, thing in truths[room].boxes[frame.frame_id].items():
            if (frame.frame_id, box) in self.of:
                stay, o = self.stays[self.of[(frame.frame_id, box)]], truths[room].objects[thing]
                stay.__dict__.setdefault("true", Counter())[
                    o.label if hint == "kind" else o.look
                ] += 1

    def features_and_hint(a, b, sa, sb):
        differ = a.true.most_common(1)[0][0] != b.true.most_common(1)[0][0]
        return {"differ": float(differ), **features(a, b, sa, sb)}

    def alike(self, a, b):
        f, w = self.compare(a, b), self.s.weights["moved"]
        return sum(w[i] * f[n] for i, n in enumerate(identity.FEATURES["moved"][:5]))

    stays.StayBook.add = add_and_note
    identity.features = features_and_hint
    identity.Linker.alike = alike
    identity.FEATURES = {k: ("differ", *v) for k, v in identity.FEATURES.items()}


if os.environ.get("PSM_HINT"):  # also set in the worker processes, which import this file anew
    add_hint(os.environ["PSM_HINT"])
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import fit_identity  # noqa: E402  (must see the added input)
from fit_decision import fit_system  # noqa: E402


def one(job):
    folder, questions, settings = job
    log = read_room(folder)[0]
    return [a.record() + "\n" for a in answer_all("ours", log, questions, settings, Perceiver())]


def run(hint):
    config = read_config(CONFIG)
    config.pop("decision")
    rooms = load_questions(DATA / "queries.jsonl")
    with ProcessPoolExecutor(4, multiprocessing.get_context("spawn")) as pool:
        found = list(pool.map(fit_identity.room_pairs, [(DATA, r) for r in rooms]))
        jobs = []
        for i, (room, questions) in enumerate(rooms.items()):
            weights = {}
            for kind in fit_identity.NAMES:
                rest = [f[kind] for j, f in enumerate(found) if j != i]
                b = fit_identity.fit(*(np.concatenate(c) for c in zip(*rest, strict=True)))
                weights[kind] = [round(float(v), 3) for v in b]
            memory = config["memory"] | {"weights": weights}
            jobs.append((DATA / "obs" / room, questions, settings_of(config | {"memory": memory})))
        lines = [line for room in pool.map(one, jobs) for line in room]
    name, own = f"knows_{hint}", OUT / "own_confidence" / hint
    own.mkdir(parents=True, exist_ok=True)
    (own / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")
    right = {r.query_id: r.correct for r in judge_run(DATA, own, config["scoring"])[name]}
    answers = read_jsonl(own / f"predictions_{name}.jsonl")
    decided = fit_system(answers, read_jsonl(DATA / "queries.jsonl"), right)[0]
    text = "".join(json.dumps(a, sort_keys=True, separators=(",", ":")) + "\n" for a in decided)
    (OUT / f"predictions_{name}.jsonl").write_text(text, newline="\n")


def at_80(rows):
    v = accuracy_at(rows, 0.8)
    return np.nan if v is None else 100 * v


def draws_of(job):
    rooms, draws = job
    return np.array([at_80([r for i in d for r in rooms[i]]) for d in draws])


def table():
    scoring = read_config(CONFIG)["scoring"]
    judged = {"ours": judge_run(DATA, USUAL, scoring)["ours"], **judge_run(DATA, OUT, scoring)}
    rooms = sorted({r.room for r in judged["ours"]})
    rng = np.random.default_rng(scoring["seed"])
    draws = rng.integers(len(rooms), size=(SAMPLES, len(rooms)))
    jobs = [([[r for r in rows if r.room == k] for k in rooms], draws) for rows in judged.values()]
    with ProcessPoolExecutor(3) as pool:
        found = dict(zip(judged, pool.map(draws_of, jobs), strict=True))
    kinds = ("same_object", "left_right", "last_seen")
    print(f"{len(rooms)} development rooms, {len(judged['ours'])} questions, {SAMPLES} resamples")
    print("Ours with one true hint added to its matching models. Upper bounds, not results.\n")
    print("| Version | Answered | Right when answering | At 80% | Minus ours | ", end="")
    print("Needless unknown | AURC | " + " | ".join(f"{k} at 80%" for k in kinds) + " |")
    print("| --- " * 10 + "|")
    for name, rows in judged.items():
        m = metrics(rows)
        low, high = np.nanpercentile(found[name] - found["ours"], [2.5, 97.5])
        gap = at_80(rows) - at_80(judged["ours"])
        cells = [f"{100 * m[k]:.1f}%" for k in ("coverage", "selective_accuracy")]
        cells += [f"{at_80(rows):.1f}%", f"{gap:+.1f} ({low:+.1f} to {high:+.1f})"]
        cells += [f"{100 * m['missed_answers']:.1f}%", f"{m['aurc']:.3f}"]
        cells += [f"{at_80([r for r in rows if r.type == k]):.1f}%" for k in kinds]
        print(f"| {name} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    if sys.argv[1] == "table":
        table()
    elif os.environ.get("PSM_HINT") != sys.argv[2]:
        raise SystemExit(f"start it with PSM_HINT={sys.argv[2]} in the environment")
    else:
        run(sys.argv[2])
