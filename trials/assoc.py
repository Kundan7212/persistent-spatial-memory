"""Could a fitted rule tell better than votes + outline overlap whether a box belongs to a stay? Development rooms.
Pairs come from the present rule's own run; every room is judged by weights fitted on the others."""
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
import psm.memory.stays as st
from psm.eval.truth import load_truth
from psm.io import read_room
from psm.perception import Perceiver, same_name
from psm.store import AsOfStore
NAMES = ["votes", "iou", "cover", "back", "color", "name", "log n", "age", "alone"]
BASE = st.StayBook._fits
def pairs(job):
    data, room = job; t = load_truth(data / "truth" / f"{room}.json"); see = Perceiver()
    fr = AsOfStore(read_room(data / "obs" / room)[0]).view(np.inf).frames; own, X, y, g = defaultdict(Counter), [], [], []
    def fits(self, frame, found, look, here):
        f = BASE(self, frame, found, look, here)
        for j, s in enumerate(here):
            rows = np.flatnonzero(f[:, j] > 0)
            if not len(rows): continue
            o = st.outline(s, frame, look); who = own[s.index].most_common(1)
            for i in rows:
                d = found[i]; iou = 0.0 if o is None else st.overlap(d.xyxy, o); cover = 0.0 if o is None else st.shared(d.xyxy, o)
                alike = same_name({d.name: 1} if d.name else {}, s.names); extra = 0 if alike is None else st.NAMED * (2 * alike - 1)
                near = float((s.distance(d.points) < st.REACH).mean())
                x = t.boxes[frame.frame_id].get(d.box_id)
                if x is None or not who: continue
                X.append([f[i, j] - iou - extra, iou, cover, near, np.sqrt(max(0, 1 - np.sqrt(d.color * s.color / s.color.sum()).sum())), 0.5 if alike is None else alike,
                          np.log(len(s.frames)), min(frame.t - s.end, 30) / 30, float((f[i] > 0).sum() == 1)]); y.append(who[0][0] == x); g.append(f[i, j])
        return f
    st.StayBook._fits = fits; book = st.StayBook()
    for f in fr:
        book.add(f, see(f), see.look(f))
        for b in f.boxes:
            if (k := (f.frame_id, b.box_id)) in book.of and (o := t.boxes[f.frame_id].get(b.box_id)): own[book.of[k]][o] += 1
    return room, np.array(X), np.array(y, float), np.array(g)
def auc(s, y): r = np.empty(len(s)); r[np.argsort(s, kind="stable")] = np.arange(1, len(s) + 1); n = y.sum(); return (r[y == 1].sum() - n * (n + 1) / 2) / (n * (len(y) - n))
def fit(X, y):
    A = np.c_[X, np.ones(len(X))]
    def loss(w): z = A @ w; return np.logaddexp(0, z).sum() - y @ z + 0.5 * w[:-1] @ w[:-1], A.T @ (1 / (1 + np.exp(-z)) - y) + np.r_[w[:-1], 0]
    return minimize(loss, np.zeros(A.shape[1]), jac=True).x
if __name__ == "__main__":
    for boxes in sys.argv[1:]:
        data = Path(f"data/3rscan/{boxes}_boxes"); rooms = sorted(p.name for p in (data / "obs").iterdir())
        with ProcessPoolExecutor(3) as pool: got = list(pool.map(pairs, [(data, r) for r in rooms]))
        s, base, Y = [], [], []
        for k, (_, X, y, g) in enumerate(got):
            w = fit(np.concatenate([x[1] for i, x in enumerate(got) if i != k]), np.concatenate([x[2] for i, x in enumerate(got) if i != k]))
            s.append(np.c_[X, np.ones(len(X))] @ w); base.append(g); Y.append(y)
        s, base, Y = map(np.concatenate, (s, base, Y)); w = fit(np.concatenate([x[1] for x in got]), np.concatenate([x[2] for x in got]))
        acc = lambda q: max(((q > c) == Y).mean() for c in np.quantile(q, np.linspace(0, 1, 200)))
        print(f"== {boxes}: {len(Y)} pairs, {Y.mean():.1%} true; AUC now {auc(base, Y):.3f}, fitted {auc(s, Y):.3f}; best share right now {acc(base):.1%}, fitted {acc(s):.1%}")
        print("   " + ", ".join(f"{n} {v:+.2f}" for n, v in zip(NAMES + ["bias"], w)))
