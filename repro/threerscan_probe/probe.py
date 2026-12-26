"""Phase 0 data check on two DEVELOPMENT visits of one 3RScan train room. Not system code.

Asks whether the plan's assumptions hold on real files:
  1. Do labels, poses and sensor depth agree when labelled points are projected into frames?
  2. Do two visits line up after the official alignment?
  3. How many 2D boxes would projection give, and are there look-alikes?
  4. For objects that moved, was the old spot actually looked at in the later visit?
Usage: python -I probe.py METADATA_JSON RAW_DIR VISIT_A VISIT_B
"""
import json, re, sys, zipfile
from collections import Counter, defaultdict
import numpy as np

meta, raw, A, B = sys.argv[1:5]
MARGIN = 0.10          # metres: "same surface" or "seen past it"
MIN_POINTS = 30        # labelled points that must agree with depth to count an object as visible
rooms = json.load(open(meta, encoding="utf8"))
room = next(r for r in rooms if A in [r["reference"]] + [s["reference"] for s in r["scans"]])
assert room["type"] == "train", "development rooms only"

def ply(path):
    f = open(path, "rb"); fmt = None; props = []; n = 0; in_v = False
    while (line := f.readline().decode("ascii").strip()) != "end_header":
        w = line.split()
        if w[0] == "format": fmt = w[1]
        elif w[0] == "element": in_v = w[1] == "vertex"; n = int(w[2]) if in_v else n
        elif w[0] == "property" and in_v: props.append((w[2], w[1]))
    if fmt == "ascii":
        t = np.loadtxt(f, max_rows=n); return {p: t[:, i] for i, (p, _) in enumerate(props)}
    T = {"float": "<f4", "double": "<f8", "uchar": "u1", "uint8": "u1", "ushort": "<u2", "uint16": "<u2", "short": "<i2", "int": "<i4", "uint": "<u4", "float32": "<f4", "int32": "<i4", "uint32": "<u4"}
    t = np.frombuffer(f.read(np.dtype([(p, T[k]) for p, k in props]).itemsize * n), dtype=[(p, T[k]) for p, k in props])
    return {p: t[p] for p, _ in props}

def pgm(b):
    m = re.match(rb"P5\s+(?:#.*\n)?(\d+)\s+(\d+)\s+(\d+)\s", b); w, h, mx = map(int, m.groups())
    return np.frombuffer(b[m.end():], ">u2" if mx > 255 else "u1").reshape(h, w)

class Visit:
    def __init__(s, sid):
        s.id = sid; p = ply(f"{raw}/{sid}/labels.instances.annotated.v2.ply")
        s.xyz = np.c_[p["x"], p["y"], p["z"]].astype(float); s.obj = p["objectId"].astype(int)
        s.name = {g["objectId"]: g["label"] for g in json.load(open(f"{raw}/{sid}/semseg.v2.json"))["segGroups"]}
        z = zipfile.ZipFile(f"{raw}/{sid}/sequence.zip"); names = z.namelist()
        info = dict(l.split(" = ") for l in z.read(next(n for n in names if n.endswith("_info.txt"))).decode().splitlines() if " = " in l)
        s.K = np.array(info["m_calibrationDepthIntrinsic"].split(), float).reshape(4, 4)
        s.frames = sorted(n[:-10] for n in names if n.endswith(".depth.pgm")); s.depth = []; s.pose = []
        for n in s.frames:
            s.depth.append(pgm(z.read(n + ".depth.pgm")) / 1000.0)
            s.pose.append(np.array(z.read(n + ".pose.txt").split(), float).reshape(4, 4))
        s.valid = [bool(np.isfinite(P).all() and abs(np.linalg.det(P[:3, :3]) - 1) < 1e-2) for P in s.pose]
        r = next((x for x in room["scans"] if x["reference"] == sid), None)
        s.to_ref = np.eye(4) if r is None else np.array(r["transform"], float).reshape(4, 4, order="F"); s.rec = r
    def look(s, i, pts):
        """Depth of each point in frame i minus measured depth there; NaN when outside or no reading."""
        c = (np.linalg.inv(s.pose[i]) @ np.c_[pts, np.ones(len(pts))].T)[:3]; d = np.full(len(pts), np.nan); ok = c[2] > 0.1
        u = np.zeros(len(pts), int); v = u.copy()
        u[ok] = np.round(s.K[0, 0] * c[0, ok] / c[2, ok] + s.K[0, 2]); v[ok] = np.round(s.K[1, 1] * c[1, ok] / c[2, ok] + s.K[1, 2])
        h, w = s.depth[i].shape; ok &= (u >= 0) & (u < w) & (v >= 0) & (v < h); m = s.depth[i][v[ok], u[ok]]
        d[ok] = np.where(m > 0, c[2, ok] - m, np.nan); return d

a, b = Visit(A), Visit(B)
print("room type:", room["type"], "| look-alike groups in metadata:", len(room["ambiguity"]))
for v in (a, b):
    rng = np.random.default_rng(0); idx = np.arange(len(v.xyz)) if len(v.xyz) < 40000 else rng.choice(len(v.xyz), 40000, False)
    P, O = v.xyz[idx], v.obj[idx]; boxes = Counter(); res = []; step = max(1, len(v.frames) // 60); used = 0
    for i in range(0, len(v.frames), step):
        if not v.valid[i]: continue
        used += 1; d = v.look(i, P); near = np.abs(d) < 0.5; res.append(d[near])   # 0.5 m cut removes occluded points
        for o, n in Counter(O[np.abs(d) < MARGIN]).items(): boxes[o] += n >= MIN_POINTS
    r = np.concatenate(res); seen = {o for o, n in boxes.items() if n and o}
    print(f"\nvisit {v.id[:8]}: {len(v.frames)} frames, {sum(v.valid)} valid poses, {len(v.xyz)} labelled points, {len(v.name)} objects")
    print(f"  depth holes: {np.mean([np.mean(x == 0) for x in v.depth])*100:.1f}% of pixels; median valid depth {np.median(np.concatenate([x[x>0][::50] for x in v.depth])):.2f} m")
    print(f"  projected label minus sensor depth ({used} frames): median {np.median(r)*1000:+.0f} mm, median |error| {np.median(np.abs(r))*1000:.0f} mm, within 10 cm {np.mean(np.abs(r)<MARGIN)*100:.0f}%")
    idn = [int(re.search(r"frame-(\d+)", n).group(1)) for n in v.frames]; ok = [i for i in range(len(v.frames) - 1) if v.valid[i] and v.valid[i + 1]]
    mv = [np.linalg.norm(v.pose[i + 1][:3, 3] - v.pose[i][:3, 3]) for i in ok]; tu = [np.degrees(np.arccos(np.clip((np.trace(v.pose[i][:3, :3].T @ v.pose[i + 1][:3, :3]) - 1) / 2, -1, 1))) for i in ok]
    print(f"  frame numbers {idn[0]}-{idn[-1]}, gaps in numbering {sum(np.diff(idn) != 1)}; camera motion per frame: median {np.median(mv)*100:.1f} cm and {np.median(tu):.1f} deg, 95th percentile {np.percentile(mv,95)*100:.1f} cm and {np.percentile(tu,95):.1f} deg")
    print(f"  objects visible in at least one sampled frame: {len(seen)} of {len(v.name)}; boxes per frame {sum(n for o,n in boxes.items() if o)/used:.1f}")
    print("  labels used more than once:", {k: n for k, n in Counter(v.name.values()).items() if n > 1})

print("\nalignment between the visits, after the official transform to the reference frame")
to = lambda v, P: (v.to_ref @ np.c_[P, np.ones(len(P))].T).T[:, :3]
Pa, Pb = to(a, a.xyz), to(b, b.xyz)
changed = {r["instance_reference"] for v in (a, b) if v.rec for r in v.rec["rigid"]} | {i for v in (a, b) if v.rec for i in v.rec["nonrigid"] + v.rec["removed"]}
from scipy.spatial import cKDTree
for order, T in (("column-major (used here)", None), ("row-major (check)", "C")):
    if T: Qa, Qb = [(np.array(v.rec["transform"], float).reshape(4, 4) @ np.c_[v.xyz, np.ones(len(v.xyz))].T).T[:, :3] if v.rec else v.xyz for v in (a, b)]
    else: Qa, Qb = Pa, Pb
    sa, sb = ~np.isin(a.obj, list(changed | {0})), ~np.isin(b.obj, list(changed | {0})); common = set(a.obj[sa]) & set(b.obj[sb])
    d = cKDTree(Qb[np.isin(b.obj, list(common))]).query(Qa[np.isin(a.obj, list(common))][::10])[0]
    print(f"  {order}: {len(common)} unchanged objects shared; nearest-surface distance median {np.median(d)*1000:.0f} mm, 90th percentile {np.percentile(d,90)*1000:.0f} mm")

print("\nobjects annotated as moved: what the later visit saw at the OLD spot")
tally = Counter(); moved = sorted(({r["instance_reference"] for v in (a, b) if v.rec for r in v.rec["rigid"]}) & set(a.obj))
inv = np.linalg.inv(b.to_ref)
for o in moved:
    old = Pa[a.obj == o]; old = old[:: max(1, len(old) // 400)]; q = (inv @ np.c_[old, np.ones(len(old))].T).T[:, :3]; past = same = 0
    for i in range(len(b.frames)):
        if b.valid[i]:
            d = b.look(i, q); n = np.isfinite(d).sum()
            if n >= 0.3 * len(q): past += np.mean(d[np.isfinite(d)] < -MARGIN) > 0.7; same += np.mean(np.abs(d[np.isfinite(d)]) < MARGIN) > 0.5
    here = o in set(b.obj); shift = np.linalg.norm(np.median(Pb[b.obj == o], 0) - np.median(Pa[a.obj == o], 0)) if here else np.nan
    state = "seen empty" if past >= 3 and past > same else "surface still there" if same >= 3 else "not looked at enough"
    tally[state] += 1; print(f"  {o:3d} {a.name.get(o,'?'):14s} in later visit: {str(here):5s} median shift {shift:5.2f} m | frames seeing past old spot {past:3d}, frames with surface there {same:3d} -> {state}")
print("  totals:", dict(tally))
