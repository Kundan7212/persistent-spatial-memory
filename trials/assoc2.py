"""Grouping quality if a box joins the stay with the highest fitted chance (left-room-out weights). python assoc2.py BOXES"""
import sys
sys.path.insert(0, __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0])
import assoc as a
import numpy as np
from assoc import *
CUTS = [.2, .3, .4, .5, .6]
def feats(self, frame, found, look, here, f):
    out = np.full((len(found), len(here), 9), np.nan)
    for j, s in enumerate(here):
        rows = np.flatnonzero(f[:, j] > 0)
        if not len(rows): continue
        o = st.outline(s, frame, look)
        for i in rows:
            d = found[i]; iou = 0.0 if o is None else st.overlap(d.xyxy, o); cover = 0.0 if o is None else st.shared(d.xyxy, o)
            alike = same_name({d.name: 1} if d.name else {}, s.names); extra = 0 if alike is None else st.NAMED * (2 * alike - 1)
            near = float((s.distance(d.points) < st.REACH).mean())
            out[i, j] = [f[i, j] - iou - extra, iou, cover, near, np.sqrt(max(0, 1 - np.sqrt(d.color * s.color / s.color.sum()).sum())), 0.5 if alike is None else alike, np.log(len(s.frames)), min(frame.t - s.end, 30) / 30, float((f[i] > 0).sum() == 1)]
    return out
def grouped(job):
    data, room, w, cut = job; t = load_truth(data / "truth" / f"{room}.json"); see = Perceiver(); fr = AsOfStore(read_room(data / "obs" / room)[0]).view(np.inf).frames
    if w is not None:
        def fits(self, frame, found, look, here):
            f = BASE(self, frame, found, look, here)
            if not f.size: return f
            z = feats(self, frame, found, look, here, f) @ w[:-1] + w[-1]
            return np.nan_to_num(1 / (1 + np.exp(-z)), nan=0.0)
        st.StayBook._fits = fits; st.MIN_FIT = cut
    else: st.StayBook._fits = BASE; st.MIN_FIT = 0.2
    book = st.StayBook()
    for f in fr: book.add(f, see(f), see.look(f))
    by_obj, by_stay, joint = Counter(), Counter(), Counter()
    for (f, b), s in book.of.items():
        if o := t.boxes[f].get(b): v = book.stays[s].visit; by_obj[v, o] += 1; by_stay[s] += 1; joint[s, o] += 1
    pair = lambda c: sum(x * (x - 1) / 2 for x in c.values())
    return np.array([pair(joint), pair(by_obj), pair(by_stay), len(book.stays)])
if __name__ == "__main__":
    boxes = sys.argv[1]; data = Path(f"data/3rscan/{boxes}_boxes"); rooms = sorted(p.name for p in (data / "obs").iterdir())
    with ProcessPoolExecutor(3) as pool:
        got = list(pool.map(pairs, [(data, r) for r in rooms]))
        own = [fit(np.concatenate([x[1] for i, x in enumerate(got) if i != k]), np.concatenate([x[2] for i, x in enumerate(got) if i != k])) for k in range(len(rooms))]
        jobs = [(data, r, None, 0) for r in rooms] + [(data, r, own[k], c) for c in CUTS for k, r in enumerate(rooms)]
        res = np.array(list(pool.map(grouped, jobs))).reshape(-1, len(rooms), 4).sum(1)
    for c, (j, o, s, n) in zip(["now"] + CUTS, res): print(f"{str(c):4s} recall {100*j/o:5.1f}  precision {100*j/s:5.1f}  F1 {200*j/(o+s):5.1f}  stays {n:.0f}")
