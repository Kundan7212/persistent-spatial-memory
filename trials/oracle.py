"""Ceiling, not a result: boxes of one visit are grouped by the truth where it is known. python oracle.py BOXES NAME WEIGHTS"""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
S = Path(__file__).parent; sys.path.insert(0, str(S))
import lab
import numpy as np
from psm.cli import read_config, settings_of
from psm.eval.truth import load_truth
from psm.io import read_room
from psm.memory import stays as st
from psm.perception import Perceiver
from psm.runner import answer_all, load_questions
BASE, ADD = st.StayBook._fits, st.StayBook.add
def one(job):
    folder, q, c = job; t = load_truth(folder.parent.parent / "truth" / f"{folder.name}.json"); base = BASE
    owner = {}
    def fits(self, frame, found, look, here):
        f = base(self, frame, found, look, here); names = [t.boxes[frame.frame_id].get(d.box_id) for d in found]
        have = [owner.get((id(self), s.index)) for s in here]
        for i, n in enumerate(names):
            for j, h in enumerate(have):
                if n and h == n: f[i, j] = 9.0
                elif n != h and (n or h): f[i, j] = 0.0
        return f
    add = ADD
    def added(self, frame, found, look):
        add(self, frame, found, look)
        for d in found:
            if n := t.boxes[frame.frame_id].get(d.box_id): owner[id(self), self.of[d.frame_id, d.box_id]] = n
    st.StayBook._fits, st.StayBook.add = fits, added
    return [a.record() + "\n" for a in answer_all("ours", read_room(folder)[0], q, settings_of(c), Perceiver())]
if __name__ == "__main__":
    boxes, name, weights = sys.argv[1:4]; c = read_config(Path("configs/3rscan_dev.yaml")); c.pop("decision", None); data = Path(lab.FOLDER[boxes])
    own = json.loads(Path(weights).read_text()); [w["piece"].insert(5, 0.0) for w in own.values() if len(w["piece"]) == 6]; t0 = time.time()
    jobs = [(data / "obs" / r, q, c | {"memory": c["memory"] | {"weights": own[r]}}) for r, q in load_questions(data / "queries.jsonl").items()]
    with ProcessPoolExecutor(4) as pool: done = list(pool.map(one, jobs))
    raw = S / "lab" / name; raw.mkdir(parents=True, exist_ok=True)
    (raw / "predictions_ours.jsonl").write_text("".join(x for d in done for x in d)); print(f"== {name} {time.time()-t0:.0f} s"); lab.report(data, raw, c["scoring"])
