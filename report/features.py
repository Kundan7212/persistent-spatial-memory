"""Would learned image features help ours, and the two maps built from published rules? (D47)

Development rooms only; nothing in the submitted method uses this. report/box_features.py makes one
DINOv2 vector per box first.
  ours   one more input in the three matching models: how far two places are apart in the vectors.
         Weights fitted again without the room they are used on.
  maps   the vector takes the place of the colour histogram, as in the papers. The code of the maps
         is unchanged. Their settings are searched again on the same rooms, as in D26.
Curves and thresholds by the usual procedure for all.
Usage: python report/features.py maps [NEAR SIMILAR PLACE SIMILAR SURVIVE lists for a second grid]
       PSM_LOOKS=1 python report/features.py ours
       PSM_LOOKS=1 python report/features.py pairs > runs/v3_facts/features_pairs.txt
       python report/features.py table > runs/v3_facts/features.txt
"""

import itertools
import json
import multiprocessing
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
from box_features import FEATURES

from psm.cli import read_config, settings_of
from psm.eval.report import judge_run
from psm.eval.score import accuracy_at, metrics
from psm.io import read_jsonl, read_room
from psm.memory import identity
from psm.perception import GREYS, HUES, SATS, Perceiver
from psm.rivals import GreedyMap, PersistenceMap, PersistenceSettings
from psm.runner import answer_all, load_questions
from psm.store import AsOfStore

CONFIG, DATA = Path("configs/3rscan_dev.yaml"), Path("data/3rscan/dev")
OUT = Path("runs/v3_features_3rscan")
USUAL = Path("runs/v3_clean_3rscan_leave_one_out")
NOT_TOLD = Path("runs/v3_clean_not_told_3rscan")
COLOURS = HUES * SATS + GREYS
SAMPLES = 10_000
# Both grids of scripts/tune_rivals.py together.
GREEDY = list(itertools.product((0.025, 0.05, 0.10), (0.6, 0.75, 0.9, 1.1, 1.3, 1.5)))
PERSISTENCE = list(
    itertools.product((0.25, 0.5, 1.0, 2.0, 4.0), (0.3, 0.5, 0.7, 0.9, 1.1), (0.8, 0.9, 0.95, 0.99))
)


class WithFeatures(Perceiver):
    """The usual detections, but the looks of a box are its vector, or its colours and its vector.

    Whatever sums or compares the looks of boxes then works on the vectors, unchanged.
    """

    def __init__(self, keep_colours=False, vectors=None):
        super().__init__()
        self.keep, self.vectors, self.rooms = keep_colours, vectors or {}, set()

    def _vector(self, d):
        room = d.frame_id.rsplit("_v", 1)[0]
        if (d.frame_id, d.box_id) not in self.vectors and room not in self.rooms:
            with np.load(FEATURES / f"{room}.npz") as file:
                names = (tuple(n.split("|")) for n in file["names"].tolist())
                self.vectors |= dict(zip(names, file["vectors"].astype(float), strict=True))
            self.rooms.add(room)
        return self.vectors[(d.frame_id, d.box_id)]

    def __call__(self, frame):
        if frame.frame_id not in self._done:
            found = super().__call__(frame)
            self._done[frame.frame_id] = tuple(
                replace(d, color=np.r_[d.color, v] if self.keep else v)
                for d in found
                for v in (self._vector(d),)
            )
        return self._done[frame.frame_id]


def add_look():
    """Give the three matching models the vectors as a first input, beside colour and size."""
    summary, features = identity.summary, identity.features

    def of_colours(stay):
        looks, stay.color = stay.color, stay.color[:COLOURS]
        try:
            return summary(stay)
        finally:
            stay.color = looks

    def features_and_look(a, b, sa, sb, *more):
        x, y = a.color[COLOURS:], b.color[COLOURS:]
        look = 1 - float(x @ y / np.sqrt((x @ x) * (y @ y)))
        return {"look": look, **features(a, b, sa, sb, *more)}

    identity.summary, identity.features = of_colours, features_and_look
    identity.LOOKS += 1  # the new input says something about the object itself
    identity.FEATURES = {k: ("look", *v) for k, v in identity.FEATURES.items()}


if os.environ.get("PSM_LOOKS"):  # also set in the worker processes, which import this file anew
    add_look()
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import fit_identity  # noqa: E402  (must see the added input)
from fit_decision import fit_system  # noqa: E402
from left_out import fit_left_out  # noqa: E402

if os.environ.get("PSM_LOOKS"):
    fit_identity.Perceiver = lambda: WithFeatures(keep_colours=True)


def save(folder, name, lines):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")


def decide(name, config):
    """Curves and threshold from the other rooms, as for every system."""
    own = OUT / "own_confidence"
    right = {r.query_id: r.correct for r in judge_run(DATA, own / name, config["scoring"])[name]}
    answers = read_jsonl(own / name / f"predictions_{name}.jsonl")
    decided = fit_system(answers, read_jsonl(DATA / "queries.jsonl"), right)[0]
    save(
        OUT,
        name,
        [json.dumps(a, sort_keys=True, separators=(",", ":")) + "\n" for a in decided],
    )


def of_ours(job):
    folder, questions, settings, seen = job
    log, perceive = read_room(folder)[0], WithFeatures(keep_colours=True)
    return [
        [a.record() + "\n" for a in answer_all("ours", log, questions, s, perceive)]
        for s in (settings, seen)
    ]


def ours():
    config, own = read_config(CONFIG), OUT / "own_confidence"
    config.pop("decision")
    rooms = load_questions(DATA / "queries.jsonl")
    with ProcessPoolExecutor(4, multiprocessing.get_context("spawn")) as pool:
        found = list(pool.map(fit_identity.room_examples, [(DATA, r) for r in rooms]))
        jobs, fitted, left_out = [], {}, fit_left_out(found, pool)
        for (theta, box), (room, questions) in zip(left_out, rooms.items(), strict=True):
            fitted[room] = fit_identity.as_json(theta, box)
            memory = config["memory"] | {"weights": fitted[room]}
            told, not_told = (
                settings_of(config | {"memory": memory | {"moves_within_visit": moves}})
                for moves in (False, True)
            )
            jobs.append((DATA / "obs" / room, questions, told, not_told))
        done = list(pool.map(of_ours, jobs))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "weights.json").write_text(json.dumps(fitted, indent=1) + "\n", newline="\n")
    for i, name in enumerate(("ours_features", "ours_features_not_told")):
        save(own / name, name, [line for room in done for line in room[i]])
        decide(name, config)


def pairs():
    """How well each cue alone tells one object from two, for stays of different visits."""
    rooms = load_questions(DATA / "queries.jsonl")
    with ProcessPoolExecutor(4, multiprocessing.get_context("spawn")) as pool:
        found = list(pool.map(fit_identity.room_examples, [(DATA, r) for r in rooms]))
    print("Reads the truth. AUC of one input alone: 0.5 is chance, 1 is perfect.\n")
    print("| Pairs | Number | The same object | Learned features | Colour | Height | Footprint |")
    print("| --- " * 7 + "|")
    for kind, words in (("moved", "at another place"), ("still", "near the same place")):
        x, y, w = (np.concatenate(c) for c in zip(*(p[kind] for p, _ in found), strict=True))
        cells = [
            f"{fit_identity.auc(-x[:, identity.FEATURES[kind].index(cue)], y, w):.2f}"
            for cue in ("look", "color", "height", "footprint")
        ]
        print(f"| {words} | {len(y)} | {int(y.sum())} | " + " | ".join(cells) + " |")


def of_maps(job):
    folder, questions, config, greedy, persistence = job
    log, perceive, out = read_room(folder)[0], WithFeatures(), []
    settings = settings_of(config)
    for near, similar in greedy:
        now = replace(settings, rivals={GreedyMap.name: {"near": near, "similar": similar}})
        out.append(
            [a.record() + "\n" for a in answer_all(GreedyMap.name, log, questions, now, perceive)]
        )
    # Tracks do not depend on these settings, so one system answers each question once per setting.
    system, store = PersistenceMap(settings, perceive), AsOfStore(log)
    lines = [[] for _ in persistence]
    for q in sorted(questions, key=lambda q: (q.t, q.query_id)):
        for i, (place, similar, survive) in enumerate(persistence):
            system.p = PersistenceSettings(place=place, similar=similar, survive=survive)
            lines[i].append(system.answer(store.view(q.t), q).record() + "\n")
    return out + lines


def score(job):
    """Accuracy of one trial of the search, before calibration."""
    name, i, lines, scoring = job
    folder = OUT / "own_confidence" / f"trial_{name}_{i}"
    save(folder, name, lines)
    m = metrics(judge_run(DATA, folder, scoring)[name])
    shutil.rmtree(folder)
    return m["aurc"], m["accuracy_at_80"]


def maps(greedy, persistence):
    config, own = read_config(CONFIG), OUT / "own_confidence"
    config.pop("decision")
    rooms = load_questions(DATA / "queries.jsonl")
    jobs = [(DATA / "obs" / r, q, config, greedy, persistence) for r, q in rooms.items()]
    with ProcessPoolExecutor(5) as pool:
        done = list(pool.map(of_maps, jobs))
        for system, grid, first in (
            (GreedyMap.name, greedy, 0),
            (PersistenceMap.name, persistence, len(greedy)),
        ):
            name = f"{system}_features"
            lines = [[x for room in done for x in room[first + i]] for i in range(len(grid))]
            trials = [(name, i, x, config["scoring"]) for i, x in enumerate(lines)]
            found = list(pool.map(score, trials))
            order = sorted(range(len(grid)), key=lambda i: (found[i][0], i))
            print(f"\n{system} with features, {len(grid)} settings, best first, uncalibrated")
            for i in order[:12]:
                aurc, at_80 = found[i]
                print(f"AURC {aurc:.3f}, at 80% coverage {100 * (at_80 or 0):.1f}%  {grid[i]}")
            save(own / name, name, lines[order[0]])
            decide(name, config)


def draws_of(job):
    rooms, draws = job
    found = [accuracy_at([r for i in d for r in rooms[i]], 0.8) for d in draws]
    return np.array([np.nan if x is None else 100 * x for x in found])


def table():
    scoring = read_config(CONFIG)["scoring"]
    judged = judge_run(DATA, USUAL, scoring) | judge_run(DATA, OUT, scoring)
    judged["ours_not_told"] = judge_run(DATA, NOT_TOLD, scoring)["ours_not_told"]
    order = [
        f"{s}{end}"
        for s in ("ours", "persistence_map", "greedy_map")
        for end in ("", "_features", *(("_not_told", "_features_not_told") * (s == "ours")))
    ]
    rooms = sorted({r.room for r in judged["ours"]})
    rng = np.random.default_rng(scoring["seed"])
    draws = np.r_[[np.arange(len(rooms))], rng.integers(len(rooms), size=(SAMPLES, len(rooms)))]
    jobs = [([[r for r in judged[n] if r.room == k] for k in rooms], draws) for n in order]
    with ProcessPoolExecutor(6) as pool:
        found = dict(zip(order, pool.map(draws_of, jobs), strict=True))
    kinds = ("same_object", "left_right", "last_seen")
    print(f"{len(rooms)} development rooms, {len(judged['ours'])} questions, {SAMPLES} resamples\n")
    print("| System | At 80% | AURC | Answered | Right | Correct 'unknown' | ", end="")
    print(" | ".join(f"{k} at 80%" for k in kinds) + " |")
    print("| --- " * 9 + "|")
    for name in order:
        m, cells = metrics(judged[name]), [f"{found[name][0]:.1f}%"]
        cells.append(f"{m['aurc']:.3f}")
        cells += [
            f"{100 * m[k]:.1f}%" for k in ("coverage", "selective_accuracy", "correct_abstention")
        ]
        for k in kinds:
            v = accuracy_at([r for r in judged[name] if r.type == k], 0.8)
            cells.append("-" if v is None else f"{100 * v:.1f}%")
        print(f"| {name} | " + " | ".join(cells) + " |")
    print("\n| This | minus this | Points at 80% coverage |\n| --- | --- | --- |")
    for a, b in (
        ("ours_features", "ours"),
        ("ours_features_not_told", "ours_not_told"),
        ("persistence_map_features", "persistence_map"),
        ("greedy_map_features", "greedy_map"),
        ("ours", "persistence_map_features"),
        ("ours_not_told", "persistence_map_features"),
        ("ours", "greedy_map_features"),
        ("ours_features", "persistence_map_features"),
        ("ours_features_not_told", "persistence_map_features"),
        ("ours_features", "greedy_map_features"),
    ):
        gap = found[a] - found[b]
        low, high = np.nanpercentile(gap[1:], [2.5, 97.5])
        print(f"| {a} | {b} | {gap[0]:+.1f} ({low:+.1f} to {high:+.1f}) |")


if __name__ == "__main__":
    if sys.argv[1] == "table":
        table()
    elif sys.argv[1] in ("ours", "pairs"):
        if not os.environ.get("PSM_LOOKS"):
            raise SystemExit("start it with PSM_LOOKS=1 in the environment")
        ours() if sys.argv[1] == "ours" else pairs()
    else:
        more = [[float(x) for x in a.split(",")] for a in sys.argv[2:]]
        maps(
            list(itertools.product(*more[:2])) if more else GREEDY,
            list(itertools.product(*more[2:])) if more else PERSISTENCE,
        )
