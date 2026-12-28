"""The evidence page must show the committed answers, and never a frame from the future."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
from viewer import WHY, collect, write

from psm.cli import OVERTURNED, SMALL, read_config
from psm.io import read_jsonl

SEEN_EMPTY = "syn_dev_00_q015"


@pytest.fixture(scope="module")
def page():
    return collect(read_config(SMALL / "config.yaml"), SMALL, SEEN_EMPTY)


def test_the_answer_shown_is_the_committed_one(page):
    saved = read_jsonl(SMALL / "expected" / "predictions_ours.jsonl")
    saved = next(a for a in saved if a["query_id"] == SEEN_EMPTY)
    shown = page["steps"][page["asked"]]
    assert (shown["answer"], shown["guess"]) == (saved["value"], saved["guess"])
    assert shown["confidence"] == round(saved["confidence"], 3)
    assert shown["evidence"] == saved["evidence"]
    assert shown["status"] == saved["location_status"]


def test_the_place_seen_empty_is_marked_on_the_map(page):
    """B's place is found empty first. Later B is found elsewhere, and the empty place stays."""
    empty = next(s for s in page["steps"] if s["status"] == {"a": "remembered", "b": "refuted"})
    state = {p["who"]: p["state"] for p in empty["places"] if p["last"]}
    assert state == {"A": "past", "B": "empty"} and empty["answer"] == "unknown"
    then = page["steps"][page["asked"]]
    assert empty["t"] < then["t"] and then["status"]["b"] != "refuted"
    old, new = (
        [p for p in then["places"] if p["who"] == "B" and p["last"] is x] for x in (False, True)
    )
    assert "empty" in {p["state"] for p in old} and new[0]["state"] != "empty"


def test_no_step_shows_or_cites_a_later_frame(page):
    when = {name: p["t"] for name, p in page["pictures"].items()}
    assert page["later"] > 0 and page["unchanged"]
    for step in page["steps"]:
        cited = [*step["evidence"], *(p["seen"] for p in step["places"] if p["seen"] in when)]
        assert max(when[f] for f in cited) <= step["t"]


def test_the_page_of_the_overturned_match(tmp_path):
    found = collect(read_config(OVERTURNED / "config.yaml"), OVERTURNED, "overturned")
    kinds = [s["kind"] for s in found["steps"]]
    assert next(k for k in kinds if k != "unknown") == "same" and kinds[-1] == "different"
    write(found, tmp_path / "page.html")
    text = (tmp_path / "page.html").read_text(encoding="utf-8")
    assert "/*DATA*/" not in text and "http" not in text
    start = text.index("const D = ") + len("const D = ")
    assert json.JSONDecoder().raw_decode(text[start:])[0]["id"] == "overturned"


def test_every_reason_in_the_committed_answers_is_explained():
    runs = [r for part in ("phase4_*", "heldout_*", "v3_*") for r in Path("runs").glob(part)]
    files = [f for r in runs if (f := r / "predictions_ours.jsonl").exists()]
    used = {a["reason"].split(": ")[-1] for f in files for a in read_jsonl(f)}
    assert len(used) >= 12 and used <= set(WHY)
