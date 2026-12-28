"""Trial bench, development rooms only. python lab.py BOXES NAME WEIGHTS(json|frozen) SYSTEMS [key=value ...]
Answers with weights of the left-out room, then curves and limits from the other rooms."""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
S = Path(__file__).parent
sys.path.insert(0, os.environ.get("CODE", ".") + "/scripts")
from compare_systems import scores
from fit_decision import fit_system
from psm.cli import read_config, settings_of
from psm.eval.report import judge_run
from psm.eval.score import metrics
from psm.io import read_jsonl, read_room
from psm.perception import Perceiver
from psm.runner import answer_all, load_questions
FOLDER = {"usual": "data/3rscan/usual_boxes", "detector": "data/3rscan/detector_boxes", "single": "data/3rscan/single_boxes", "named": "data/3rscan/named_boxes",
          "real": "data/3rscan/dev", "synthetic": "data/synthetic/dev"}
def one(job):
    folder, q, names, c = job
    log, p = read_room(folder)[0], Perceiver()
    return {n: [a.record() + "\n" for a in answer_all(n, log, q, settings_of(c), p)] for n in names}
def report(data, raw, scoring, plain=False):
    queries, out, judged = read_jsonl(data / "queries.jsonl"), raw / "decided", {}
    out.mkdir(exist_ok=True)
    for name, rows in judge_run(data, raw, scoring).items():
        right = {r.query_id: r.correct for r in rows}
        answers, d, _ = fit_system(read_jsonl(raw / f"predictions_{name}.jsonl"), queries, right, {r.query_id: r.supported for r in rows})
        (out / f"predictions_{name}.jsonl").write_text("".join(json.dumps(a) + "\n" for a in answers))
        (out / f"decision_{name}.json").write_text(json.dumps(d))
    judged = judge_run(data, out, scoring)
    pc = lambda v: "  -  " if v is None else f"{100*v:5.1f}"
    for name, rows in judged.items():
        m = metrics(rows); t = [metrics([r for r in rows if r.type == k])["accuracy_at_80"] for k in ("same_object", "left_right", "last_seen")]
        print(f"{name:18s} answered {pc(m['coverage'])} right {pc(m['selective_accuracy'])} at80 {pc(m['accuracy_at_80'])} unk {pc(m['correct_abstention'])} "
              f"needless {pc(m['missed_answers'])} AURC {m['aurc']:.3f} | same {pc(t[0])} lr {pc(t[1])} last {pc(t[2])}")
    if "persistence_map" in judged and "ours" in judged:
        names = sorted({r.room for r in judged["ours"]}); rng = np.random.default_rng(1)
        draws = [np.arange(len(names)), *rng.integers(len(names), size=(1000, len(names)))]
        a, b = (scores(([[r for r in judged[s] if r.room == k] for k in names], draws)) for s in ("ours", "persistence_map"))
        g = 100 * (a - b)[:, 0]; lo, hi = np.nanpercentile(g[1:], [2.5, 97.5]); print(f"   ours minus HiPer-style {g[0]:+.1f} ({lo:+.1f} to {hi:+.1f})")
if __name__ == "__main__" and sys.argv[1] == "score":
    for name, boxes in (x.split(":") for x in sys.argv[2:]):
        print("==", name); report(Path(FOLDER[boxes]), S / "lab" / name, read_config(Path(f"configs/{'synthetic' if boxes == 'synthetic' else '3rscan'}_dev.yaml"))["scoring"])
elif __name__ == "__main__":
    boxes, name, weights, systems = sys.argv[1:5]; extra = {}
    for x in sys.argv[5:]:
        k, v = x.split("=", 1); extra[k] = json.loads(v)
    tier = "synthetic" if boxes == "synthetic" else "3rscan"
    c = read_config(Path(f"configs/{tier}_dev.yaml")); c.pop("decision", None); data = Path(FOLDER[boxes]); t0 = time.time()
    own = json.loads(Path(weights).read_text()) if weights != "frozen" else None
    jobs = []
    for room, q in load_questions(data / "queries.jsonl").items():
        m = c["memory"] | extra | ({"weights": own[room]} if own else {})
        jobs.append((data / "obs" / room, q, systems.split(","), c | {"memory": m}))
    raw = S / "lab" / name; raw.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(4) as pool: done = list(pool.map(one, jobs))
    for n in systems.split(","):
        (raw / f"predictions_{n}.jsonl").write_text("".join(x for d in done for x in d[n]))
    print(f"== {name} ({boxes}, {time.time() - t0:.0f} s)"); report(data, raw, c["scoring"])
