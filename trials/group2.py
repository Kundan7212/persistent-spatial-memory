"""How well are the boxes of one visit grouped? Pairs of matched boxes of one visit, development rooms.
recall: same object -> same stay. precision: same stay -> same object. asked: only boxes named by questions."""
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import psm.memory.stays as st
from psm.eval.truth import load_truth
from psm.io import read_jsonl, read_room
from psm.perception import Perceiver
from psm.store import AsOfStore
def rule(kind, least):
    """fits = votes + IoU as now; `kind` changes which pairs may join at all."""
    base = st.StayBook._fits
    def fits(self, frame, found, look, here):
        f = base(self, frame, found, look, here)
        if kind == "sum": return np.where(f > least, f, 0)
        iou = np.zeros_like(f)
        for j, s in enumerate(here):
            o = None
            for i, d in enumerate(found):
                if f[i, j] > 0:
                    if o is None: o = st.outline(s, frame, look); o = "no" if o is None else o
                    iou[i, j] = 0 if isinstance(o, str) else st.overlap(d.xyxy, o)
        votes = f - iou
        if kind == "iou": return np.where(iou > least, f, 0)
        if kind == "iou_only": return np.where((iou > least) & (votes > .3), 2 * iou, 0)
        if kind == "product": return np.where(votes * iou > least, 2 * votes * iou, 0)
    return fits
CASES = [("name", .0), ("name", .25), ("name", .5), ("name", 1.0)]
def one(job):
    data, room = job; t = load_truth(data / "truth" / f"{room}.json"); fr = AsOfStore(read_room(data / "obs" / room)[0]).view(np.inf).frames; see = Perceiver()
    out = []
    asked = {(q[k]["frame_id"], q[k]["box_id"]) for q in read_jsonl(data / "queries.jsonl") if q["room"] == room for k in ("box_a", "box_b") if q[k]}
    keep = st.StayBook._fits
    for case in CASES:
        st.NAMED = case[1]
        book = st.StayBook()
        for f in fr: book.add(f, see(f), see.look(f))
        n = np.zeros(5)
        by_obj, by_stay = Counter(), Counter(); joint = Counter()
        for (f, b), s in book.of.items():
            o = t.boxes[f].get(b)
            if o: v = book.stays[s].visit; by_obj[v, o] += 1; by_stay[s] += 1; joint[s, o] += 1
        pair = lambda c: sum(x * (x - 1) / 2 for x in c.values())
        out.append((pair(joint), pair(by_obj), pair(by_stay), len(book.stays)))
    st.StayBook._fits = keep
    return np.array(out)
if __name__ == "__main__":
    for boxes in sys.argv[1:]:
        data = Path(f"data/3rscan/{boxes}_boxes"); rooms = sorted(p.name for p in (data / "obs").iterdir())
        with ProcessPoolExecutor(4) as pool: r = sum(pool.map(one, [(data, x) for x in rooms]))
        print("==", boxes)
        for c, (j, o, s, n) in zip(CASES, r): print(f"{c[0]:9s} {c[1]:.2f}  recall {100*j/o:5.1f}  precision {100*j/s:5.1f}  F1 {200*j/(o+s):5.1f}  stays {n:.0f}")
