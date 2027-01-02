"""The comparison of a final test made again must see every difference."""

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, "report")
import again

SAVED = Path("runs/heldout_v3_synthetic")


@pytest.fixture
def copy(tmp_path):
    for name in ("run.json", "table.md", *(f.name for f in SAVED.glob("predictions_*.jsonl"))):
        shutil.copyfile(SAVED / name, tmp_path / name)
    return tmp_path


def test_a_copy_is_equal_in_every_part(copy):
    parts = again.compared(copy, SAVED)
    assert len(parts) == 10 and "960 questions" in parts and all(parts.values())


@pytest.mark.parametrize(
    ("name", "before", "after", "part"),
    [
        ("predictions_ours.jsonl", '"confidence":0.', '"confidence":1.', "answers of ours"),
        ("table.md", "| ours | 960 |", "| ours | 961 |", "results table"),
        ("run.json", None, "observations_sha256", "pictures, depth, camera and boxes"),
        ("run.json", None, "config_sha256", "settings and weights"),
    ],
)
def test_one_difference_is_found_and_named(copy, name, before, after, part):
    text = (copy / name).read_text(encoding="utf-8")
    if before is None:
        text = json.dumps(json.loads(text) | {after: "other"})
    else:
        assert before in text
        text = text.replace(before, after, 1)
    (copy / name).write_text(text, encoding="utf-8")
    assert [p for p, equal in again.compared(copy, SAVED).items() if not equal] == [part]


def test_the_saved_output_is_what_the_readme_tells():
    told = Path("runs/made_again.txt").read_text(encoding="utf-8")
    assert told.count("\nequal: ") == 2 * 10 and "DIFFERENT" not in told
    assert told.count("the whole final test came out as saved") == 2
    made, real = (round(int(s) / 60) for s in re.findall(r"exit 0 after (\d+) s", told))
    readme = Path("README.md").read_text(encoding="utf-8")
    assert made == 2 and f"`uv run python report/again.py 3rscan`, {real} minutes" in readme
