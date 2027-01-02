"""The report must say what the saved outputs say."""

import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
import yaml

from psm.calibrate import calibrated
from psm.memory.system import REFUTED

sys.path.insert(0, "report")
import build
import extra


def test_every_number_in_the_report_comes_from_a_saved_output():
    """An expression whose saved output is missing, or says something else, stops `written`."""
    text, pages = build.written()
    assert pages <= build.MOST_PAGES == 15
    assert text.count('<section class="page"') == pages
    assert "{{" not in text and "}}" not in text
    assert len(re.findall("<img|<image", text)) >= 40  # the pictures are inside the page
    words = re.sub(r"<style>.*?</style>|<script>.*?</script>|<[^>]+>", " ", text, flags=re.S)
    assert not re.findall(r"\b(?:nan|inf|None(?! of))\b", words)


def test_every_figure_and_table_named_in_the_text_exists_once():
    text = build.written()[0].replace("&nbsp;", " ")
    for kind, at_least in (("Figure", 30), ("Table", 10)):
        titles = [int(n) for n in re.findall(rf"<b>{kind} (\d+)\.</b>", text)]
        assert len(titles) >= at_least and titles == list(range(1, len(titles) + 1))
        named = {int(n) for n in re.findall(rf"(?<!<b>){kind} (\d+)", text)}
        assert named and named <= set(titles)


def test_the_sections_named_in_the_text_and_in_the_notes_exist():
    text = build.written()[0]
    sections = {int(n) for n in re.findall(r'<h2 data-nav="[^"]+"><i>(\d+)</i>', text)}
    assert sections == set(range(1, 12))
    assert {int(n) for n in re.findall(r"[Ss]ection (\d+)", text)} <= sections
    for path in ("README.md", "STATUS.md", "docs/REQUIREMENTS.md", "docs/DEFENSE_NOTES.md"):
        words = Path(path).read_text(encoding="utf-8")
        named = re.findall(r"[Rr]eport,? sections? ([\d, and]+)", words)
        assert {int(n) for part in named for n in re.findall(r"\d+", part)} <= sections


def test_the_titles_of_the_figures_say_what_the_final_tests_show():
    """Ours is ahead of every other system by type of question, and of the baselines and both maps
    by time and with its “unknown” up to 70% answered. By case a map is ahead on removed objects in
    both tests, and in synthetic rooms on new ones and, just, on those with a look-alike."""
    rivals = [s for s in build.FOUR if s != "ours"]
    other_way, cases_too = [], []  # where our variant with one explanation is ahead: in captions
    ahead = lambda row: all(row["ours"] > row[s] for s in rivals if s in row)  # noqa: E731
    behind = []
    for run, more in ((build.REAL, build.REAL_MORE), (build.SYNTHETIC, build.SYNTHETIC_MORE)):
        for kind in ("same_object", "left_right", "last_seen"):
            row = {s: build.metric(run, s, "accuracy_at_80", kind) for s in build.FOUR}
            assert ahead({s: v for s, v in row.items() if v is not None})
            assert row["ours"] > build.metric(run, "single_hypothesis", "accuracy_at_80", kind)
        by_time = build.rows_of(build.RUNS / run / "gap.txt")
        for gap in {r["Gap"] for r in by_time}:
            row = {r["System"]: build.share(r["At 80%"]) for r in by_time if r["Gap"] == gap}
            assert ahead(row)
            other_way += [(run, gap)] * (row["single_hypothesis"] > row["ours"])
        equal = build.rows_of(more / "extra.txt", "## At an equal share of answers")
        for part in ("40%", "50%", "60%", "70%"):
            rows = [r for r in equal if r["Share answered"] == part]
            unknown = {r["System"]: build.share(r["Correct 'unknown'"]) for r in rows}
            assert ahead(unknown) and unknown["ours"] > unknown["single_hypothesis"]
        cases = build.rows_of(more / "extra.txt", "## Accuracy at 80% coverage by case")
        given = {
            r["Case"]: {s: build.share(r[s]) for s in build.FOUR if r[s] != "-"} for r in cases
        }
        behind.append({case for case, row in given.items() if not ahead(row)})
        assert "moved" not in behind[-1] and "missed_detection" not in behind[-1]
        every = build.rows_of(more / "cases_every_system.txt")
        own = {r["Case"]: [build.share(r[s]) for s in ("single_hypothesis", "ours")] for r in every}
        cases_too += [(run, case) for case, (one, ours) in own.items() if one > ours]
        errs = {s: build.metric(run, s, "aurc") for s in (*build.FOUR, "single_hypothesis")}
        assert min(errs, key=errs.get) == "ours"
        (alone,) = build.rows_of(more / "no_look_alike.txt")
        assert ahead({s: build.share(alone[s]) for s in build.FOUR})
    assert behind == [{"removed"}, {"removed", "appeared", "look_alike"}]
    late = "2 or more visits later"
    assert set(other_way) == {(build.REAL, "same visit"), (build.SYNTHETIC, late)}
    removed = {(build.REAL, "removed"), (build.SYNTHETIC, "removed")}
    assert set(cases_too) == {(build.REAL, "appeared")} | removed
    for room in ("kitchen", "living"):  # with what the other robot room teaches ours is first
        assert ahead({s: int(build.robot(room, s, "right", "refit", "{}")) for s in build.FOUR})
    for tier in ("synthetic", "3rscan"):  # the leads named for worse input are those over the best
        worse = {}
        for r in build.rows_of(build.FACTS / f"robustness_{tier}.txt"):
            worse.setdefault(r["Input"], {})[r["System"]] = build.share(r["At 80%"])
        assert all(max(rivals, key=v.get) == "persistence_map" for v in worse.values())


def test_the_questions_without_look_alikes_match_what_the_runs_had_saved():
    for run, more in ((build.REAL, build.REAL_MORE), (build.SYNTHETIC, build.SYNTHETIC_MORE)):
        (row,) = build.rows_of(more / "no_look_alike.txt")
        for system in build.FOUR:
            saved = build.pct(run, system, "accuracy_at_80", "no look-alike seen")
            assert row[system] == saved


@pytest.mark.parametrize("run", [build.REAL, build.SYNTHETIC])
def test_the_table_by_case_holds_all_six_systems_and_follows_from_the_saved_answers(run, capsys):
    saved = build.RUNS / f"{run}_extra"
    extra.every_system(build.RUNS / run)
    again = capsys.readouterr().out
    assert again == (saved / "cases_every_system.txt").read_text(encoding="utf-8")
    table = {r["Case"]: r for r in build.rows_of(saved / "cases_every_system.txt")}
    assert set(build.load(build.RUNS / run)) <= set(table["moved"])
    assert all(r["latest_view"] == "-" for r in table.values())  # the README says it reaches none
    before = build.rows_of(saved / "extra.txt", "## Accuracy at 80% coverage by case")
    for row in (*before, *build.rows_of(saved / "no_look_alike.txt")):
        assert all(table[row["Case"]][s] == row[s] for s in ("Questions", *build.FOUR))


def test_ours_is_ahead_or_level_at_nearly_every_share_of_answers():
    """From 13% answered on. The one exception stands in the caption: in synthetic rooms the
    HiPer-style map is level near 60%."""
    for run, level in ((build.REAL, ()), (build.SYNTHETIC, (0.56, 0.61))):
        judged = build.load(build.RUNS / run)
        ours = build.curve(judged["ours"])
        for system in build.FOUR:
            shares, right = build.curve(judged[system])
            grid = np.arange(0.13, min(shares[-1], 0.95), 0.005)
            lead = np.interp(grid, *ours) - np.interp(grid, shares, right)
            near = (grid >= level[0]) & (grid <= level[1]) if level else np.zeros(len(grid), bool)
            assert (lead[~near] >= 0).all() and (lead[near] > -0.005).all()


def test_all_fitted_numbers_stand_on_the_last_page():
    """21 in the table and four in the sentence beside it: together the 25 of the text."""
    table = re.sub(r"<[^>]+>", " ", build.fitted())
    assert len(re.findall(r"−?\d+\.\d\d", table)) == 2 * build.fitted_numbers(sums=True)
    assert build.fitted_numbers() == build.fitted_numbers(sums=True) + 1 + 3 == 25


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
    alone_there = build.ours_with("detector", "At 80%", "single_hypothesis")
    boxes.append(f"bring nothing there: with one it has {alone_there}")
    learned = [build.looks_gap(s, "persistence_map_features") for s in ("ours", "ours_not_told")]
    answered, right = (
        [build.pct(build.REAL, s, key) for s in ("ours", "persistence_map")]
        for key in ("coverage", "selective_accuracy")
    )
    twice = f"{answered[0]} of the questions against {answered[1]}, and more of them right: "
    twins = [build.mistake("real_test", s) for s in ("ours", "last_sighting")]
    others = f"last sighting and the two maps {twins[1]} and more"
    swapped = f"links {twins[0]} of the look-alike pairs wrongly, {others}"
    noise = f"at most {build.worst_noise()} points"
    one, many = (build.mistake("synthetic_dev", s) for s in ("single_hypothesis", "ours"))
    best = f"{one} of the look-alike pairs in synthetic rooms made for this question would be "
    best += f"linked wrongly after a new visit, not {many}"
    said = (alone, weak, *learned, *boxes, f"{twice}{' against '.join(right)}", swapped, noise)
    assert all(words in readme for words in (*said, best))


def test_a_place_seen_empty_is_still_last_seen_there_but_never_now():
    """README, report and notes say so. By the frozen curves, and in every saved run of ours."""
    for tier in ("3rscan", "synthetic"):
        own = json.loads(build.read(f"configs/decision_{tier}.json"))["ours"]
        most = calibrated(own["curves"], "left_right", "place_seen_empty", REFUTED)
        assert most < own["threshold"]
    given = Counter()
    for path in sorted(build.RUNS.glob("*/predictions_ours.jsonl")):
        for line in build.read(path).splitlines():
            answer = json.loads(line)
            states = answer.get("location_status") or {}
            if "refuted" in states.values() and answer["value"] != "unknown":
                assert list(states) == ["a"]  # one place: the question was "last seen?"
                given[path.parent.name] += 1
    assert (given[build.REAL], given[build.SYNTHETIC]) == (0, 14)


def test_the_readme_says_what_the_robot_runs_say():
    readme = Path("README.md").read_text(encoding="utf-8")
    names = {
        "ours": "**Ours**",
        "single_hypothesis": "Ours, with only the best explanation",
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
    assert f"ours was {build.robot_gap()} answers behind the best" in readme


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
