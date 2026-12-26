"""The 3RScan adapter, on tiny hand-made scans. No real data is needed or included."""

import io
import json
import zipfile

import numpy as np
import pytest
from PIL import Image

from psm.eval.evidence import RoomEvidence
from psm.eval.make_queries import cases, draw
from psm.eval.truth import Placement, RoomTruth, TrueObject, load_truth
from psm.io import read_room
from psm.store import AsOfStore
from psm.threerscan import STRIDE, Visit, adapt, column_major, draw_owners, follow, looks

K = np.array([[100.0, 0, 50], [0, 100, 40], [0, 0, 1]])


def shifted(x, y=0.0, z=0.0):
    t = np.eye(4)
    t[:3, 3] = x, y, z
    return t


def visit(clouds, rigid=None, removed=(), kind=5, to_room=None, labels=None, sizes=None):
    names = {
        o: {
            "label": (labels or {}).get(o, "chair"),
            "obb": {"axesLengths": (sizes or {}).get(o, [0.5, 0.5, 0.9])},
        }
        for o in clouds
    }
    kinds = {o: kind for o in clouds}
    base = np.eye(4) if to_room is None else to_room
    return Visit("v", base, clouds, names, kinds, rigid or {}, set(), set(removed))


@pytest.fixture
def cloud():
    return np.random.default_rng(0).uniform(-0.25, 0.25, (300, 3))


# -- drawing ----------------------------------------------------------------------------------


def square(z, half, first):
    corners = np.array([[-half, -half, z], [half, -half, z], [half, half, z], [-half, half, z]])
    return corners, np.array([[0, 1, 2], [0, 2, 3]]) + first


def test_near_object_hides_far_one_and_hidden_part_is_counted():
    a, fa = square(2.0, 0.4, 0)
    b, fb = square(1.0, 0.1, 4)
    owners, depth, alone = draw_owners(
        np.concatenate([a, b]), np.concatenate([fa, fb]), np.repeat([1, 2], 4), K, (80, 100)
    )
    assert owners[40, 50] == 2 and depth[40, 50] == pytest.approx(1.0)
    assert owners[40, 66] == 1 and depth[40, 66] == pytest.approx(2.0)
    assert owners[0, 0] == -1
    assert alone[1] == 41 * 41 and alone[2] == 21 * 21
    assert (owners == 1).sum() == alone[1] - alone[2]


def test_slanted_surface_depth_is_exact():
    corners = np.array([[-2.0, -2, 1], [2, -2, 3], [2, 2, 3], [-2, 2, 1]])  # z = 2 + x / 2
    faces = np.array([[0, 1, 2], [0, 2, 3]])
    _, depth, _ = draw_owners(corners, faces, np.ones(4, int), K, (80, 100))
    v, u = np.nonzero(np.isfinite(depth))
    slope = (u - 50) / 100
    assert len(u) > 4000
    assert np.allclose(depth[v, u], 2 / (1 - slope / 2))


def test_triangles_behind_the_camera_are_not_drawn():
    a, faces = square(-1.0, 0.4, 0)
    owners, _, alone = draw_owners(a, faces, np.ones(4, int), K, (80, 100))
    assert (owners == -1).all() and not alone.any()


# -- what happened to an object ----------------------------------------------------------------


def test_matrices_are_column_major_in_metres():
    t = column_major([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0.5, 2, 3, 1])
    assert t[:3, 3].tolist() == [0.5, 2, 3]
    with pytest.raises(ValueError, match="not rigid"):
        column_major([2, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])


def test_annotated_move_uses_the_annotation_and_alignment(cloud):
    base = shifted(5)
    later = visit({1: cloud + np.array([1, 0, 0])}, {1: shifted(-4)}, to_room=base)
    places, unknown = follow(1, 0, [visit({1: cloud}), later])
    assert [p[:2] for p in places] == [(0, 0), (1, 1)]
    assert np.allclose(places[1][2], cloud + np.array([1, 0, 0])) and len(unknown) == 0


def test_tiny_annotated_motion_is_not_a_move(cloud):
    places, _ = follow(1, 0, [visit({1: cloud}), visit({1: cloud}, {1: shifted(0.03)})])
    assert [p[:2] for p in places] == [(0, 1)]


def test_partial_rescan_of_a_still_object_is_not_a_move(cloud):
    part = cloud[cloud[:, 0] > 0.1] + 0.02
    places, _ = follow(1, 0, [visit({1: cloud}), visit({1: part})])
    assert [p[:2] for p in places] == [(0, 1)]


def test_unannotated_move_is_found_from_the_scan(cloud):
    places, _ = follow(1, 0, [visit({1: cloud}), visit({1: cloud + np.array([2, 0, 0])})])
    assert [p[:2] for p in places] == [(0, 0), (1, 1)]


def test_missing_is_unknown_unless_listed_as_removed(cloud):
    seen, gone = visit({1: cloud}), visit({}, removed=[1])
    places, unknown = follow(1, 0, [seen, visit({}), seen])
    assert [p[:2] for p in places] == [(0, 2)] and unknown.tolist() == [1]
    places, unknown = follow(1, 0, [seen, gone, seen])
    assert [p[:2] for p in places] == [(0, 0), (2, 2)] and unknown.tolist() == []


def test_look_alike_rules(cloud):
    ids = {1: cloud, 2: cloud, 3: cloud, 4: cloud}
    sizes = {1: [0.4, 0.5, 0.6], 2: [0.55, 0.6, 0.85], 3: [1.5, 1.5, 1.5], 4: [3.0, 3.0, 3.0]}
    group = looks([visit(ids, sizes=sizes)], dict.fromkeys(ids, 0), [])
    assert group[1] == group[2] and len({group[1], group[3], group[4]}) == 3
    listed = [[{"instance_source": 3, "instance_target": 4}]]
    group = looks([visit(ids, sizes=sizes)], dict.fromkeys(ids, 0), listed)
    assert group[3] == group[4]


def test_catch_all_class_is_split_by_name(cloud):
    ids = {1: cloud, 2: cloud, 3: cloud}
    labels = {1: "trash can", 2: "heater", 3: "trash can"}
    group = looks([visit(ids, kind=26, labels=labels)], dict.fromkeys(ids, 0), [])
    assert group[1] == group[3] != group[2]


# -- a whole room --------------------------------------------------------------------------------


def write_scan(folder, boxes):
    """A scan of cuboid fronts facing the camera: {object: (label, RIO27, x, z, half)}."""
    folder.mkdir(parents=True)
    points, faces, groups = [], [], []
    n = 12
    for o, (label, rio, x, z, half) in boxes.items():
        gx, gy = np.meshgrid(np.linspace(-half, half, n), np.linspace(-half, half, n))
        first = len(points)
        points += [
            [x + a, b, z, 0, 0, 0, o, 0, 0, 0, rio] for a, b in zip(gx.flat, gy.flat, strict=True)
        ]
        for r in range(n - 1):
            for c in range(n - 1):
                i = first + r * n + c
                faces += [[3, i, i + 1, i + n], [3, i + 1, i + n + 1, i + n]]
        size = [2 * half, 2 * half, 0.1]
        groups.append({"objectId": o, "label": label, "obb": {"axesLengths": size}})
    names = "x y z red green blue objectId globalId NYU40 Eigen13 RIO27".split()
    head = ["ply", "format ascii 1.0", f"element vertex {len(points)}"]
    head += [f"property float {n}" for n in names]
    head += [f"element face {len(faces)}", "property list uchar uint vertex_indices", "end_header"]
    rows = [" ".join(map(str, r)) for r in points + faces]
    path = folder / "labels.instances.annotated.v2.ply"
    path.write_text("\n".join(head + rows) + "\n", newline="\n")
    (folder / "semseg.v2.json").write_text(json.dumps({"segGroups": groups}))
    depth = np.full((80, 100), 3000, ">u2")
    for _, _, x, z, half in sorted(boxes.values(), key=lambda b: -b[3]):
        u0, u1 = (round(50 + 100 * e / z) for e in (x - half, x + half))
        v0, v1 = (round(40 + 100 * e / z) for e in (-half, half))
        depth[max(v0, 0) : v1, max(u0, 0) : max(u1, 0)] = 1000 * z
    picture = io.BytesIO()
    Image.new("RGB", (400, 320), (90, 120, 40)).save(picture, "JPEG")
    eye = " ".join(map(str, np.eye(4).ravel()))
    deep = np.eye(4)
    deep[:3, :3] = K
    wide = deep.copy()
    wide[:2] *= 4
    info = {
        "m_depthShift": 1000,
        "m_calibrationColorIntrinsic": " ".join(map(str, wide.ravel())),
        "m_calibrationDepthIntrinsic": " ".join(map(str, deep.ravel())),
        "m_calibrationColorExtrinsic": eye,
        "m_calibrationDepthExtrinsic": eye,
    }
    with zipfile.ZipFile(folder / "sequence.zip", "w") as z:
        z.writestr("_info.txt", "".join(f"{k} = {v}\n" for k, v in info.items()))
        for i in range(8):
            z.writestr(f"frame-{i:06d}.pose.txt", eye if i != 3 else eye.replace("1.0", "nan"))
            z.writestr(f"frame-{i:06d}.depth.pgm", b"P5\n100 80\n65535\n" + depth.tobytes())
            z.writestr(f"frame-{i:06d}.color.jpg", picture.getvalue())


@pytest.fixture(scope="module")
def tiny_scan(tmp_path_factory):
    """Visit 2: the chair moved right (annotated), the box is removed, the plant not rescanned."""
    root = tmp_path_factory.mktemp("scan")
    wall = ("wall", 1, 0.0, 2.9, 1.0)
    chair, plant = ("chair", 5, -0.5, 2.0, 0.2), ("plant", 19, 0.0, 2.0, 0.2)
    write_scan(root / "raw/a", {1: wall, 2: chair, 3: plant, 4: ("box", 20, 0.5, 2.0, 0.15)})
    write_scan(root / "raw/b", {1: wall, 2: ("chair", 5, 0.5, 2.0, 0.2)})
    eye = np.eye(4).ravel(order="F").tolist()
    motion = shifted(1.0).ravel(order="F").tolist()
    scan = {
        "reference": "b",
        "transform": eye,
        "rigid": [{"instance_reference": 2, "transform": motion}],
        "nonrigid": [],
        "removed": [4],
    }
    (root / "meta.json").write_text(
        json.dumps([{"reference": "a", "ambiguity": [], "scans": [scan]}])
    )
    (root / "rooms.json").write_text(json.dumps({"rooms": [{"room": "a", "visits": ["a", "b"]}]}))
    cfg = {
        "raw": str(root / "raw"),
        "metadata": str(root / "meta.json"),
        "rooms": str(root / "rooms.json"),
        "prefix": "t",
        "seed": 0,
        "color_shrink": 2,
        "min_pixels": 50,
        "min_unoccluded": 0.3,
        "box_jitter": 0.0,
        "miss_rate": 0.0,
    }
    lines = adapt(root / "out", cfg, workers=1)
    return root / "out", lines


def test_adapted_room(tiny_scan):
    out, lines = tiny_scan
    log, _ = read_room(out / "obs/t_00")
    truth = load_truth(out / "truth/t_00.json")
    frames = AsOfStore(log).view(np.inf).frames
    assert len(frames) == 14 and "2 unusable" in lines[0]  # one bad pose per visit
    assert set(truth.objects) == {"o2", "o3", "o4"}  # the wall is not an object
    first, last = frames[0], frames[-1]
    assert (first.visit, last.visit, last.t) == (0, 1, STRIDE + 7)
    assert sorted(truth.boxes[first.frame_id].values()) == ["o2", "o3", "o4"]
    assert list(truth.boxes[last.frame_id].values()) == ["o2"]
    x0, y0, x1, y1 = last.boxes[0].xyxy  # chair front, 0.4 m wide at 2 m, in halved colour pixels
    assert np.allclose([x0, x1], [130, 172], atol=3) and np.allclose([y0, y1], [60, 102], atol=3)
    assert last.images()[0].shape == (160, 200, 3) and last.images()[1][40, 80] == 2.0
    chair, plant, box = (truth.objects[o] for o in ("o2", "o3", "o4"))
    assert np.allclose(chair.center(STRIDE), [0.5, 0, 2], atol=0.02)
    assert plant.uncertain(STRIDE) and not plant.uncertain(0)
    assert box.center(STRIDE) is None and not box.uncertain(STRIDE)


def test_box_ids_do_not_reveal_identity(tiny_scan):
    out, _ = tiny_scan
    text = (out / "obs/t_00/frames.jsonl").read_text()
    assert "o2" not in text and "chair" not in text
    truth = load_truth(out / "truth/t_00.json")
    ids = [b for boxes in truth.boxes.values() for b, o in boxes.items() if o == "o2"]
    assert len(set(ids)) > 10


def test_no_position_question_where_the_data_is_silent(tiny_scan):
    out, _ = tiny_scan
    log, _ = read_room(out / "obs/t_00")
    truth = load_truth(out / "truth/t_00.json")
    room = RoomEvidence(truth, AsOfStore(log).view(np.inf).frames)
    sights = [
        (f.t, f.frame_id, b, o) for f in room.frames for b, o in truth.boxes[f.frame_id].items()
    ]
    times, rng, late = [f.t for f in room.frames], np.random.default_rng(0), 0
    for _ in range(3000):
        q = draw(truth, sights, times, rng)
        if q and q[1] == "left_right" and q[0] >= STRIDE:
            late += 1
            assert "o3" not in (q[2][3], q[3][3])
    assert late > 50
    plant = next(s for s in sights if s[3] == "o3")
    assert "removed" not in cases(truth, room.at(STRIDE + 7.0), plant, None)
    box = next(s for s in sights if s[3] == "o4")
    assert "removed" in cases(truth, room.at(STRIDE + 7.0), box, None)


def test_new_in_scan_counts_as_appeared_only_if_the_spot_was_seen_empty(frame):
    frames = tuple(
        frame(f"v{v}_{i}", STRIDE * v + i, v, [], None) for v in (0, 1) for i in range(3)
    )  # flat depth of 2 m
    near = [[x, y, 1.5] for x in (-0.1, 0, 0.1) for y in (-0.1, 0, 0.1)]
    hidden = [[x, y, 2.5] for x, y, _ in near]
    late = (STRIDE, STRIDE + 2.0)
    objects = {
        "o1": TrueObject("box", "a", [Placement(*late, [0, 0, 1.5], near)]),
        "o2": TrueObject("box", "b", [Placement(*late, [0, 0, 2.5], hidden)]),
    }
    boxes = {f"v1_{i}": {"b1": "o1", "b2": "o2"} for i in range(3)}
    truth = RoomTruth("r", "3rscan", 3.0, 3.0, True, objects, boxes)
    e = RoomEvidence(truth, frames).at(STRIDE + 2.0)
    assert "appeared" in cases(truth, e, (STRIDE, "v1_0", "b1", "o1"), None)
    assert "appeared" not in cases(truth, e, (STRIDE, "v1_0", "b2", "o2"), None)
