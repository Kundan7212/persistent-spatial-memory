"""Two worlds with the same pictures up to t must get the same label (protocol, section 6).

Whether a question can be answered may depend on what was seen, never on what changed unseen.
"""

import random
from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import settings as limits
from hypothesis import strategies as st

from psm.eval.evidence import RoomEvidence
from psm.eval.make_queries import TYPES, label
from psm.eval.truth import Placement, load_truth
from psm.io import read_jsonl, read_room
from psm.store import AsOfStore
from tests.test_evidence import story

HERE, NEAR, FAR = [0.0, 0, 0], [0.05, 0, 0], [2.0, 0, 0]
A, B = (0, "f0", "ba", "a"), (0, "f0", "bb", "b")


def told(e, a=A, b=B):
    x = label(e, "left_right", a, b)
    return x["supported"], x["reason"], x["truth"], x["assumption_broken"]


def test_an_unseen_move_does_not_make_a_close_pair_answerable():
    """A and B are seen 5 cm apart. In one world A then moves 2 m away while nobody looks."""
    seen = [(0, 0, "ab"), (5, 0, "")]
    stays = {"a": ("bin", [(0, 9, NEAR)]), "b": ("box", [(0, 9, HERE)])}
    moves = {**stays, "a": ("bin", [(0, 2, NEAR), (3, 9, [-2.0, 0, 0])])}
    assert told(story(stays, seen).at(5)) == (False, "too_close", "right", False)
    assert told(story(moves, seen).at(5)) == (False, "too_close", "left", True)


def test_an_unseen_move_does_not_make_a_clear_pair_too_close():
    """Seen 2 m apart, then A moves next to B unseen. The pictures still say "right"."""
    seen = [(0, 0, "ab"), (5, 0, "")]
    world = {"a": ("bin", [(0, 2, FAR), (3, 9, [-0.05, 0, 0])]), "b": ("box", [(0, 9, HERE)])}
    assert told(story(world, seen).at(5)) == (True, "", "left", True)


def test_the_last_picture_counts_not_the_first():
    world = {"a": ("bin", [(0, 2, NEAR), (3, 9, FAR)]), "b": ("box", [(0, 9, HERE)])}
    seen = [(0, 0, "ab"), (5, 0, "ab"), (6, 0, "ab"), (7, 0, "ab")]
    e = story(world, seen, empty={("a", 0): [5, 6, 7]}).at(7)
    assert told(e) == (True, "", "right", False)


def test_a_replaced_twin_is_one_object_by_the_pictures():
    """A is taken away, its twin B appears elsewhere: the pictures show one bin that moved."""
    world = {"a": ("bin", [(0, 2, HERE)]), "b": ("bin", [(3, 9, FAR)])}
    seen = [(0, 0, "a"), (5, 0, "b"), (6, 0, "b"), (7, 0, "b")]
    e = story(world, seen, empty={("a", 0): [5, 6, 7]}).at(7)
    assert told(e, b=(5, "f5", "bb", "b")) == (False, "too_close", "none", True)


PLACES = [HERE, NEAR, [1.0, 0, 0], FAR]
TIMES = range(7)
somewhere = st.sampled_from([None, 0, 1, 2, 3])  # None: not in the room
one_object = st.tuples(
    st.sampled_from(["bin", "box"]),
    st.lists(st.booleans(), min_size=7, max_size=7),  # is it boxed at this time?
    st.lists(somewhere, min_size=7, max_size=7),  # where it is in world one
    st.lists(somewhere, min_size=7, max_size=7),  # and, when not boxed, in world two
)


@limits(max_examples=400, deadline=None)
@given(st.lists(one_object, min_size=2, max_size=4), st.booleans())
def test_worlds_with_the_same_pictures_get_the_same_label(objects, looked):
    names = "abcd"[: len(objects)]
    boxed = [[s and w is not None for s, w in zip(o[1], o[2], strict=True)] for o in objects]
    one = [o[2] for o in objects]
    two = [
        [w if s else u for s, w, u in zip(b, o[2], o[3], strict=True)]
        for b, o in zip(boxed, objects, strict=True)
    ]
    # a place may be seen empty only when nothing stands there in either world
    empty = [
        [i for i in TIMES if looked and all(where[i] != p for where in one + two)]
        for p in range(len(PLACES))
    ]
    seen = [(i, i // 3, [n for n, b in zip(names, boxed, strict=True) if b[i]]) for i in TIMES]
    worlds = []
    for where in (one, two):
        stays, gaps = {}, {}
        for name, path, o in zip(names, where, objects, strict=True):
            starts = [
                i for i in TIMES if path[i] is not None and (i == 0 or path[i] != path[i - 1])
            ]
            stays[name] = o[0], []
            for k, i in enumerate(starts):
                end = next((j for j in range(i, 7) if path[j] != path[i]), 7) - 1
                stays[name][1].append((i, end, PLACES[path[i]]))
                gaps[name, k] = empty[path[i]]
        worlds.append(story(stays, seen, gaps).at(6))
    sights = [(i, f"f{i}", f"b{n}", n) for i, _, found in seen for n in found]
    for a in sights:
        for b in [s for s in sights if s[3] != a[3]] or [None]:
            for kind in TYPES if b else ("last_seen",):
                x, y = (label(e, kind, a, None if kind == "last_seen" else b) for e in worlds)
                assert (x["supported"], x["reason"]) == (y["supported"], y["reason"]), (kind, a, b)


@pytest.mark.parametrize("tier", ["synthetic", "3rscan"])
def test_labels_of_the_development_rooms_do_not_depend_on_unseen_changes(tier):
    """For every question: after its last box, each object jumps elsewhere or vanishes."""
    data = Path("data") / tier / "dev"
    if not (data / "truth" / "labels.jsonl").exists():
        pytest.skip("needs the development rooms")
    saved = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
    rooms, rng, moved = {}, random.Random(0), 0
    for q in read_jsonl(data / "queries.jsonl"):
        rooms.setdefault(q["room"], []).append(q)
    for room, queries in rooms.items():
        truth = load_truth(data / "truth" / f"{room}.json")
        frames = AsOfStore(read_room(data / "obs" / room)[0]).view(1e18).frames
        known = RoomEvidence(truth, frames).empty

        class Changed(RoomEvidence):
            def _find_empty(self, known=known):  # same pictures, so the same places seen empty
                self.empty = {
                    (o, k): known.get((o, k), []) if k < self.truth.kept[o] else []
                    for o, v in self.truth.objects.items()
                    for k in range(len(v.placements))
                }

        for q in queries:
            past = tuple(f for f in frames if f.t <= q["t"])
            last = {o: f.t for f in past for o in truth.boxes.get(f.frame_id, {}).values()}
            objects, kept = {}, {}
            for name, o in truth.objects.items():
                k = -1 if name not in last else o.at(last[name])
                old = [replace(p, t1=min(p.t1, last.get(name, 0))) for p in o.placements[: k + 1]]
                place = [rng.uniform(-9, 9) for _ in range(3)]
                new = [Placement(last.get(name, -1) + 1e-6, 1e18, place, [place])]
                kept[name], objects[name] = (
                    len(old),
                    replace(o, placements=old + rng.choice([new, []])),
                )
            world = replace(truth, objects=objects)
            world.kept = kept
            e = Changed(world, past).at(q["t"])
            a, b = (
                ref and (e.room.t[ref["frame_id"]], ref["frame_id"], ref["box_id"],
                         truth.boxes[ref["frame_id"]][ref["box_id"]])
                for ref in (q["box_a"], q["box_b"])
            )  # fmt: skip
            x, y = label(e, q["type"], a, b), saved[q["query_id"]]
            assert (x["supported"], x["reason"]) == (y["supported"], y["reason"]), q["query_id"]
            moved += x["truth"] != y["truth"]
    assert moved > 50  # the changes did alter many true answers
