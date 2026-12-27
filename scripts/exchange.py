"""Bonus B1: identity exchange between two look-alikes after short and long gaps.

synthetic: films rooms full of look-alike pairs (configs/bonus_exchange.yaml).
real: uses the pairs that exist in a converted 3RScan folder; long gaps only, since it has no clock.
Usage: python scripts/exchange.py CONFIG SETTINGS_CONFIG DATA_DIR WORK_DIR OUTPUT_TXT
CONFIG may be "real". DATA_DIR is filmed if it does not exist yet.
"""

import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import yaml

from psm.cli import read_config, settings_of
from psm.eval.exchange import find_pairs, links, rates
from psm.eval.truth import load_truth
from psm.io import read_room, write_jsonl
from psm.runner import run_room
from psm.schema import parse_question
from psm.synthetic.generate import generate

SHOWN = ["last_sighting", "greedy_map", "persistence_map", "single_hypothesis", "ours"]
SAMPLES = 10_000  # EVAL_PROTOCOL section 7


def prepare(job):
    data, room, short = job
    log, _ = read_room(data / "obs" / room)
    times = {f.frame_id: (f.t, f.visit) for f in log._frames}
    return find_pairs(load_truth(data / "truth" / f"{room}.json"), times, short)


def answer(job):
    folder, asked, settings = job
    questions = [parse_question(q) for q in asked]
    return run_room(folder, questions, SHOWN, settings)[0]


def interval(rooms, coverage, seed=0):
    """Of the swap rate, resampling rooms. The coverage stays fixed."""
    rng, names = np.random.default_rng(seed), sorted(rooms)
    if len(names) < 6:
        return "too few rooms"
    draws = rng.integers(len(names), size=(SAMPLES, len(names)))
    got = [rates([x for i in d for x in rooms[names[i]]], coverage)[0] for d in draws]
    low, high = np.nanpercentile(got, [2.5, 97.5])
    return f"{100 * low:.1f} to {100 * high:.1f}"


def table(title, chosen, saved):
    got = {n: [links([saved[n][x["query_id"]] for x in q]) for _, q in chosen] for n in SHOWN}
    # The same coverage for all: 80%, or the highest that every system reaches.
    reach = min([0.8] + [np.mean([x.confidence > 0 for x in v]) for v in got.values()])
    count = len({p.room for p, _ in chosen})
    head = ["System", f"Swapped at {100 * reach:.0f}% coverage", "95% interval", "Half swapped"]
    head += ["Pairs answered", "Swapped among those", "Half among those"]
    lines = [f"\n## {title}: {len(chosen)} pairs in {count} rooms\n", f"| {' | '.join(head)} |"]
    lines.append("| " + " | ".join(["---"] * len(head)) + " |")
    for n, v in got.items():
        rooms = defaultdict(list)
        for (p, _), x in zip(chosen, v, strict=True):
            rooms[p.room].append(x)
        swap, half = rates(v, reach)
        given = [x for x in v if x.answered]
        cells = [f"{100 * swap:.1f}%", interval(rooms, reach), f"{100 * half:.1f}%"]
        cells.append(f"{100 * len(given) / len(v):.1f}%")
        for k in (2, 1):
            wrong = np.mean([x.answered_wrong == k for x in given]) if given else None
            cells.append("-" if wrong is None else f"{100 * wrong:.1f}%")
        lines.append(f"| {n} | {' | '.join(cells)} |")
    return lines


if __name__ == "__main__":
    kind, settings = sys.argv[1], settings_of(read_config(Path(sys.argv[2])))
    data, work, target = map(Path, sys.argv[3:6])
    if kind != "real" and not (data / "obs").exists():
        extra = yaml.safe_load(Path(kind).read_text())
        base = yaml.safe_load(Path(extra["base"]).read_text())["data"]
        scene = base["scene"] | extra["data"]["scene"]
        generate(data, "dev", extra["data"]["rooms"], scene, extra["data"]["seed"], 5)
    names = sorted(p.name for p in (data / "obs").iterdir())
    with ProcessPoolExecutor(5) as pool:
        parts = pool.map(prepare, [(data, r, kind != "real") for r in names])
        found = [x for part in parts for x in part]
        asked = defaultdict(list)
        for pair, questions in found:
            asked[pair.room] += questions
        jobs = [(data / "obs" / r, q, settings) for r, q in asked.items()]
        done = list(pool.map(answer, jobs))
    saved = {n: {} for n in SHOWN}
    for part in done:
        for n, answers in part.items():
            saved[n] |= {a.query_id: json.loads(a.record()) for a in answers}
    work.mkdir(parents=True, exist_ok=True)
    write_jsonl(work / "queries.jsonl", [q for _, qs in found for q in qs])
    write_jsonl(work / "pairs.jsonl", [vars(p) for p, _ in found])
    for n in SHOWN:
        write_jsonl(work / f"predictions_{n}.jsonl", list(saved[n].values()))

    text = []
    for gap in ("short", "long"):
        for moved in (None, True, False):
            chosen = [(p, q) for p, q in found if p.gap == gap and moved in (None, p.moved)]
            if chosen:
                part = {None: "all pairs", True: "a bin moved unseen", False: "neither moved"}
                text += table(f"{gap} gap, {part[moved]}", chosen, saved)
    target.write_text("\n".join(text).lstrip() + "\n", newline="\n")
    print(target.read_text())
