"""Bonus B2: the committed clip in which new frames overturn a match."""

import json

from psm.cli import OVERTURNED, read_config, settings_of
from psm.eval.truth import load_truth
from psm.io import read_jsonl
from psm.overturn import Step, find_turn, replay
from psm.schema import Answer


def test_clip_is_overturned_and_the_old_answer_stays(tmp_path):
    """replay() fails by itself if nothing is overturned, or if the old answer changed."""
    settings = settings_of(read_config(OVERTURNED / "config.yaml"))
    lines = list(replay(OVERTURNED, settings, tmp_path))
    text = "\n".join(lines)
    assert "first match: same" in text and "revised match: different" in text
    assert lines[-1] == "The old answer is byte-identical."
    assert {p.name for p in tmp_path.iterdir()} == {
        "overturn_first_match.png",
        "overturn_revised_match.png",
    }


def test_the_revised_match_is_the_correct_one():
    asked = read_jsonl(OVERTURNED / "queries.jsonl")[0]
    boxes = load_truth(OVERTURNED / "truth" / f"{asked['room']}.json").boxes
    a, b = (boxes[asked[k]["frame_id"]][asked[k]["box_id"]] for k in ("box_a", "box_b"))
    assert a != b
    saved = json.loads((OVERTURNED / "expected.json").read_text())
    assert [x["value"] for x in saved] == ["same", "different"]


def test_find_turn_skips_unknown_and_picks_the_surest_old_answer():
    def step(value, confidence):
        return Step(None, None, Answer("q", value, confidence, (), "r", {}, value))

    found = [step("same", 0.7), step("same", 0.9), step("unknown", 0.4), step("different", 0.8)]
    old, new = find_turn(found)
    assert (old.answer.confidence, new.answer.value) == (0.9, "different")
    assert find_turn(found[:3]) is None
