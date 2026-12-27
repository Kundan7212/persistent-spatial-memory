"""Give the two extra comparison methods their best settings on the development rooms.

Every setting in the grid is run; the lowest AURC (area under the risk-coverage curve, which does
not depend on the answer threshold) wins. The papers' own values are always in the grid.
"wide" is the first grid. Its winners lay on its edge, so "edge" searches beyond them.
Usage: python scripts/tune_rivals.py CONFIG DATA_DIR WORK_DIR wide|edge
"""

import itertools
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from psm.cli import read_config, settings_of
from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.io import read_room
from psm.perception import Perceiver
from psm.rivals import GreedyMap, PersistenceMap, PersistenceSettings
from psm.runner import answer_all, load_questions
from psm.store import AsOfStore

GREEDY = [
    {"near": n, "similar": s}
    for n, s in itertools.product((0.025, 0.05, 0.10), (0.9, 1.1, 1.3, 1.5))
]
PERSISTENCE = [
    {"place": p, "similar": s, "survive": v}
    for p, s, v in itertools.product((0.25, 0.5, 1.0), (0.5, 0.7, 0.9, 1.1), (0.8, 0.95))
]
if "edge" in sys.argv:  # also read by the worker processes
    GREEDY = [{"near": 0.05, "similar": s} for s in (0.6, 0.75, 0.9)]
    PERSISTENCE = [
        {"place": p, "similar": s, "survive": v}
        for p, s, v in itertools.product((1.0, 2.0, 4.0), (0.3, 0.5), (0.95, 0.99))
    ]


def one(job):
    config, folder, questions = job
    log, perceive, out = read_room(folder)[0], Perceiver(), []
    settings = settings_of(config)
    for g in GREEDY:
        now = replace(settings, rivals={GreedyMap.name: g})
        answers = answer_all(GreedyMap.name, log, questions, now, perceive)
        out.append([a.record() + "\n" for a in answers])
    # Tracks do not depend on these settings, so one system answers each question once per setting.
    system, store = PersistenceMap(settings, perceive), AsOfStore(log)
    lines = [[] for _ in PERSISTENCE]
    for q in sorted(questions, key=lambda q: (q.t, q.query_id)):
        for i, p in enumerate(PERSISTENCE):
            system.p = PersistenceSettings(**p)
            lines[i].append(system.answer(store.view(q.t), q).record() + "\n")
    return out + lines


if __name__ == "__main__":
    config, data, work = read_config(Path(sys.argv[1])), Path(sys.argv[2]), Path(sys.argv[3])
    rooms = load_questions(data / "queries.jsonl")
    jobs = [(config, data / "obs" / r, q) for r, q in rooms.items()]
    with ProcessPoolExecutor(5) as pool:
        done = list(pool.map(one, jobs))
    for name, grid, first in (
        (GreedyMap.name, GREEDY, 0),
        (PersistenceMap.name, PERSISTENCE, len(GREEDY)),
    ):
        found = []
        for i, change in enumerate(grid):
            folder = work / f"{name}_{i}"
            folder.mkdir(parents=True, exist_ok=True)
            lines = [line for room in done for line in room[first + i]]
            (folder / f"predictions_{name}.jsonl").write_text("".join(lines), newline="\n")
            found.append((metrics(judge_run(data, folder, config["scoring"])[name]), change))
        print(f"\n{name}, best first")
        for m, change in sorted(found, key=lambda x: x[0]["aurc"]):
            print(
                f"AURC {m['aurc']:.3f}, answered {100 * m['coverage']:.1f}%, right "
                f"{100 * m['selective_accuracy']:.1f}%, at 80% coverage "
                f"{100 * (m['accuracy_at_80'] or 0):.1f}%  {change}"
            )
