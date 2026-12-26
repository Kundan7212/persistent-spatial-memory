"""Follow-up to probe.py on the same two development visits: explains the depth offset and the 'still there' cases,
checks translation units, and draws one overlay for a by-eye check. Usage: as probe.py, plus OUTPUT_PNG."""
import io, runpy, sys, contextlib
from collections import Counter
png = sys.argv.pop(); 
with contextlib.redirect_stdout(io.StringIO()): g = runpy.run_path(__file__.replace("probe2", "probe"))
import numpy as np, zipfile
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
a, b, Pa, Pb = g["a"], g["b"], g["Pa"], g["Pb"]
print("1. depth offset: is it real, or caused by labelled points hidden behind something?")
for v in (a, b):
    D, Z, V = [], [], []
    for i in range(0, len(v.frames), 6):
        d = v.look(i, v.xyz); z = (np.linalg.inv(v.pose[i]) @ np.c_[v.xyz, np.ones(len(v.xyz))].T)[2]
        c = (np.linalg.inv(v.pose[i]) @ np.c_[v.xyz, np.ones(len(v.xyz))].T)[:3]
        h, w = v.depth[i].shape; cell = np.full(len(z), -1); ok = np.isfinite(d)
        u = np.round((v.K[0,0]*c[0,ok]/z[ok]+v.K[0,2])/6).astype(int); r = np.round((v.K[1,1]*c[1,ok]/z[ok]+v.K[1,2])/6).astype(int); cell[ok] = r*1000+u
        zmin = np.full(1000*(h//6+2), np.inf); np.minimum.at(zmin, cell[ok], z[ok]); front = np.zeros(len(z), bool); front[ok] = z[ok] < zmin[cell[ok]] + 0.05   # nearest labelled surface in each 6x6 pixel cell
        D.append(d[ok]); Z.append(z[ok]); V.append(front[ok])
    D, Z, V = map(np.concatenate, (D, Z, V)); n = np.abs(D) < 0.5
    print(f"  {v.id[:8]} all points: median {np.median(D[n])*1000:+.0f} mm | front surface only: median {np.median(D[n&V])*1000:+.0f} mm, median |error| {np.median(abs(D[n&V]))*1000:.0f} mm, within 10 cm {np.mean(abs(D[n&V])<.1)*100:.0f}%")
    print("     front surface by distance:", ", ".join(f"{lo}-{hi} m {np.median(D[n&V&(Z>=lo)&(Z<hi)])*1000:+.0f} mm" for lo, hi in ((0.5,1),(1,1.5),(1.5,2.5),(2.5,4))))
print("\n2. what occupies the old spot in the later visit (nearest labelled object to each old point, within 10 cm)")
tree = cKDTree(Pb)
for o in g["moved"]:
    q = Pa[a.obj == o]; d, j = tree.query(q); c = Counter(b.name.get(k, "unlabelled") + f" {k}" for k in b.obj[j[d < 0.10]])
    print(f"  {o:3d} {a.name.get(o):10s} {np.mean(d<0.10)*100:3.0f}% of old points have a surface nearby:", dict(c.most_common(3)))
print("\n3. translation units")
q = [Pa, Pb]; keep = [~np.isin(v.obj, list(g["changed"] | {0})) for v in (a, b)]
def res(scale):
    P = []
    for v in (a, b):
        T = v.to_ref.copy(); T[:3, 3] *= scale; P.append((T @ np.c_[v.xyz, np.ones(len(v.xyz))].T).T[:, :3])
    return np.median(cKDTree(P[1][keep[1]]).query(P[0][keep[0]][::10])[0]) * 1000
print(f"  translation read as metres: {res(1):.0f} mm between unchanged surfaces; read as millimetres: {res(0.001):.0f} mm")
i = max(range(0, len(b.frames), 3), key=lambda k: len({o for o, n in Counter(b.obj[np.abs(b.look(k, b.xyz)) < 0.1]).items() if n >= 150}))
z = zipfile.ZipFile(f"{g['raw']}/{b.id}/sequence.zip"); im = Image.open(io.BytesIO(z.read(b.frames[i] + ".color.jpg"))).convert("RGB"); dr = ImageDraw.Draw(im)
d = b.look(i, b.xyz); c = (np.linalg.inv(b.pose[i]) @ np.c_[b.xyz, np.ones(len(b.xyz))].T)[:3]; sx, sy = im.width / b.depth[i].shape[1], im.height / b.depth[i].shape[0]
for o in set(b.obj[np.abs(d) < 0.1]) - {0}:
    m = (b.obj == o) & (np.abs(d) < 0.1)
    if m.sum() < 150 or b.name.get(o) in ("wall", "floor", "ceiling"): continue
    u = (b.K[0,0]*c[0,m]/c[2,m]+b.K[0,2])*sx; r = (b.K[1,1]*c[1,m]/c[2,m]+b.K[1,2])*sy
    lo, hi = np.percentile(u, [2, 98]), np.percentile(r, [2, 98]); dr.rectangle([lo[0], hi[0], lo[1], hi[1]], outline=(255, 0, 0), width=3); dr.text((lo[0]+4, hi[0]+4), f"{b.name.get(o)} {o}", fill=(255, 255, 0))
im.save(png)
