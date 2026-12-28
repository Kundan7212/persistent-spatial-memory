import json

import numpy as np
import pytest

from psm.cli import main
from psm.eval.report import write_report
from psm.eval.truth import load_truth
from psm.io import folder_hash, read_jsonl, read_room
from psm.runner import SYSTEMS
from psm.synthetic.generate import generate
from psm.synthetic.render import camera_pose, render, surface_points
from psm.synthetic.world import Look, Part
from tests.conftest import WEIGHTS

CUBE = Look("box", (Part("box", (0, 0, 0.5), (1, 1, 1)),), (1.0, 0, 0), "plain")
WALLS = np.array([[-5, -5], [5, -5], [5, 5], [-5, 5.0]])
K = np.array([[100.0, 0, 80], [0, 100, 60], [0, 0, 1]])


def test_rendered_depth_is_exact():
    # Looking along +x at the cube. 0.503 rather than 0.5 keeps the line where the cube meets the
    # floor from falling exactly on a pixel row, where both surfaces are equally near.
    pose = camera_pose(np.array([-3.0, 0, 0.503]), 0.0, 0.0)
    image = render(WALLS, [(CUBE, np.zeros(2), 0.0)], pose, K, (120, 160))
    assert image.depth[60, 80] == pytest.approx(2.5)  # front face at x = -0.5
    assert image.owner[60, 80] == 0
    assert image.depth[60, 120] == pytest.approx(8.0)  # the far wall, x = 5
    assert image.depth[60, 0] == pytest.approx(5 / 0.8)  # this ray reaches the side wall first
    assert image.alone[0] == (image.owner == 0).sum()


def test_surface_points_project_onto_their_object():
    pose = camera_pose(np.array([-3.0, 0.4, 1.2]), 0.0, -0.2)
    image = render(WALLS, [(CUBE, np.zeros(2), 0.7)], pose, K, (120, 160))
    p = surface_points(CUBE, np.zeros(2), 0.7, 300, np.random.default_rng(0))
    c = (p - pose[:3, 3]) @ pose[:3, :3]
    u, v = np.round(c[:, :2] / c[:, 2:] * 100 + [80, 60]).astype(int).T
    ok = (u >= 0) & (u < 160) & (v >= 0) & (v < 120)
    assert np.mean(image.owner[v[ok], u[ok]] == 0) > 0.95


def test_generation_is_repeatable(tmp_path, scene_config):
    scene = scene_config["data"]["scene"] | {
        "visits": 1,
        "seconds": 8,
        "width": 80,
        "height": 60,
        "focal": 65,
    }
    for name in ("a", "b"):
        generate(tmp_path / name, "dev", 1, scene, seed=2, workers=1)
    assert folder_hash(tmp_path / "a") == folder_hash(tmp_path / "b")


def test_observations_contain_no_identity(tiny):
    for folder in (tiny / "obs").iterdir():
        truth = load_truth(tiny / "truth" / f"{folder.name}.json")
        for record in read_jsonl(folder / "frames.jsonl"):
            assert set(record) == {"frame_id", "t", "visit", "world_from_camera", "boxes"}
            assert all(set(b) == {"box_id", "xyxy"} for b in record["boxes"])
            assert not {b["box_id"] for b in record["boxes"]} & set(truth.objects)
        names: dict[str, list[str]] = {}
        for boxes in truth.boxes.values():
            for box, obj in boxes.items():
                names.setdefault(obj, []).append(box)
        most_seen = max(names.values(), key=len)
        assert len(most_seen) > 10 and len(set(most_seen)) > 0.8 * len(most_seen)


def test_queries_only_use_boxes_seen_by_then(tiny):
    for q in read_jsonl(tiny / "queries.jsonl"):
        log, _ = read_room(tiny / "obs" / q["room"])
        t = {f.frame_id: (f.t, {b.box_id for b in f.boxes}) for f in log._frames}
        for ref in (q["box_a"], q["box_b"]):
            if ref:
                assert t[ref["frame_id"]][0] <= q["t"] and ref["box_id"] in t[ref["frame_id"]][1]


def test_labels_are_not_in_the_public_query_file(tiny):
    words = {"truth", "supported", "reason", "assumption_broken", "ambiguous_look"}
    assert all(not words & set(q) for q in read_jsonl(tiny / "queries.jsonl"))
    assert all(words <= set(x) for x in read_jsonl(tiny / "truth" / "labels.jsonl"))


def test_run_and_score_from_the_command_line(tiny, tmp_path, scene_config, monkeypatch, capsys):
    config = tmp_path / "c.yaml"
    config.write_text(
        json.dumps(
            scene_config
            | {
                "memory": {"weights": WEIGHTS},
                "scoring": {**scene_config["scoring"], "bootstrap": 50},
            }
        )
    )
    monkeypatch.setattr("psm.cli.WORKERS", 1)
    base = ["--config", str(config), "--data", str(tiny), "--out", str(tmp_path / "run")]
    main(["run", *base])
    main(["score", *base])
    table = (tmp_path / "run" / "table.md").read_text()
    assert all(s in table for s in SYSTEMS)
    again = write_report(tiny, tmp_path / "run", scene_config["scoring"])
    assert again["last_sighting"]["all"]["queries"] == len(read_jsonl(tiny / "queries.jsonl"))
    query = read_jsonl(tiny / "queries.jsonl")[0]["query_id"]
    main(
        [
            "explain",
            query,
            "--data",
            str(tiny),
            "--run",
            str(tmp_path / "run"),
            "--out",
            str(tmp_path),
        ]
    )
    assert (tmp_path / f"{query}_last_sighting.png").exists()
    assert "equals the saved answer: True" in capsys.readouterr().out


def test_heldout_generation_is_refused_before_the_freeze(tmp_path, scene_config, monkeypatch):
    monkeypatch.setattr("psm.cli._git", lambda *a: "")
    config = tmp_path / "c.yaml"
    config.write_text(
        json.dumps(scene_config | {"data": {**scene_config["data"], "split": "heldout_v3"}})
    )
    with pytest.raises(SystemExit, match="freeze-v3"):
        main(["generate", "--config", str(config), "--data", str(tmp_path / "d")])
