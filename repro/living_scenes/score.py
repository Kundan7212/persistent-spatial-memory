"""Score the 3RScan matches as the authors do, then run our diagnostic.

Reproduction: recall over objects present in both visits (Table 3 of the paper).
Diagnostic: what happens to objects that are NOT in the later visit, which that recall ignores?
  1. How often is such an object matched to something anyway?
  2. Can a similarity threshold tell a true match from a forced one?
  3. Of the objects left unmatched, which the paper treats as removed, how many had their old
     place actually seen empty?

Usage: python score.py LIVING_SCENES_DIR METADATA_JSON PREPARED_DIR OUTPUT_JSON MATCHES_JSON...
Run in the project environment.
"""

import ast
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from psm.threerscan import column_major, load_metadata


def authors_function(path, name):
    """Take one function from the authors' file, unchanged, without importing its dependencies."""
    tree = ast.parse(Path(path).read_text(encoding="utf8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    scope = {"np": np}
    exec(compile(ast.Module([node], []), str(path), "exec"), scope)
    return scope[name]


def moved_objects(scan):
    """The authors' rule: turned by more than 1 degree or shifted by more than 5 cm."""
    scene, out = column_major(scan["transform"]), set()
    for r in scan["rigid"]:
        t = np.linalg.inv(column_major(r["transform"]))
        cos = (np.trace(t[:3, :3].T @ scene[:3, :3]) - 1) / 2
        turn = np.degrees(np.arccos(np.clip(cos, -1, 1)))
        if turn > 1 or np.linalg.norm(t[:3, 3] - scene[:3, 3]) > 0.05:
            out.add(r["instance_reference"])
    return out


def hungarian(similarity):
    match = np.full(len(similarity), -1)
    rows, cols = linear_sum_assignment(-np.array(similarity))
    match[rows] = cols
    return match.tolist()


def percent(top, bottom):
    return f"{100 * top / bottom:.2f}% ({top} of {bottom})" if bottom else "none"


def auroc(good, bad):
    """Chance that a random true match has a higher similarity than a random forced one."""
    if not good or not bad:
        return float("nan")
    g, b = np.array(good)[:, None], np.array(bad)[None]
    return float(((g > b) + 0.5 * (g == b)).mean())


def main():
    repo, meta, prepared, out, *files = sys.argv[1:]
    disambiguate = authors_function(Path(repo) / "eval_3rscan.py", "disambiguiate")
    meta = load_metadata(Path(meta))
    places = {
        (p["visit"], p["object"]): p
        for p in json.loads((Path(prepared) / "places.json").read_text())
    }
    pairs = sorted(
        (r for f in files for r in json.loads(Path(f).read_text())), key=lambda r: r["visit"]
    )
    saved = {"rooms": len({r["room"] for r in pairs}), "visit_pairs": len(pairs)}
    print(f"{saved['rooms']} rooms, {len(pairs)} visit pairs")
    rooms = json.loads((Path(prepared) / "rooms.json").read_text())
    offered = sum(len(r["visits"]) - 1 for r in rooms)
    scored = {r["visit"] for r in pairs}
    lost = sum(p["visit"] not in scored for p in places.values())
    print(
        f"Not scored, as in the authors' code: {len(rooms) - saved['rooms']} rooms and "
        f"{offered - len(pairs)} visit pairs where a visit has no usable object "
        f"({lost} first-visit objects)"
    )
    for method in ("greedy", "hungarian"):
        right, total, levels = Counter(), Counter(), Counter()
        fate, absent, kept, forced = defaultdict(Counter), Counter(), [], []
        by_room: dict = defaultdict(lambda: np.zeros(4))
        for r in pairs:
            record = meta[r["room"]]
            scan = next(s for s in record["scans"] if s["reference"] == r["visit"])
            moved, first, later = moved_objects(scan), np.array(r["first"]), np.array(r["later"])
            match = np.array(r["greedy"] if method == "greedy" else hungarian(r["similarity"]))
            said = np.where(match >= 0, later[match], -1)
            fixed = said.copy()
            if record["ambiguity"]:
                fixed = disambiguate(fixed, first, record["ambiguity"])
            fixed[match < 0] = -1
            both = np.isin(first, later)
            for i, o in enumerate(first.tolist()):
                score = r["similarity"][i][match[i]] if match[i] >= 0 else None
                place = places[(r["visit"], o)]
                by_room[r["room"]] += [
                    both[i] and fixed[i] == o,
                    both[i],
                    not both[i] and match[i] >= 0,
                    not both[i],
                ]
                if both[i]:
                    kind = "dynamic" if o in moved else "static"
                    total.update([kind, "all"])
                    if fixed[i] == o:
                        right.update([kind, "all"])
                        kept.append(score)
                else:
                    why = (
                        "listed as removed"
                        if place["listed_removed"]
                        else "scanned, but under 1024 points"
                        if place["in_scan"]
                        else "missing from the scan, no explanation"
                    )
                    absent[why] += 1
                    fate[why]["matched to something" if match[i] >= 0 else "left unmatched"] += 1
                    fate[why]["old place " + place["old_place"]] += 1
                    if match[i] >= 0:
                        forced.append(score)
                if match[i] < 0:
                    there = "in both visits" if both[i] else "absent"
                    fate["UNMATCHED"][there] += 1
                    fate["UNMATCHED"]["old place " + place["old_place"]] += 1
                    if both[i] or place["in_scan"]:
                        verdict = "still in the later scan, so not removed"
                    elif place["listed_removed"]:
                        verdict = "listed as removed"
                    else:
                        verdict = "not in the scan, old place " + place["old_place"]
                    fate["VERDICT"][verdict] += 1
            if both.any():
                share = (fixed == first)[both].mean()
                levels.update([x for x in (25, 50, 75) if 100 * share >= x])
            levels["pairs"] += 1
        print(f"\n== {method} matching ==")
        print("Recall over objects present in both visits (the paper's metric):")
        for kind in ("static", "dynamic", "all"):
            print(f"  {kind:8s} {percent(right[kind], total[kind])}")
        shares = ", ".join(f"@{x}% {100 * levels[x] / levels['pairs']:.2f}" for x in (25, 50, 75))
        print(f"  visit pairs with recall at least: {shares}")
        n, m = sum(absent.values()), len(forced)
        print(f"Objects of the first visit that the later visit does not offer: {n}")
        print(f"  matched to something else anyway: {percent(m, n)}")
        for why, count in absent.items():
            print(f"  {why}: {count}  {dict(fate[why])}")
        print(f"Left unmatched, so 'removed' in the paper's reading: {dict(fate['UNMATCHED'])}")
        for verdict, count in fate["VERDICT"].most_common():
            print(f"  {verdict}: {percent(count, sum(fate['VERDICT'].values()))}")
        rows = np.array(list(by_room.values()))
        draws = rows[np.random.default_rng(0).integers(len(rows), size=(10000, len(rows)))].sum(1)
        for name, a, b in (("recall", 0, 1), ("matched although not offered", 2, 3)):
            some = draws[:, b] > 0
            low, high = np.percentile(100 * draws[some, a] / draws[some, b], [2.5, 97.5])
            saved[f"{method} {name}, 95% interval over rooms"] = [low, high]
            print(f"95% interval over rooms, {name}: {low:.1f} to {high:.1f}%")
        print(f"Similarity, true match vs forced match: AUROC {auroc(kept, forced):.3f}")
        if forced:
            for q in (50, 80, 95):
                gate = np.percentile(kept, 100 - q)
                passed = np.mean(np.array(forced) >= gate)
                print(
                    f"  a gate keeping {q}% of true matches lets {100 * passed:.0f}% of forced through"
                )
        saved[method] = {
            "right": right,
            "total": total,
            "absent": absent,
            "forced": m,
            "fate": fate,
            "auroc": auroc(kept, forced),
        }
    Path(out).write_text(json.dumps(saved, indent=1) + "\n", newline="\n")


if __name__ == "__main__":
    main()
