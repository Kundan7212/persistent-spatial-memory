"""Requirement 4: changing only future frames must not change an earlier answer."""

import ast
import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

import psm
from psm.io import read_room
from psm.perception import Perceiver
from psm.runner import SYSTEMS, answer_all, answer_one, cited_too_late, load_questions
from tests.conftest import SETTINGS

SOURCE = Path(psm.__file__).parent


def answers(data, room, names=tuple(SYSTEMS), until=float("inf")):
    questions = [q for q in load_questions(data / "queries.jsonl")[room] if q.t <= until]
    log, _ = read_room(data / "obs" / room)
    return {
        (n, a.query_id): a.record()
        for n in names
        for a in answer_all(n, log, questions, SETTINGS, Perceiver())
    }


def damage(folder: Path, cut: float, how: str) -> None:
    """Rewrite everything after `cut` on disk."""
    path = folder / "frames.jsonl"
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    past, future = [r for r in rows if r["t"] <= cut], [r for r in rows if r["t"] > cut]
    assert past and future
    if how == "delete":
        for r in future:
            (folder / "depth" / f"{r['frame_id']}.png").unlink()
            (folder / "color" / f"{r['frame_id']}.jpg").unlink()
        future = []
    elif how == "shuffle":
        order = np.random.default_rng(0).permutation(len(future))
        shuffled = [future[i] for i in order]
        for new, old in zip(shuffled, [(r["t"], r["visit"]) for r in future], strict=True):
            new["t"], new["visit"] = old
        future = shuffled
    else:
        for r in future:
            r["world_from_camera"][0][3] += 1.0
            r["boxes"] = [{"box_id": "x", "xyxy": [10, 10, 90, 90]}]
            name = folder / "depth" / f"{r['frame_id']}.png"
            with Image.open(name) as im:
                size = im.size
            Image.fromarray(np.full(size[::-1], 1234, np.uint16)).save(name)
    path.write_text("".join(json.dumps(r) + "\n" for r in past + future))


@pytest.mark.parametrize("how", ["change", "shuffle", "delete"])
def test_earlier_answers_are_byte_identical_when_the_future_changes(tiny, tmp_path, how):
    room = sorted(p.name for p in (tiny / "obs").iterdir())[0]
    times = [f.t for f in read_room(tiny / "obs" / room)[0]._frames]
    cut = times[len(times) * 2 // 3]
    before = answers(tiny, room, until=cut)
    copy = tmp_path / "copy"
    shutil.copytree(tiny / "obs" / room, copy / "obs" / room)
    shutil.copy(tiny / "queries.jsonl", copy)
    damage(copy / "obs" / room, cut, how)
    assert len(before) >= 10
    assert answers(copy, room, until=cut) == before


def test_the_damage_is_real(tiny, tmp_path):
    """Guard against the test above passing because nothing was changed."""
    room = sorted(p.name for p in (tiny / "obs").iterdir())[0]
    shutil.copytree(tiny / "obs" / room, tmp_path / "obs" / room)
    shutil.copy(tiny / "queries.jsonl", tmp_path)
    damage(tmp_path / "obs" / room, 0.0, "change")
    late = [q.t for q in load_questions(tiny / "queries.jsonl")[room]]
    assert max(late) > 0
    questions = load_questions(tiny / "queries.jsonl")[room]
    log, _ = read_room(tiny / "obs" / room)
    changed, _ = read_room(tmp_path / "obs" / room)
    a = [x.record() for x in answer_all("last_sighting", log, questions, SETTINGS, Perceiver())]
    with pytest.raises(KeyError):  # the boxes asked about no longer exist
        answer_all("last_sighting", changed, questions, SETTINGS, Perceiver())
    assert a


def test_no_answer_cites_a_future_frame(tiny):
    for room, questions in load_questions(tiny / "queries.jsonl").items():
        log, _ = read_room(tiny / "obs" / room)
        for name in SYSTEMS:
            found = answer_all(name, log, questions, SETTINGS, Perceiver())
            assert cited_too_late(log, questions, found) == []


def test_the_citation_check_catches_a_future_frame(tiny):
    from dataclasses import replace

    room, questions = next(iter(load_questions(tiny / "queries.jsonl").items()))
    log, _ = read_room(tiny / "obs" / room)
    q = min(questions, key=lambda q: q.t)
    a = answer_one("last_sighting", log, q, SETTINGS)
    bad = replace(a, evidence=(log._frames[-1].frame_id,))
    assert cited_too_late(log, [q], [bad]) == [f"{q.query_id}: {log._frames[-1].frame_id}"]


def test_one_query_replayed_alone_equals_the_full_run(tiny):
    room, questions = next(iter(load_questions(tiny / "queries.jsonl").items()))
    log, _ = read_room(tiny / "obs" / room)
    for name in SYSTEMS:
        full = answer_all(name, log, questions, SETTINGS, Perceiver())
        for q, a in list(zip(questions, full, strict=True))[::4]:
            assert answer_one(name, log, q, SETTINGS).record() == a.record()


def test_answers_do_not_need_ground_truth_on_disk(tiny, tmp_path):
    shutil.copytree(tiny / "obs", tmp_path / "obs")
    shutil.copy(tiny / "queries.jsonl", tmp_path)
    room = sorted(p.name for p in (tiny / "obs").iterdir())[1]
    assert answers(tmp_path, room) == answers(tiny, room)


def imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            found.add(node.module or "")
    return found


def test_only_scoring_and_generation_code_can_reach_ground_truth():
    allowed = ("eval", "synthetic", "threerscan.py", "cli.py")  # cli.py only calls them by name
    for path in SOURCE.rglob("*.py"):
        part = path.relative_to(SOURCE).parts[0]
        if part in allowed:
            continue
        truth_readers = ("psm.eval", "psm.synthetic", "psm.threerscan")
        reached = {m for m in imports(path) if m.startswith(truth_readers)}
        assert not reached, f"{path} imports {reached}"
        text = path.read_text(encoding="utf8")
        assert "truth/" not in text and '"truth"' not in text, path


def test_reasoning_code_never_touches_the_raw_log():
    for path in [
        SOURCE / "systems.py",
        SOURCE / "perception.py",
        SOURCE / "visibility.py",
        SOURCE / "rivals.py",
        *(SOURCE / "baselines").glob("*.py"),
        *(SOURCE / "memory").glob("*.py"),
    ]:
        text = path.read_text(encoding="utf8")
        assert "ObservationLog" not in text and "AsOfStore" not in text, path
        assert "psm.io" not in imports(path), path


def test_systems_are_not_shown_case_tags(tiny):
    record = json.loads((tiny / "queries.jsonl").read_text().splitlines()[0])
    assert "case_tags" in record
    question = next(iter(load_questions(tiny / "queries.jsonl").values()))[0]
    assert not any("tag" in name or "tier" in name for name in vars(question))
