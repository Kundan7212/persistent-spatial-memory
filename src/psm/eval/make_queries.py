"""Draw queries and write two files: queries.jsonl (public) and truth/labels.jsonl (scorer only)."""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from psm.eval.evidence import EMPTY_FRAMES, SAME_PLACE, TOO_CLOSE, AsOfEvidence, RoomEvidence
from psm.eval.truth import RoomTruth, load_truth
from psm.io import read_room, write_jsonl
from psm.store import AsOfStore

TYPES = ("same_object", "left_right", "last_seen")
CASES = ("camera_motion", "missed_detection", "look_alike", "moved", "appeared", "removed")
Sight = tuple[float, str, str, str]  # time, frame, box, object


def label(e: AsOfEvidence, kind: str, a: Sight, b: Sight | None) -> dict[str, Any]:
    """World truth and evidence support for one query. They are kept apart on purpose."""
    truth, t = e.room.truth, e.t
    support, reason, broken = True, "", False
    true: Any
    if kind == "same_object":
        assert b is not None
        true = "same" if a[3] == b[3] else "different"
        verdict = e.identity(a[0], a[3], b[0], b[3])
        if verdict is None:
            support, reason = False, "identity_ambiguous"
        broken = verdict is not None and verdict != true
    elif kind == "last_seen":
        last_t = max(s for (s, o) in e.of if o == a[3])
        frame = next(f.frame_id for f in e.room.frames if f.t == last_t)
        center = truth.objects[a[3]].center(last_t)
        assert center is not None
        true = {"frame_id": frame, "t": last_t, "position": np.round(center, 4).tolist()}
        last, clear = e.last_anchor(a[0], a[3])
        if not clear:
            support, reason = False, "identity_ambiguous"
        broken = clear and e.anchors[last].end != last_t
    else:
        assert b is not None
        centers = [truth.objects[s[3]].center(t) for s in (a, b)]
        gone = any(c is None for c in centers)
        dx = 0.0 if gone else float(centers[0][0] - centers[1][0])  # type: ignore[index]
        true = "none" if gone else ("left" if dx < 0 else "right")
        reasons = [e.location_now(s[0], s[3]) for s in (a, b)]
        for r in ("identity_ambiguous", "seen_empty", "stale_not_rechecked"):
            if r in reasons:
                support, reason = False, r
                break
        # The label may use only what was seen, so the gap is between the places last seen (D35).
        gap = float(e.last_place(a[0], a[3])[0] - e.last_place(b[0], b[3])[0])
        broken = support and true != ("left" if gap < 0 else "right")
        if support and abs(gap) < TOO_CLOSE:
            support, reason = False, "too_close"
    return {
        "truth": true,
        "supported": support,
        "reason": reason,
        "assumption_broken": bool(broken),
        "ambiguous_look": any(e.alike_seen(s[3]) for s in (a, b) if s),
    }


def cases(truth: RoomTruth, e: AsOfEvidence, a: Sight, b: Sight | None) -> list[str]:
    """Which of the assignment's situations this query contains. Uses true identities."""
    tags = set()
    t, start = e.t, e.room.frames[0].visit
    pose = {f.frame_id: f.world_from_camera for f in e.room.frames}
    now = max((f for f in e.room.frames if f.t <= t), key=lambda f: f.t)
    for s in (a, b):
        if s is None:
            continue
        o = truth.objects[s[3]]
        unsure = o.uncertain(t)
        first, here = o.center(s[0]), None if unsure else o.center(t)
        shifted = (
            first is not None and here is not None and np.linalg.norm(first - here) > SAME_PLACE
        )
        turn = pose[s[1]][:3, 2] @ now.world_from_camera[:3, 2]
        step = np.linalg.norm(pose[s[1]][:3, 3] - now.world_from_camera[:3, 3])
        if not shifted and here is not None and (step > 0.5 or turn < np.cos(np.radians(20))):
            tags.add("camera_motion")
        if shifted:
            tags.add("moved")
        if here is None and not unsure:
            tags.add("removed")
        if e.room.visit[s[1]] > start and _appeared(e, s[3]):
            tags.add("appeared")
        if e.alike_seen(s[3]):
            tags.add("look_alike")
        if any(s[3] in ids and s[0] <= e.room.t[f] <= t for f, ids in truth.dropped.items()):
            tags.add("missed_detection")
    if b and a[3] == b[3]:
        centers = [truth.objects[s[3]].center(s[0]) for s in (a, b)]
        if np.linalg.norm(centers[0] - centers[1]) > SAME_PLACE:  # type: ignore[operator]
            tags.add("moved")
    return [c for c in CASES if c in tags]


def _appeared(e: AsOfEvidence, oid: str) -> bool:
    """New since the first visit. Real scans miss objects, so there its spot must have been seen
    empty in the first visit before we call the object new."""
    first = e.room.frames[0].visit
    end = max(f.t for f in e.room.frames if f.visit == first)
    if e.room.truth.objects[oid].placements[0].t0 <= end:
        return False
    empty = sum(t <= end for t in e.room.empty[(oid, 0)])
    return empty >= EMPTY_FRAMES or not e.room.truth.still_during_visit


PAIR_SHARES = ((0.3, "moved"), (0.3, "twin"), (0.25, "unmoved"), (0.15, "other"))


def _apart(truth: RoomTruth, x: Sight, y: Sight) -> bool:
    p, q = truth.objects[x[3]].center(x[0]), truth.objects[y[3]].center(y[0])
    assert p is not None and q is not None
    return bool(np.linalg.norm(p - q) > SAME_PLACE)


def draw(
    truth: RoomTruth, sights: list[Sight], times: list[float], rng: np.random.Generator
) -> Any:
    """One random candidate: (time, type, A, B). None when the draw is unusable."""
    kind = TYPES[int(rng.integers(3))]
    t = times[int(rng.integers(len(times) // 6, len(times)))]
    past = [s for s in sights if s[0] <= t]
    if len(past) < 2:
        return None
    a = past[int(rng.integers(len(past)))]
    if kind == "last_seen":
        return t, kind, a, None
    look = truth.objects[a[3]].look
    twins = [s for s in past if s[3] != a[3] and truth.objects[s[3]].look == look]
    others = [s for s in past if s[3] != a[3]]
    want = rng.random()
    if kind == "left_right":
        pool = twins if want < 0.4 and twins else others
    else:
        away = [s for s in past if s[3] == a[3] and _apart(truth, s, a)]
        near = [s for s in past if s[3] == a[3] and s[1] != a[1] and not _apart(truth, s, a)]
        for share, choice in PAIR_SHARES:
            pool = {"moved": away, "twin": twins, "unmoved": near, "other": others}[choice]
            if want < share:
                break
            want -= share
        if rng.random() < 0.8:  # mostly ask across a gap, not within an unbroken chain
            pool = [s for s in pool if abs(s[0] - a[0]) > 2 * truth.chain_gap] or pool
    if not pool:
        return None
    b = pool[int(rng.integers(len(pool)))]
    if kind == "left_right" and any(truth.objects[s[3]].uncertain(t) for s in (a, b)):
        return None  # the data does not say where, or whether, the object was
    return t, kind, a, b


def make_room_queries(
    truth: RoomTruth, evidence: RoomEvidence, per_type: int, rng: np.random.Generator
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Balance over case types: each pick serves the case that has been picked least so far."""
    sights: list[Sight] = [
        (f.t, f.frame_id, box, oid)
        for f in evidence.frames
        for box, oid in truth.boxes.get(f.frame_id, {}).items()
    ]
    times = [f.t for f in evidence.frames]
    pool: dict[str, list[Any]] = {k: [] for k in TYPES}
    as_of: dict[float, AsOfEvidence] = {}
    for _ in range(per_type * 40):
        drawn = draw(truth, sights, times, rng)
        if drawn is None or len(pool[drawn[1]]) >= per_type * 10:
            continue
        t, kind, a, b = drawn
        if t not in as_of:
            as_of[t] = evidence.at(t)
        pool[kind].append((t, a, b, cases(truth, as_of[t], a, b)))
    out = []
    for kind in TYPES:
        count: Counter[str] = Counter()
        left = pool[kind]
        for _ in range(min(per_type, len(left))):
            order = sorted(CASES, key=lambda c: (count[c], CASES.index(c)))
            pick = next((i for c in order for i, q in enumerate(left) if c in q[3]), 0)
            t, a, b, tags = left.pop(pick)
            count.update(tags)
            query = {
                "tier": truth.tier,
                "room": truth.room,
                "t": t,
                "type": kind,
                "box_a": {"frame_id": a[1], "box_id": a[2]},
                "box_b": {"frame_id": b[1], "box_id": b[2]} if b else None,
                "case_tags": tags,
            }
            out.append((query, label(as_of[t], kind, a, b)))
    return out


def _one_room(job: tuple[Path, str, int, int, int]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    data, room, n, per_type, seed = job
    truth = load_truth(data / "truth" / f"{room}.json")
    log, _ = read_room(data / "obs" / room)
    evidence = RoomEvidence(truth, AsOfStore(log).view(float("inf")).frames)
    return make_room_queries(truth, evidence, per_type, np.random.default_rng([seed, n]))


def make_queries(data: Path, per_type: int, seed: int, workers: int = 4) -> list[dict[str, Any]]:
    """Each room is drawn from its own seed, so the number of workers changes nothing."""
    names = sorted(p.name for p in (data / "obs").iterdir())
    jobs = [(data, room, n, per_type, seed) for n, room in enumerate(names)]
    if workers <= 1 or len(jobs) == 1:
        rooms = [_one_room(j) for j in jobs]
    else:
        with ProcessPoolExecutor(min(workers, len(jobs))) as pool:
            rooms = list(pool.map(_one_room, jobs))
    queries, labels = [], []
    for name, found in zip(names, rooms, strict=True):
        for k, (query, lab) in enumerate(found):
            key = {"query_id": f"{name}_q{k:03d}"}
            queries.append({**key, **query})
            labels.append({**key, **lab})
    write_jsonl(data / "queries.jsonl", queries)
    write_jsonl(data / "truth" / "labels.jsonl", labels)
    return [{**q, **lab} for q, lab in zip(queries, labels, strict=True)]
