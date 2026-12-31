"""Reading single moments out of a robot recording, and turning them into a room."""

import json
import struct
import sys
import threading
import zipfile
import zlib
from collections import Counter
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml
from PIL import Image
from scipy.spatial.transform import Rotation

sys.path.insert(0, "robot")
import bag
import convert
import decide
import detected
import fetch
import labels
import matching
import midstream
import records
import replay
import show
import table
import video

from psm.cli import read_config, settings_of
from psm.eval.truth import Placement, RoomTruth, TrueObject, load_truth
from psm.io import read_room
from psm.memory.system import Memory
from psm.perception import Perceiver
from psm.schema import BoxRef, Question
from psm.store import AsOfStore

WIDE, HIGH = 320, 240


def picture(rng, k):
    """A soft pattern with sensor noise, so that it is packed about as well as a real picture."""
    x, y = np.meshgrid(np.arange(WIDE), np.arange(HIGH))
    soft = 120 + 60 * np.sin(x / 40 + k / 5) + 40 * np.cos(y / 30)
    color = np.stack([soft + 20 * i for i in range(3)], axis=2) + rng.normal(0, 3, (HIGH, WIDE, 3))
    depth = 1500 + 2 * x + y + 10 * k + rng.normal(0, 2, (HIGH, WIDE))
    return np.clip(color, 0, 255).astype(np.uint8), depth.astype(np.uint16)


# -- a small recording in the ROS bag format ----------------------------------------------------


def field(**values):
    out = b"".join(
        struct.pack("<I", len(k) + 1 + len(v)) + k.encode() + b"=" + v for k, v in values.items()
    )
    return struct.pack("<I", len(out)) + out


def record(data, **header):
    return field(**header) + struct.pack("<I", len(data)) + data


def clock(t):
    return struct.pack("<II", int(t), round((t % 1) * 1e9))


def text(s):
    return struct.pack("<I", len(s)) + s.encode()


def message_header(t, frame):
    return struct.pack("<I", 0) + clock(t) + text(frame)


def image_message(t, pixels):
    code, wide = ("rgb8", 3 * WIDE) if pixels.ndim == 3 else ("16UC1", 2 * WIDE)
    data = pixels.tobytes()
    return (
        message_header(t, "camera")
        + struct.pack("<II", HIGH, WIDE)
        + text(code)
        + b"\0"
        + struct.pack("<II", wide, len(data))
        + data
    )


def camera_message(t):
    k = [300.0, 0, WIDE / 2, 0, 300.0, HIGH / 2, 0, 0, 1]
    return (
        message_header(t, convert.CAMERA)
        + struct.pack("<II", HIGH, WIDE)
        + text("plumb_bob")
        + struct.pack("<I5d", 5, *[0.0] * 5)
        + struct.pack("<9d", *k)
    )


def pose_message(t, parent, child, x):
    return (
        struct.pack("<I", 1)
        + message_header(t, parent)
        + text(child)
        + struct.pack("<7d", x, 0, 0, 0, 0, 0, 1)
    )


TOPICS = {
    0: "/camera_info", 1: "/tf_static", 2: "/tf",
    3: "/rgb/image_raw", 4: "/depth_registered/image_raw",
}  # fmt: skip


def make_bag(blocks):
    """The same layout as the real files: blocks, then the list of topics and blocks. As there, a
    few blocks hold one picture only, and those are packed less or more well than the others."""
    rng = np.random.default_rng(0)
    out = bytearray(b"#ROSBAG V2.0\n")
    size = 4096 + 8
    out += b" " * size  # the first record is written last: it names the place of the list
    chunks, pictures = [], []
    for k in range(blocks):
        t = 100.0 + k / 30
        color, depth = picture(rng, k)
        pictures.append((color, depth))
        shown = {23: [3], 24: [3], 25: [4], 26: [4]}.get(k, [3, 4])
        rows = [
            (2, t, pose_message(t, "map", "odom", 0.1 * k)),
            *[(4, t + 0.01, image_message(t, depth))] * (4 in shown),
        ]
        if k == 0:
            still = pose_message(t, "odom", convert.CAMERA, 0)
            rows = [(0, t, camera_message(t)), (1, t, still), *rows]
        rows += [(3, t + 0.02, image_message(t + 0.005, color))] * (3 in shown)
        body, known = b"", set()
        for c, when, data in rows:
            if k == 0 or (k == 1 and c not in known):
                body += record(
                    field(topic=b"x")[4:],
                    conn=struct.pack("<I", c),
                    op=b"\x07",
                    topic=TOPICS[c].encode(),
                )
                known.add(c)
            body += record(data, conn=struct.pack("<I", c), op=b"\x02", time=clock(when))
        chunks.append((len(out), rows[0][1], rows[-1][1], [c for c, _, _ in rows]))
        out += record(body, compression=b"none", op=b"\x05", size=struct.pack("<I", len(body)))
        out += record(
            b"\0" * 12,
            conn=struct.pack("<I", 2),
            count=struct.pack("<I", 1),
            op=b"\x04",
            ver=struct.pack("<I", 1),
        )
    end = len(out)
    for c, name in TOPICS.items():
        out += record(
            field(topic=b"x")[4:], conn=struct.pack("<I", c), op=b"\x07", topic=name.encode()
        )
    for place, a, b, conns in chunks:
        counts = b"".join(struct.pack("<II", c, conns.count(c)) for c in sorted(set(conns)))
        out += record(
            counts,
            chunk_pos=struct.pack("<Q", place),
            count=struct.pack("<I", len(set(conns))),
            end_time=clock(b),
            op=b"\x06",
            start_time=clock(a),
            ver=struct.pack("<I", 1),
        )
    head = field(
        chunk_count=struct.pack("<I", blocks),
        conn_count=struct.pack("<I", len(TOPICS)),
        index_pos=struct.pack("<Q", end),
        op=b"\x03",
    )
    first = head + struct.pack("<I", size - len(head) - 4)
    out[13 : 13 + len(first)] = first
    return bytes(out), pictures


class Local:
    """Stands in for the server."""

    def __init__(self, path):
        self.data, self.asked = path.read_bytes(), 0

    def part(self, at, count):
        self.asked += count
        return self.data[at : at + count]


@pytest.fixture(scope="module")
def recording(tmp_path_factory):
    folder = tmp_path_factory.mktemp("bag")
    data, pictures = make_bag(40)
    with zipfile.ZipFile(folder / "a.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("GH/scene2.bag", data)
    remote = Local(folder / "a.zip")
    with zipfile.ZipFile(folder / "a.zip") as z:
        return fetch.Recording(remote, z.getinfo("GH/scene2.bag")), remote, pictures, len(data)


def test_what_is_read_from_the_middle_is_certain_and_right(recording):
    r, remote, _, _ = recording
    packed = remote.data[r.begin : r.begin + r.packed]
    whole = np.frombuffer(zlib.decompress(packed, -15), np.uint8)
    for at in np.linspace(100_000, len(packed) - 900_000, 7).astype(int):
        piece = packed[at : at + 800_000]
        out, known, places = midstream.decode(piece, midstream.find(piece))
        assert not known[:32768].all(), "the first bytes may copy from what is not known"
        assert known[-len(out) // 3 :].all(), "after a while nothing depends on it any more"
        tail = out[-5000:].tobytes()
        origin = whole.tobytes().rfind(tail) + 5000 - len(out)
        same = whole[origin : origin + len(out)] == out
        assert same[known].all() and not same.all()
        assert len(places) and places[-1][1] <= len(out)


def test_single_moments_are_fetched_with_little_traffic(recording, tmp_path):
    r, remote, pictures, _ = recording
    about = json.loads(json.dumps(r.open()))
    assert len(about["chunks"]) == 40 and about["camera"]["size"] == [WIDE, HIGH]
    reader = fetch.Reader(r, about)
    todo = fetch.wanted(reader.chunks, reader.topics, 3.0)
    assert todo == [0, 10, 20, 30]  # 30 pictures a second, three wanted
    remote.asked = 0
    for k in todo:
        row = fetch.save(reader, k, tmp_path)
        assert np.array_equal(np.asarray(Image.open(tmp_path / row["depth"])), pictures[k][1])
        color = np.asarray(Image.open(tmp_path / row["color"])).astype(int)
        assert abs(color - pictures[k][0]).mean() < 3  # stored as JPEG
        assert row["t_depth"] == pytest.approx(100 + k / 30, abs=1e-6)
        assert any(p[2] == "odom" and p[3][0] == pytest.approx(0.1 * k) for p in row["poses"])
    assert remote.asked < 0.7 * r.packed


@pytest.mark.parametrize("order", [(12, 24, 35), (35, 28, 21, 3), (24, 30, 2), (39, 0, 26, 23)])
def test_any_block_is_found_from_any_other(recording, order):
    r, remote, pictures, _ = recording
    reader = fetch.Reader(r, json.loads(json.dumps(r.open())))
    for k in order:
        remote.asked = 0
        out, begin, end = reader.block(k)
        shown = [
            bag.image(d)
            for t, d in fetch.messages(out, begin, end, dict(reader.topics))
            if t.endswith("image_raw")
        ]
        assert shown and all(100 + k / 30 - 1e-6 <= t <= 100 + k / 30 + 0.006 for t, _ in shown)
        for _, p in shown:
            assert np.array_equal(p, pictures[k][0 if p.ndim == 3 else 1])
        assert remote.asked < 5 * 200_000 + 170_000, "it needs a few tries at most"


def test_traffic_stops_at_the_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "LIMIT", 1000)
    remote = fetch.Remote.__new__(fetch.Remote)
    remote.total, remote.size, remote.url = 900, 10**6, "https://nowhere.test/x"
    with pytest.raises(fetch.TrafficLimit):
        remote.part(0, 200)


# -- from moments to a room ---------------------------------------------------------------------

K = np.array([[300.0, 0, 160], [0, 300, 120], [0, 0, 1]])
GRID = np.stack(np.meshgrid(np.linspace(-1, 1, 161), np.linspace(-1, 1, 161)), -1).reshape(-1, 2)


def side(center, right, down, half):
    """Points and normals of a flat piece of surface with these half sides."""
    right, down = np.array(right, float), np.array(down, float)
    points = center + GRID[:, :1] * half[0] * right + GRID[:, 1:] * half[1] * down
    return points, np.tile(np.cross(down, right), (len(points), 1))


def box_at(x):
    """The sides that can be in view of a box 20 cm wide, 30 cm high and 8 cm deep, 1 m away.
    Seen from the front only, nothing would tell how far to the left or right it is."""
    return [
        side([x, 0.25, 1.0], [1, 0, 0], [0, 1, 0], (0.10, 0.15)),
        side([x, 0.10, 1.04], [1, 0, 0], [0, 0, -1], (0.10, 0.04)),
        side([x - 0.1, 0.25, 1.04], [0, 0, -1], [0, 1, 0], (0.04, 0.15)),
        side([x + 0.1, 0.25, 1.04], [0, 0, 1], [0, 1, 0], (0.04, 0.15)),
    ]


ROOM = [
    side([0.2, 0, 1.6], [1, 0, 0], [0, 1, 0], (1.6, 1.2)),
    side([0.2, 0.4, 1.0], [1, 0, 0], [0, 0, -1], (1.6, 0.6)),
]


def seen(parts, pose, hide):
    """What a depth camera measures, in mm: the nearest surface along the ray of every pixel."""
    v, u = np.mgrid[0:240, 0:320]
    rays = np.stack([(u - 160) / 300, (v - 120) / 300, np.ones(u.shape)], -1) @ pose[:3, :3].T
    depth = np.full(u.shape, np.inf)
    for points, normals in parts:
        middle, n, corner = points.mean(0), normals[0], points[-1]
        z = (n @ (middle - pose[:3, 3])) / np.where(abs(rays @ n) < 1e-9, 1e-9, rays @ n)
        at = pose[:3, 3] + rays * z[..., None]
        inside = (abs(at - middle) <= abs(corner - middle) + 1e-6).all(-1) & (z > 0.2)
        depth = np.where(inside, np.minimum(depth, z), depth)
    if hide:
        depth[:] = 0.4
    return np.where(np.isfinite(depth), 1000 * depth, 0).round().astype(np.uint16)


def write_scene(root, scene, x, start, hidden=(), drift=0.0, name="tin"):
    """Six pictures by a camera that moves to the right and looks down a little. With a drift the
    robot is wrong about its position, more and more, by up to `drift` degrees and centimetres."""
    raw, labels = root / "raw/kitchen" / scene, root / "labels/Kitchen" / scene / "0"
    labels.mkdir(parents=True)
    (raw / "color").mkdir(parents=True)
    (raw / "depth").mkdir()
    thing, parts = box_at(x), [*box_at(x), *ROOM]
    table = np.zeros((3 + sum(len(p) for p, _ in parts), 8), "<f4")
    table[:3] = np.nan  # as in the real files
    table[3:, :3] = np.concatenate([p for p, _ in parts])
    table[3:, 4:7] = np.concatenate([n for _, n in parts])
    names = "x y z rgb normal_x normal_y normal_z curvature"
    head = f"# .PCD\nFIELDS {names}\nSIZE{' 4' * 8}\nTYPE{' F' * 8}\nCOUNT{' 1' * 8}\n"
    head += f"POINTS {len(table)}\nDATA binary\n"
    (labels / "surface.pcd").write_bytes(head.encode() + table.tobytes())
    mine = " ".join(str(i) for i in range(2, 3 + sum(len(p) for p, _ in thing)))
    (labels / "objects.txt").write_text(f"{name} {mine} false\n\n")
    rows = []
    for i in range(6):
        t = start + i / 3
        off = drift * i / 5
        true = np.eye(4)
        true[:3, :3] = Rotation.from_euler("x", -10, degrees=True).as_matrix()
        true[0, 3] = 0.02 * i
        Image.fromarray(seen(parts, true, i in hidden)).save(raw / f"depth/{i}.png")
        Image.fromarray(np.full((240, 320, 3), 90, np.uint8)).save(raw / f"color/{i}.jpg")
        turn = Rotation.from_euler("y", off, degrees=True) * Rotation.from_matrix(true[:3, :3])
        said = [0.02 * i + 0.0012 + off / 100, 0, off / 100, *turn.as_quat().tolist()]
        row = {"block": i, "color": f"color/{i}.jpg", "depth": f"depth/{i}.png"}
        poses = [[t + 0.02, "map", "odom", said]]
        rows.append({**row, "t_color": t, "t_depth": t, "poses": poses})
    (raw / "frames.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    fixed = [[0, "odom", convert.CAMERA, [0, 0, 0, 0, 0, 0, 1]]]
    about = {"camera": {"k": K.ravel().tolist()}, "fixed": fixed}
    (raw / "recording.json").write_text(json.dumps(about))


def test_a_room_with_a_thing_that_was_moved(tmp_path, monkeypatch):
    for name, value in (("RAW", tmp_path / "raw"), ("LABELS", tmp_path / "labels")):
        monkeypatch.setattr(convert, name, value)
    for name, value in (("MISS_RATE", 0.0), ("JITTER", 0.0), ("WORKERS", 1)):
        monkeypatch.setattr(convert, name, value)
    write_scene(tmp_path, "scene2", -0.4, 1000.0)
    write_scene(tmp_path, "scene3", -0.4, 1100.0, drift=3.0)
    write_scene(tmp_path, "scene4", 0.3, 1200.0, hidden=(2,))
    line = convert.convert("kitchen", tmp_path / "rooms", ["scene2", "scene3", "scene4"])
    assert "18 frames in 3 visits, 1 objects, 17 boxes" in line, line  # hidden once
    log, manifest = read_room(tmp_path / "rooms/obs/robot_kitchen")
    frames = log._frames
    assert "CC BY 4.0" in manifest["source"]
    times = [0, 1 / 3, 2 / 3, 1, 4 / 3, 5 / 3, 100]
    assert [f.t for f in frames[:7]] == pytest.approx(times, abs=1e-3)
    # between two pose samples the camera is where it should be at that moment
    assert frames[3].world_from_camera[0, 3] == pytest.approx(0.06, abs=0.001)
    # a robot that is wrong about its position stays wrong: nobody corrects it for the systems
    assert frames[11].world_from_camera[0, 3] == pytest.approx(0.1 + 0.03, abs=0.002)
    truth = json.loads((tmp_path / "rooms/truth/robot_kitchen.json").read_text())
    stays = truth["objects"]["tin"]["placements"]
    assert [(p["t0"], round(p["center"][0], 2)) for p in stays] == [(0, -0.4), (200, 0.3)]
    assert stays[0]["t1"] == pytest.approx(100 + 5 / 3, abs=1e-3)  # it had not moved in visit 2
    # and yet the boxes lie on the thing, where the drift alone would make 25 pixels
    # (steep sides and the outermost 1% are cut off)
    corners = np.array([[x, y, z] for x in (-0.1, 0.1) for y in (0.1, 0.4) for z in (1.0, 1.08)])
    turn = Rotation.from_euler("x", -10, degrees=True).as_matrix()
    for i, f in enumerate(frames):
        for b in f.boxes:
            shift = np.array([(0.3 if f.visit == 2 else -0.4) - 0.02 * (i % 6), 0, 0])
            c = (corners + shift) @ turn
            u, v = (300 * c[:, j] / c[:, 2] + (160, 120)[j] for j in (0, 1))
            right = (max(u.min(), 0), v.min(), min(u.max(), 320), min(v.max(), 240))
            assert b.xyxy == pytest.approx(right, abs=6), (f.frame_id, right)
            assert truth["boxes"][f.frame_id][b.box_id] == "tin"
    assert frames[14].boxes == ()
    # what a system may read names nobody: not the thing, and every picture has new box names
    assert "tin" not in (tmp_path / "rooms/obs/robot_kitchen/frames.jsonl").read_text()
    names = [b.box_id for f in frames for b in f.boxes]
    assert len(set(names)) >= len(names) - 1 == 16


def test_one_cup_with_two_names_is_one_thing(tmp_path, monkeypatch):
    """Two visits to the living area call the cups h, i, j by other letters (D52, rule 21)."""
    monkeypatch.setattr(convert, "LABELS", tmp_path / "labels")
    write_scene(tmp_path, "scene2", -0.4, 1000.0, name="065-i_cups")
    write_scene(tmp_path, "scene3", 0.3, 1100.0, name="065-c_cups")
    folder = tmp_path / "labels" / "Kitchen"
    for scene, name in (("scene2", "065-i_cups"), ("scene3", "065-c_cups")):
        assert convert.called(folder / scene) == {name}
        assert [list(things) for things, _ in convert.objects(folder / scene)] == [["065-i_cups"]]
    # both names in one visit would be two cups after all
    write_scene(tmp_path, "scene2/more", 0.3, 0.0, name="065-c_cups")
    (folder / "scene2/more/0").rename(folder / "scene2/1")
    (folder / "scene2/more").rmdir()
    with pytest.raises(ValueError, match="both names of one cup"):
        convert.objects(folder / "scene2")


def test_a_room_with_the_boxes_of_a_detector(tmp_path, monkeypatch, capsys):
    """An asked box stays. Other boxes come from the detector, and only the scorer learns which of
    them lie on a labelled thing."""
    for name, value in (("RAW", tmp_path / "raw"), ("LABELS", tmp_path / "labels")):
        monkeypatch.setattr(convert, name, value)
    monkeypatch.setattr(convert, "WORKERS", 1)
    write_scene(tmp_path, "scene2", -0.4, 1000.0)
    write_scene(tmp_path, "scene3", 0.3, 1100.0)
    rooms, out = tmp_path / "rooms", tmp_path / "detected"
    convert.convert("kitchen", rooms, ["scene2", "scene3"])
    exact = json.loads((rooms / "exact/robot_kitchen.json").read_text())
    assert len(exact) == 12 and exact["robot_kitchen_v1_0003"]["picture"].endswith(
        "raw/kitchen/scene3/color/3.jpg"
    )
    before = read_room(rooms / "obs/robot_kitchen")[0]._frames
    first = next(f for f in before if f.boxes)
    asked = BoxRef(first.frame_id, first.boxes[0].box_id)
    line = {"query_id": "q1", "tier": "robot", "room": "robot_kitchen", "t": before[-1].t}
    line |= {"type": "last_seen", "box_a": {"frame_id": asked.frame_id, "box_id": asked.box_id}}
    line |= {"box_b": None, "case_tags": []}
    (rooms / "queries.jsonl").write_text(json.dumps(line) + "\n")
    found = []
    for i, e in enumerate(exact.values()):
        x0, y0, x1, y1 = e["boxes"]["tin"]
        boxes = [[x0 + 2, y0 + 2, x1 + 2, y1 + 2, 0.5, 1], [5, 5, 60, 40, 0.3, 2]]
        found.append({"frame_id": e["picture"], "boxes": boxes[i == 9 :]})  # missed once
    file = tmp_path / "boxes.jsonl"
    file.write_text("".join(json.dumps(x) + "\n" for x in found))
    facts = detected.build(rooms, file, out)["robot_kitchen"]
    assert (facts["frames"], facts["boxes"], facts["on_a_labelled_thing"]) == (12, 23, 11)
    after = read_room(out / "obs/robot_kitchen")[0]._frames
    truth = load_truth(out / "truth/robot_kitchen.json")
    for i, (old, new) in enumerate(zip(before, after, strict=True)):
        assert (old.t, old.visit) == (new.t, new.visit)
        assert np.array_equal(old.world_from_camera, new.world_from_camera)
        mine = [b for b in new.boxes if truth.boxes[new.frame_id].get(b.box_id) == "tin"]
        assert len(new.boxes) == 1 + (i != 9) and len(mine) == (i != 9)
        if new.frame_id == asked.frame_id:
            assert (mine[0].box_id, mine[0].xyxy) == (asked.box_id, old.boxes[0].xyxy)
        elif mine:
            assert mine[0].xyxy[0] == pytest.approx(found[i]["boxes"][0][0])
    label = json.loads((out / "truth/labels.jsonl").read_text())
    assert label["query_id"] == "q1"
    # the finer label rule leaves the question and its true answer as they are
    (rooms / "truth/labels.jsonl").write_text(json.dumps(label) + "\n")
    steps = labels.main(rooms)["robot_kitchen"]
    assert sum(steps.values()) == 1 and (rooms / "truth/labels_10cm.jsonl").exists()


def test_an_empty_place_on_a_counter_is_noticed_by_the_labels():
    """A thing stood 1 m away, 5 cm in front of what is behind it, and was moved at t = 5."""
    grid = np.stack(np.meshgrid(np.linspace(-0.1, 0.1, 12), np.linspace(-0.1, 0.1, 12)), -1)
    old = np.column_stack([grid.reshape(-1, 2), np.full(144, 1.0)])
    stays = [
        Placement(0, 5, [0, 0, 1], old.tolist()),
        Placement(6, 9, [3, 0, 1], (old + np.array([3, 0, 0])).tolist()),
    ]
    truth = RoomTruth("r", "robot", 1.0, 1.0, False, {"tin": TrueObject("tin", "tin", stays)}, {})
    wrong = np.eye(4)
    wrong[0, 3] = 3.0  # where the robot believes it is; the fitted camera counts
    exact = {"f": {"pose": np.eye(4).tolist()}}

    def empty(t, distance):
        depth = np.full((HIGH, WIDE), distance, np.float32)
        frame = SimpleNamespace(frame_id="f", t=t, world_from_camera=wrong, k_depth=K, visit=0)
        frame.images = lambda: (None, depth)
        return labels.evidence_of(truth, (frame,), exact).empty[("tin", 0)] == [t]

    assert empty(7, 1.05) and empty(7, 0.99)  # gone: the counter, or another thing, is in view
    assert not empty(7, 0.7) and not empty(7, 0.0)  # hidden; no reading
    assert not empty(3, 1.05)  # it is still there, whatever the depth says


@pytest.mark.parametrize("name", ["synthetic", "3rscan"])
def test_nothing_is_set_anew_for_the_robot(name):
    robot = yaml.safe_load(Path(f"robot/{name}_set.yaml").read_text())
    frozen = yaml.safe_load(Path(f"configs/{name}_heldout.yaml").read_text())
    assert set(robot) == set(frozen)
    assert {k for k in frozen if robot[k] != frozen[k]} == {"data", "queries"}
    assert robot["queries"] == {"seed": 1, "per_type_per_room": 40}


def test_the_first_request_waits_as_long_as_the_server_says(tmp_path, monkeypatch, capsys):
    asked = []

    class Server(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.headers["Range"])
            self.send_response(429 if len(asked) == 1 else 206)
            self.send_header("Retry-After", "1")
            self.send_header("Content-Range", "bytes 0-0/12345")
            self.send_header("Content-Length", "1")
            self.end_headers()
            self.wfile.write(b"x")

        def log_message(self, *_):
            pass

    monkeypatch.setattr(fetch, "TRAFFIC", tmp_path / "traffic.txt")
    monkeypatch.setattr(fetch, "PACE", 0.01)
    server = HTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        remote = fetch.Remote(f"http://127.0.0.1:{server.server_port}/recording.zip")
    finally:
        server.shutdown()
    assert remote.size == 12345 and asked == ["bytes=0-0"] * 2
    assert "waiting 1 s" in capsys.readouterr().out


def test_the_counts_come_from_the_saved_answers(tmp_path, capsys):
    """On the small synthetic clip, whose table is part of the repository."""
    small = Path("data_small")
    for file in (small / "expected").glob("predictions_*.jsonl"):
        (tmp_path / file.name).write_bytes(file.read_bytes())
    scoring = yaml.safe_load((small / "config.yaml").read_text())["scoring"]
    (tmp_path / "run.json").write_text(json.dumps({"config": {"scoring": scoring}}))
    table.main(small, tmp_path)
    expected = (small / "expected/table.md").read_text().splitlines()
    head = next(x for x in expected if x.startswith("| System")).split(" | ")
    row = dict(
        zip(head, next(x for x in expected if x.startswith("| ours")).split(" | "), strict=True)
    )
    found = json.loads((tmp_path / "counts.json").read_text())
    parts = [systems["ours"] for systems in found.values()]
    total = {k: sum(c[k] for c in parts) for k in parts[0] if k[:3] not in ("by_", "at_")}
    assert total["questions"] == int(row["Queries"]) == total["settled"] + total["unsettled"]
    assert f"{100 * total['answered'] / total['questions']:.1f}%" == row["Answered"]
    share = total["answered_right"] / total["answered"]
    assert f"{100 * share:.1f}%" == row["Accuracy of answers"]
    assert f"{100 * parts[0]['at_80']:.1f}%" == row["Accuracy at 80% coverage"]  # one room
    assert sum(a for c in parts for a, _ in c["by_kind"].values()) == total["right"]
    asked = [json.loads(x) for x in (small / "queries.jsonl").read_text().splitlines()]
    tags = [set(q["case_tags"]) for q in asked]
    cases = {k: sum(c["by_case"][k][1] for c in parts) for k in table.CASES}
    assert cases["moved"] == sum("moved" in t for t in tags) > 0
    assert cases["none"] == sum(not t & {"moved", "removed", "appeared"} for t in tags) > 0
    assert "Ours, one explanation" in capsys.readouterr().out
    # and once more from the committed records alone; one wrong number is noticed
    records.export(small / "config.yaml", small, tmp_path)
    table.main("check", tmp_path)
    assert "written again, equal" in capsys.readouterr().out
    text = (tmp_path / "counts.md").read_text(encoding="utf-8")
    (tmp_path / "counts.md").write_text(text.replace(" of ", " of 1"), encoding="utf-8")
    with pytest.raises(SystemExit, match="says something else"):
        table.main("check", tmp_path)


def test_the_clip_shows_what_the_method_answers():
    """Every moment shown is the answer of a fresh memory that has seen the pictures up to then."""
    small = Path("data_small")
    config = read_config(small / "config.yaml")
    room = sorted(p.name for p in (small / "obs").iterdir())[0]
    truth = load_truth(small / "truth" / f"{room}.json")
    seen = Counter(o for boxes in truth.boxes.values() for o in boxes.values())
    told = show.story(config, small, room, seen.most_common(1)[0][0])
    steps, store = told["steps"], AsOfStore(read_room(small / "obs" / room)[0])
    assert len(steps) > 20 and {s["visit"] for s in steps} > {steps[0]["visit"]}
    for s in steps[:: len(steps) // 5]:
        view = store.view(s["t"])
        question = Question("q", room, s["t"], "last_seen", BoxRef(*told["first"]))
        fresh = Memory(settings_of(config).of("ours"), Perceiver())
        answer = fresh.answer(view, question)
        assert (answer.value != "unknown", answer.confidence) == (s["says"], s["confidence"])
        assert answer.guess["frame_id"] == s["seen"][0]
        assert s["path"][-1][1:] == pytest.approx(s["at"][:2], abs=1e-3)  # it ends at the answer
        assert s["seen"][1] <= s["t"] and s["view"][0] in {f.frame_id for f in view.frames}
        assert len({n for n, *_ in s["others"]}) == len(s["others"])  # every object once


def test_the_picture_of_the_input_shows_the_boxes_of_the_data(tmp_path, monkeypatch):
    drawn = []
    monkeypatch.setattr(show, "camera", lambda page, picture, boxes, *_: drawn.append(boxes))
    show.given("syn_dev_00", Path("data_small"), tmp_path / "x")
    assert Image.open(tmp_path / "x_given.jpg").width > 1000
    frames = read_room(Path("data_small/obs/syn_dev_00"))[0]._frames
    for visit, boxes in enumerate(drawn):
        mine = [[[*b.xyxy, 0] for b in f.boxes] for f in frames if f.visit == visit]
        assert boxes in mine and len(boxes) == max(map(len, mine))
    assert len(drawn) == len({f.visit for f in frames})


def test_every_thing_is_shown_once_per_visit(tmp_path, monkeypatch):
    """The sheet has one place for every thing in every visit: a picture, or why there is none."""
    small, room = Path("data_small"), "syn_dev_00"
    truth, said, pasted = load_truth(small / f"truth/{room}.json"), [], []
    write, paste = show.Page.text, show.Page.paste
    monkeypatch.setattr(
        show.Page, "text", lambda self, x, y, w, *a: (said.append(w), write(self, x, y, w, *a))
    )
    monkeypatch.setattr(show.Page, "paste", lambda *a: (pasted.append(a[1]), paste(*a)))
    show.things(room, small, tmp_path / "x")
    frames = AsOfStore(read_room(small / "obs" / room)[0]).view(float("inf")).frames
    boxed = {(o, f.visit) for f in frames for o in truth.boxes[f.frame_id].values()}
    begin = [min(f.t for f in frames if f.visit == v) for v in (0, 1)]
    things = {o for o, _ in boxed}
    empty = [truth.objects[o].at(t) is None for o in things for v, t in enumerate(begin)
             if (o, v) not in boxed]  # fmt: skip
    assert len(pasted) == len(boxed) and len(boxed) > len(things) > 5
    assert said.count("not there") == sum(empty)
    assert said.count("no box") == len(empty) - sum(empty)
    assert (tmp_path / "x_things.jpg").stat().st_size > 10_000


def test_the_visits_are_shown_side_by_side():
    frames = AsOfStore(read_room(Path("data_small/obs/syn_dev_00"))[0]).view(float("inf")).frames
    visits = [[f for f in frames if f.visit == v] for v in sorted({f.visit for f in frames})]
    whole, last = show.abreast(visits, 0.5), [own[-1] for own in visits]
    assert whole.size == (show.W, show.H)
    for k, f in enumerate(last):  # the picture of the last moment is where it belongs
        x, y = 24 + k * 414, 70
        mine = np.asarray(show.abreast(visits, 1.0).crop((x, y, x + 404, y + 303)), float)
        small = Image.fromarray(f.images()[0]).resize((404, 303))
        assert np.median(np.abs(mine - np.asarray(small, float))) < 6


def test_a_decision_is_shown_with_earlier_places_only():
    small = Path("data_small")
    config, room = read_config(small / "config.yaml"), "syn_dev_00"
    truth = load_truth(small / "truth" / f"{room}.json")
    frames = AsOfStore(read_room(small / "obs" / room)[0]).view(float("inf")).frames
    visits = {f.frame_id: f.visit for f in frames}
    seen = {}
    for name, boxes in truth.boxes.items():
        for thing in boxes.values():
            seen.setdefault(thing, set()).add(visits[name])
    again = sorted(thing for thing, v in seen.items() if len(v) == 2)
    assert len(again) > 2
    for thing in again:
        (found,) = decide.decisions(config, small, room, thing)["decisions"]
        assert found["visit"] == 1 and visits[found["view"][0]] == 1
        names = [c["name"] for c in found["candidates"]]
        assert "A" in names and len(set(names)) == len(names)
        for c in found["candidates"]:
            assert c["visit"] == visits[c["view"][0]] == 0  # compared with what was there before
            assert sum(c["parts"].values()) == pytest.approx(c["odds"], abs=0.04)
            assert 0 <= c["share"] <= 1 - found["new"] + 1e-3


def test_the_sheet_shows_the_place_by_which_a_thing_is_recognised():
    """A thing can have had several places before, and the last of them need not be the link."""
    clip, thing = Path("data_robot"), "005_tomato_soup_can"
    config = read_config(clip / "config.yaml")
    found = decide.decisions(config, clip, "robot_kitchen", thing)["decisions"]
    best = next(d for d in found if d["visit"] == 3)["candidates"][0]
    assert best["visit"] == 0 and best["share"] > 0.9  # its place in the next visit: 0.34
    for d in found:
        assert sum(c["share"] for c in d["candidates"]) + d["new"] >= 1 - 1e-3


def test_a_clip_cut_from_a_recording_can_be_replayed(tmp_path, capsys):
    small, clip = Path("data_small"), tmp_path / "clip"
    config = read_config(small / "config.yaml")
    config["queries"] = {"seed": 1, "per_type_per_room": 4}
    replay.cut(config, small, "syn_dev_00", clip, 8)
    rows = (clip / "obs/syn_dev_00/frames.jsonl").read_text().splitlines()
    assert 12 <= len(rows) <= 16
    picture = Image.open(next((clip / "obs/syn_dev_00/color").iterdir()))
    assert picture.size == (80, 60)
    replay.check(clip)
    assert "are equal" in capsys.readouterr().out
    saved = clip / "expected/predictions_ours.jsonl"
    saved.write_text(saved.read_text().replace('"confidence":0.', '"confidence":1.', 1))
    with pytest.raises(SystemExit, match="predictions_ours"):
        replay.check(clip)


def test_a_clip_is_an_ordinary_mp4_file():
    pieces = [(True, b"first"), (False, b"xy"), (False, b"z")]
    data = video.pack(pieces, b"SETUP", (1280, 800), fps=10)
    found, at = {}, 0
    while at < len(data):
        size, name = struct.unpack_from(">I4s", data, at)
        found[name], at = data[at + 8 : at + size], at + size
    assert list(found) == [b"ftyp", b"moov", b"mdat"] and at == len(data)
    moov = found[b"moov"]
    start = struct.unpack_from(">I", moov, moov.index(b"stco") + 12)[0]
    assert data[start : start + 8] == b"firstxyz"  # where the list says that the pictures begin
    assert struct.unpack_from(">4I", moov, moov.index(b"stsz") + 8) == (0, 3, 5, 2)
    units, length = struct.unpack_from(">II", moov, moov.index(b"mvhd") + 16)
    assert length / units == pytest.approx(0.3)  # three pictures, ten a second


def test_times_are_read_as_ros_writes_them():
    assert bag.seconds(clock(1567960522.604321)) == pytest.approx(1567960522.604321, abs=1e-6)


def test_the_drawn_matching_space_has_the_distances_of_the_method():
    book, owner, _ = matching.places(Path("data_robot"), "robot_kitchen")
    stays = book.stays
    assert len(owner) == len(stays) > 10
    points = np.array([np.sqrt(s.color / s.color.sum()) for s in stays])
    linker = matching.linker_of("data_robot/config.yaml")
    for i, j in ((0, 1), (0, 5), (3, 9)):
        drawn = np.linalg.norm(points[i] - points[j]) / np.sqrt(2)
        assert drawn == pytest.approx(linker.compare(stays[i], stays[j])["color"], abs=1e-6)
    flat, kept = matching.plane(points)
    assert flat.shape == (len(stays), 2) and 0.3 < kept <= 1
    free = matching.apart(200 * flat, 20)
    gap = np.abs(free[:, None] - free[None]).max(axis=2) + 99 * np.eye(len(free))
    assert gap.min() > 18  # nothing hides anything else
