"""The drawings of the report and of the paper must show what the method really computed."""

import json
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, "ieee_paper")
sys.path.insert(0, "report")
import build
import graphs
import make
import plates
import shown
import sketches  # noqa: F401  used by the calls of the report
from letters import wide_of

INSIDE = json.loads(Path("runs/v3_facts/inside.json").read_text())
CALL = r"(?:shown|sketches)\.\w+\([^()]*\)"  # as the report calls them
DRAWINGS = set(re.findall(CALL, build.read("report/report.html")))
DRAWINGS |= {f"shown.{name}()" for name in make.FIGURES}
DRAWINGS = sorted(x for x in DRAWINGS if not x.startswith(("shown.limit", "shown.first")))


def pictures_of(call):
    found = re.findall(r"<svg .*?</svg>", eval(call), flags=re.S)
    assert found
    return found


def test_every_kind_of_drawing_is_looked_at():
    assert len(DRAWINGS) >= 37
    assert {re.search(r"\.(\w+)", x)[1] for x in DRAWINGS} >= {*make.FIGURES, "ranking", "curves"}


def test_the_columns_add_up_to_the_log_odds():
    """The drawing shows the sum for "moved". The log-odds also hold the chance "still there"."""
    compared = 0
    for moment in INSIDE:
        for place in moment["places"]:
            if not (pair := place["to_b"]):
                continue
            columns = {k for keys in shown.MOVED.values() for k in keys}
            assert columns == set(pair) - {"odds", "metres", "still"}
            moved = sum(pair[k] for k in columns)
            assert pair["odds"] == pytest.approx(np.logaddexp(moved, pair["still"]), abs=0.04)
            compared += 1
    assert compared == 10  # five places of the first visit, at two moments


def test_the_shares_add_up_and_name_known_places():
    for moment in INSIDE:
        assert sum(moment["b_is"].values()) == pytest.approx(1, abs=1e-3)
        assert set(moment["b_is"]) <= {"new", *map(str, shown.PLACE.values())}
        first_visit = {i for i, p in enumerate(moment["places"]) if p["visit"] == 1}
        assert first_visit == set(shown.PLACE.values())
        for name, i in shown.PLACE.items():
            assert moment["places"][i]["is"] == ("rack" if name == "rack" else "bin")
        look = {name: moment["places"][i]["to_b"]["color"] for name, i in shown.PLACE.items()}
        assert min(look[n] for n in "ACD") > -0.5 and look["E"] < -3  # E is the red one
    assert all(
        title == f"{n} moved" for title, i in plates.STORIES for n in "ACD" if shown.PLACE[n] == i
    )


def test_the_comparison_with_a_does_not_change_between_the_moments():
    """The report says that what settles the question is A's old place, not B."""
    first, later = (m["places"][0]["to_b"]["odds"] for m in INSIDE)
    assert abs(first - later) < 0.05
    assert INSIDE[1]["b_is"]["0"] < 0.02 < INSIDE[0]["b_is"]["0"]


def words_of(picture):
    """(words, left, right, upper, lower) of every level text; upper and lower as small letters."""
    found = []
    tag = r'<text x="([-\d.]+)" y="([-\d.]+)" font-size="([\d.]+)"([^>]*)>(.*?)</text>'
    for x, y, size, more, words in re.findall(tag, picture, flags=re.S):
        x, y, size = float(x), float(y), float(size)
        if "rotate" in more:
            continue
        plain = re.sub(r"<.*?>", "", words).replace("&lt;", "<").replace("&gt;", ">")
        plain = plain.replace("&amp;", "&").replace("&nbsp;", " ")
        weight = int((re.search(r'font-weight="(\d+)"', more) or [0, 400])[1])
        anchor = (re.search(r'text-anchor="(\w+)"', more) or [0, "start"])[1]
        wide = wide_of(plain, size, weight)
        left = x - {"start": 0, "middle": wide / 2, "end": wide}[anchor]
        found.append((plain, left, left + wide, y - 0.52 * size, y))
    return found


@pytest.mark.parametrize("call", DRAWINGS)
def test_everything_drawn_lies_inside_the_picture(call):
    for picture in pictures_of(call):
        size = re.match(r'<svg [^>]*viewBox="0 0 ([\d.]+) ([\d.]+)"', picture).groups()
        wide, high = map(float, size)
        texts = words_of(picture)
        assert texts or call.startswith("sketches.")
        for words, left, right, upper, lower in texts:
            assert -0.6 <= left <= right <= wide + 0.6, words
            assert 0 <= upper <= lower <= high, words
        boxes = r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"'
        for x, y, w, h in re.findall(boxes, picture):
            assert -0.1 <= float(x) <= float(x) + float(w) <= wide + 1.3  # 1.2: the soft shadow
            assert -0.1 <= float(y) <= float(y) + float(h) <= high + 1.9


@pytest.mark.parametrize("call", DRAWINGS)
def test_no_words_lie_on_other_words(call):
    for picture in pictures_of(call):
        for one, two in combinations(words_of(picture), 2):
            beside = one[2] <= two[1] + 0.3 or two[2] <= one[1] + 0.3
            apart = one[4] <= two[3] + 0.3 or two[4] <= one[3] + 0.3
            assert beside or apart, (one[0], two[0])


def test_the_drawn_space_and_its_table_say_the_same():
    drawn = json.loads(Path("runs/v3_facts/space.json").read_text())
    for measure, v in drawn.items():
        at = {"Pairs": "all together", "Measure": measure}
        for column, value in zip(("AUC", "AUC against them"), v["auc"], strict=True):
            assert build.cell("runs/v3_facts/space.txt", column, **at) == f"{value:.2f}"
        assert build.space_cell(measure, "All") == f"{100 * v['right']:.1f}%"
        for kind in ("one", "alike", "other"):
            assert sum(v[kind]) == pytest.approx(1, abs=1e-3)


def test_what_counts_for_nothing_is_written_as_zero():
    assert [graphs.signed(v) for v in (1.22, -0.3, -0.03, 0.0)] == ["+1.2", "−0.3", "0", "0"]
