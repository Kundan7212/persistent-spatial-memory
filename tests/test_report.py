"""The report must say what the saved outputs say."""

import re
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, "report")
import build


def test_every_number_in_the_report_comes_from_a_saved_output():
    text, missing = build.written()
    assert missing == 0
    assert "{{" not in text and "}}" not in text
    assert len(re.findall("<img", text)) >= 9  # the pictures are inside the page


def test_the_build_stops_when_an_output_says_something_else(tmp_path):
    saved = tmp_path / "output.txt"
    saved.write_text("38 of 143 were matched")
    assert build.seen("38", saved, "38 of 143") == "38"
    with pytest.raises(SystemExit, match="no longer says"):
        build.seen("39", saved, "39 of 143")


def test_the_readme_says_what_the_held_out_runs_say():
    readme = Path("README.md").read_text(encoding="utf-8")
    for run in (build.REAL, build.SYNTHETIC):
        for system in build.FOUR:
            assert build.pct(run, system, "accuracy_at_80") in readme
            if system != "ours":
                assert build.short(build.RUNS / run / "compare.txt", system) in readme
    alone = build.lead(build.REAL_MORE / "compare_not_told.txt", "persistence_map")
    weak = build.pct(build.SYNTHETIC, "ours", "selective_accuracy", "left_right")
    boxes = [build.ours_with(kind, "At 80%") for kind in ("usual", "detector")]
    learned = [build.looks_gap(s, "persistence_map_features") for s in ("ours", "ours_not_told")]
    assert all(words in readme for words in (alone, weak, *learned, *boxes))


def test_the_readme_says_what_the_robot_runs_say():
    readme = Path("README.md").read_text(encoding="utf-8")
    names = {
        "ours": "**Ours**",
        "persistence_map": "Map built from HiPer's published rules",
        "greedy_map": "Map built from ConceptGraphs' published rules",
        "last_sighting": "Last sighting",
    }
    for system, name in names.items():
        cells = [
            build.robot(room, system, "right", run, "{}")
            for run in ("main", "refit")
            for room in ("kitchen", "living")
        ]
        assert f"| {name} | {' | '.join(cells)} |" in readme
    moved = re.findall(r"has moved \| \d+ \((\d+%)\)", build.read(build.ROBOT_CUES))
    assert len(moved) == 3
    assert all(f" {share} " in readme for share in moved)
    ours, rival = (build.both(system, "looks") for system in ("ours", "persistence_map"))
    assert f"ours gets {ours} and the HiPer-style map {rival}," in readme


def test_the_page_of_the_clips_counts_the_answers_as_they_were():
    page = Path("showcase/README.md").read_text(encoding="utf-8")
    main, refit, looks = (build.both("ours", run) for run in ("main", "refit", "looks"))
    assert f"{main} of 120 best guesses are right as submitted, {refit} with weights" in page
    assert f"and {looks} with a learned look" in page
    clips = build.read(build.ROBOT_CLIPS).splitlines()
    assert len(clips) == 5
    for line in clips:
        given = re.fullmatch(r"\w+: \w+, \S+: \d+ answers: (\d+) right, (\d+) wrong, .+", line)
        assert all(re.search(rf"\b{int(n):,}\b", page) for n in given.groups() if n != "0")


def test_the_assumptions_document_names_the_frozen_settings():
    text = Path("docs/ASSUMPTIONS.md").read_text(encoding="utf-8")
    frozen = yaml.safe_load(Path("configs/frozen.yaml").read_text())
    for tier in ("3rscan", "synthetic"):
        assert f"{frozen['confidence_threshold'][tier]['ours']}" in text.split("In the first")[0]
    assert f"at most {100 * frozen['position_tolerance_m']:.0f} cm outside" in text
