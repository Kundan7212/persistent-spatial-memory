"""The check of saved tables must notice a changed number. Uses committed files only."""

import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
from records import check

RUN = Path("runs/phase4_synthetic_dev")


@pytest.fixture
def copy(tmp_path):
    return Path(shutil.copytree(RUN, tmp_path / "run"))


def change(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new, 1), newline="\n")


def test_the_committed_tables_follow_from_the_records(copy):
    check(copy)


@pytest.mark.parametrize("part", ["| ours |", "## 95% intervals", "## 'Last seen' judged"])
def test_a_changed_table_is_noticed(copy, part):
    text = (copy / "table.md").read_text()
    at = text.index("%", text.index(part) + 25)
    digit = text[at - 1]
    changed = text[: at - 1] + ("1" if digit != "1" else "2") + text[at:]
    (copy / "table.md").write_text(changed, newline="\n")
    with pytest.raises(SystemExit, match=r"table\.md"):
        check(copy)


def test_a_changed_interval_or_judgement_is_noticed(copy):
    change(copy / "metrics.json", '"intervals": {', '"intervals": {"x": 1.5, ')
    with pytest.raises(SystemExit, match="intervals"):
        check(copy)
    shutil.copy(RUN / "metrics.json", copy)
    change(copy / "judged.jsonl", '"correct":true', '"correct":false')
    with pytest.raises(SystemExit, match="FAILED"):
        check(copy)
