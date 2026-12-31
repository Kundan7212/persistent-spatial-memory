"""The drawings of the method section must show what the method really computed."""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, "report")
import build
import drawings

INSIDE = json.loads(Path("runs/v3_facts/inside.json").read_text())
DRAWINGS = {
    f.__name__: f
    for f in (
        *(drawings.hard, drawings.outcomes, drawings.through, drawings.plan),
        *(build.idea, build.architecture, build.explanations, build.road, build.rules),
        *(build.rooms, build.states, build.future, build.chance, build.side),
        *(build.compared, build.inside, build.space),
        *(build.ranking, build.unmatched, build.tally, build.versions, build.forest),
        *(build.curves, build.fates, build.by_case, build.over_time, build.noise_chart),
        *(build.detector_chart, build.slopes, build.carried, build.exchange_chart),
    )
}


def test_the_columns_add_up_to_the_log_odds():
    """The drawing shows the sum for "moved". The log-odds also hold the chance "still there"."""
    compared = 0
    for moment in INSIDE:
        for place in moment["places"]:
            if not (pair := place["to_b"]):
                continue
            moved = sum(v for k, v in pair.items() if k not in ("odds", "metres", "still"))
            assert pair["odds"] == pytest.approx(np.logaddexp(moved, pair["still"]), abs=0.04)
            compared += 1
    assert compared == 10  # five places of the first visit, at two moments


def test_the_shares_add_up_and_name_known_places():
    for moment in INSIDE:
        assert sum(moment["b_is"].values()) == pytest.approx(1, abs=1e-3)
        assert set(moment["b_is"]) <= set(build.B_CAN_BE)
    truth = [INSIDE[0]["places"][i]["is"] for i in build.ON_MAP if i < 8]
    names = [name for i, (name, _) in build.ON_MAP.items() if i < 8]
    kinds = {"rack": "rack", "box": "box"}
    assert truth == [kinds.get(n, "bin") for n in names]


def test_the_comparison_with_a_does_not_change_between_the_moments():
    """The report says that what settles the question is A's old place, not B."""
    first, later = (m["places"][0]["to_b"]["odds"] for m in INSIDE)
    assert abs(first - later) < 0.05
    assert INSIDE[1]["b_is"]["0"] < 0.02 < INSIDE[0]["b_is"]["0"]


@pytest.mark.parametrize("name", DRAWINGS)
def test_everything_drawn_lies_inside_the_picture(name):
    pictures = re.findall(r"<svg .*?</svg>", DRAWINGS[name](), flags=re.S)
    assert pictures
    for picture in pictures:
        wide, high = map(float, re.match(r'<svg viewBox="0 0 (\d+) (\d+)"', picture).groups())
        texts = re.findall(r'<text x="([-\d.]+)" y="([-\d.]+)" font-size="([\d.]+)"', picture)
        assert texts
        for x, y, size in texts:
            assert 0 <= float(x) <= wide
            assert float(size) * 0.7 <= float(y) <= high
        boxes = r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"'
        for x, y, w, h in re.findall(boxes, picture):
            assert -0.1 <= float(x) <= float(x) + float(w) <= wide + 0.1
            assert -0.1 <= float(y) <= float(y) + float(h) <= high + 0.1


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
    assert [drawings.signed(v) for v in (1.22, -0.3, -0.03, 0.0)] == ["+1.2", "−0.3", "0", "0"]
