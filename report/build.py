"""Build the technical report. Results are read from saved outputs. The few written in the text
go through `seen`, which stops the build if the output they come from says something else.

report.html holds the text, page by page, with {{ expressions }} that call the functions below.
The build also stops if a page holds more than fits on it.
Usage: python report/build.py            writes report/out/report.html and, with Chrome, report.pdf
"""

import base64
import html
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from math import erf, hypot, sqrt
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import charts
import drawings
from records import load

from psm.calibrate import calibrated
from psm.explain import WHY
from psm.memory.identity import FEATURES

HERE, RUNS = Path("report"), Path("runs")
FACTS = RUNS / "v3_facts"  # development rooms, the present version
MORE = RUNS / "phase5_facts"  # the version tested first
REAL, SYNTHETIC = "heldout_v3_3rscan", "heldout_v3_synthetic"
REAL_MORE, SYNTHETIC_MORE = RUNS / f"{REAL}_extra", RUNS / f"{SYNTHETIC}_extra"
DEV = {"3rscan": "v3_clean_3rscan_leave_one_out", "synthetic": "v3_clean_synthetic_leave_one_out"}
CLEAN = RUNS / "v3_clean_facts"  # their tables, with every room truly left out (D48)
OLD_DEV = {"3rscan": "phase4_3rscan_leave_one_out", "synthetic": "phase4_synthetic_leave_one_out"}
NAMES = {
    "ours": "Ours",
    "single_hypothesis": "Ours, one explanation",
    "persistence_map": "HiPer-style map",
    "greedy_map": "ConceptGraphs-style map",
    "last_sighting": "Last sighting (required)",
    "latest_view": "Latest view (required)",
    "no_calibration": "Calibration",
    "no_answerability": "Look-alike rule for “unknown”",
    "no_position_spread": "Position spread",
    "no_visibility": "Seen-empty check",
    "fitted_on_pairs": "Weights fitted on the choice",
    "one_hop": "Second step of the search",
    "sizes_as_measured": "Care with cut-off sizes",
    "no_outlines": "Placing a box by its outline",
    "told": "Knowing a visit is still",
}
MAIN = [
    "ours",
    "single_hypothesis",
    "persistence_map",
    "greedy_map",
    "last_sighting",
    "latest_view",
]
FOUR = ("ours", "persistence_map", "greedy_map", "last_sighting")
PLAIN = {s: NAMES[s].replace(" (required)", "") for s in FOUR}
DETECTOR = FACTS / "detector_3rscan.txt"  # written by report/detector.py table
LOOKS = FACTS / "features.txt"  # written by report/features.py table
ROBOT = {"main": RUNS / "robot_synthetic_set", "other": RUNS / "robot_3rscan_set"}  # D52
ROBOT |= {"detector": RUNS / "robot_detector", "refit": RUNS / "robot_refit"}
ROBOT["looks"] = RUNS / "robot_refit_looks"
ROBOT_CUES = RUNS / "robot_facts" / "cues.txt"  # written by robot/cues.py
ROBOT_CLIPS = RUNS / "robot_facts" / "clips.txt"  # written by robot/showcase.sh
ROBOT_MATCH = RUNS / "robot_facts" / "matching.txt"  # written by robot/matching.py
ROBOT_ROOMS = RUNS / "robot_facts" / "rooms.txt"  # written by robot/run.sh rooms
MOST_PAGES = 15


# -- reading the saved outputs ---------------------------------------------------------------


def read(path):
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"FAILED: the report needs {path}")
    return path.read_text(encoding="utf-8")


def metric(run, system, key, part="all"):
    return json.loads(read(RUNS / run / "metrics.json"))["metrics"][system][part][key]


def pct(run, system, key, part="all"):
    """A share in percent. '(max 6%)': 80% is out of reach, the system has no more guesses."""
    v = metric(run, system, key, part)
    if v is None and key == "accuracy_at_80":
        return f"(max {100 * metric(run, system, 'max_coverage', part):.0f}%)"
    return "–" if v is None else f"{100 * v:.1f}%"


def num(run, system, key, part="all"):
    v = metric(run, system, key, part)
    return "–" if v is None else f"{v:.3f}"


def count(run, part="all"):
    return metric(run, "ours", "queries", part)


def seen(words, path, proof):
    """The words, if the saved output still contains the proof. Otherwise the build fails."""
    if proof not in read(path):
        raise SystemExit(f"FAILED: {path} no longer says '{proof}'")
    return words


def rows_of(path, heading=None):
    """The first Markdown table in a file, or the first one after a heading, as dictionaries."""
    text = read(path)
    if heading is not None:
        text = text[text.index(heading) :]
    lines = text.splitlines()
    start = next(i for i, x in enumerate(lines) if x.startswith("|"))
    head, out = [c.strip() for c in lines[start].strip("|").split("|")], []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        out.append(dict(zip(head, cells, strict=True)))
    return out


def cell(path, column, heading=None, **where):
    """One cell of a saved table: the first row whose columns have the given values."""
    rows = rows_of(path, heading)
    return next(r[column] for r in rows if all(r[k] == v for k, v in where.items()))


def share(text):
    """'83.8%' as 0.838."""
    return float(text.rstrip("%")) / 100


def points(text):
    """'+5.8 (+0.4 to +12.1)' as '5.8 points (0.4 to 12.1)'."""
    a, b, c = re.findall(r"[+-]?\d+\.\d+", text)
    return f"{float(a):.1f} points ({float(b):.1f} to {float(c):.1f})".replace("-", "−")


def lead(path, other, heading=None):
    """'6.9 points (3.8 to 10.6)': how far the first system is ahead at 80% coverage."""
    row = next(r for r in rows_of(path, heading) if r["Other system"] == other)
    return points(row["Difference, points"])


def short(path, other):
    """'3.4 (1.2 to 5.9)': the lead without its unit."""
    return lead(path, other).replace(" points", "")


def by_case_value(path, case, system):
    return cell(path, system, "## Accuracy at 80% coverage by case", Case=case)


def looks_gap(this, minus):
    """A difference in the test with learned features (D47)."""
    where = {"This": this, "minus this": minus}
    return points(cell(LOOKS, "Points at 80% coverage", "| This | minus this", **where))


def limit(tier, share, column):
    """The third version's two limits against the present one (D46), on the corrected answers."""
    path = RUNS / f"v4_facts/limits_{tier}_corrected.txt"
    return cell(path, column, System="ours", Share=share)


def trial(tried, column):
    """One of the tries with a detector's boxes for the third version (D46)."""
    return cell(RUNS / "v4_facts/trials.txt", column, Tried=tried)


def hint(version, key):
    """What knowing the truth about looks would give at most (report/feature_ceiling.py)."""
    row = next(r for r in rows_of(CLEAN / "feature_ceiling.txt") if r["Version"] == version)
    return points(row[key]) if key == "Minus ours" else row[key]


def opposite(rooms, column):
    """Questions that ours and its version with one explanation answer the opposite way."""
    return cell(SYNTHETIC_MORE / "opposite.txt", column, Rooms=rooms)


def overturned(kind):
    """How many right or wrong matches our method believed and later dropped."""
    return read(FACTS / "overturned_synthetic.txt").count(f"{kind} match dropped")


def exchange_rate(path, gap, system, key):
    rows = rows_of(path, f"## {gap} gap, all pairs")
    return next(v for r in rows if r["System"] == system for k, v in r.items() if k.startswith(key))


def mistake(rooms, system, gap=False):
    """Look-alike pairs with any wrong link, or how far ours is from the system in points."""
    row = cell(FACTS / "pair_mistakes.txt", "Any mistake", Rooms=rooms, System=system)
    if not gap:
        return row
    where = {"Rooms": rooms, "System": system}
    text = cell(FACTS / "pair_mistakes.txt", "Ours minus it, points", **where)
    a, b, c = (-float(v) for v in re.findall(r"[+-]\d+\.\d+", text))
    return f"{a:.1f} points ({c:.1f} to {b:.1f})".replace("-", "−")


def ours_with(boxes, column):
    """Ours with one kind of boxes in the detector test."""
    return cell(DETECTOR, column, "| Boxes | System", Boxes=boxes, System="ours")


def detected(boxes, column, heading="| Boxes | Frames"):
    """One cell of the other detector tables, for a kind of boxes."""
    return cell(DETECTOR, column, heading, Boxes=boxes)


def cost(run, key, system=None):
    c = json.loads(read(RUNS / run / "run.json"))["cost"]
    v = c[key][system] if system else c[key]
    return f"{v:.0f}" if v >= 1 else f"{v:.1f}"


def robot(room, system, key, settings="main", words="{} of {}"):
    """'41 of 58', or a share: one result of the test on robot recordings (robot/table.py)."""
    c = json.loads(read(ROBOT[settings] / "counts.json"))[f"robot_{room}"][system]
    if key == "at_80":
        return "not reached" if c[key] is None else f"{c[key]:.1%}"
    parts = c["by_kind"] | c["by_case"]
    if key in parts:
        return words.format(*parts[key])
    of = {"right": "questions", "answered": "questions", "answered_right": "answered"}
    of |= {"unknown_unsettled": "unsettled", "unknown_settled": "settled"}
    return words.format(c[key], c[of[key]])


def both(system, settings="main", key="right", words="{}"):
    """'76 and 72': the same for the kitchen and for the living area."""
    return " and ".join(robot(r, system, key, settings, words) for r in ("kitchen", "living"))


def robot_gap():
    """'8 and 5': how many right answers ours is behind the best system in the robot's rooms."""
    gaps = []
    for room in ("kitchen", "living"):
        right = {s: int(robot(room, s, "right", words="{}")) for s in FOUR}
        gaps.append(f"{max(right.values()) - right['ours']}")
    return " and ".join(gaps)


def off_by():
    """'6': the average gap between confidence and truth of ours, in points, in both final tests."""
    (gap,) = {f"{100 * metric(run, 'ours', 'ece'):.0f}" for run in (REAL, SYNTHETIC)}
    return gap


def robot_boxes(part, whole):
    """'87% and 83%': shares of the detector's boxes in the kitchen and in the living area."""
    c = json.loads(read(ROBOT["detector"] / "boxes.json"))
    shares = (c[f"robot_{room}"] for room in ("kitchen", "living"))
    return " and ".join(f"{r[part] / r[whole]:.0%}" for r in shares)


def there(more, state):
    """How often an object really was at a place that ours reported with this state."""
    return cell(more / "places.txt", "Share there", System="ours", Status=state)


def example(question, time, column):
    """One cell of report/cases.py's table on the example of page 1."""
    rows = rows_of(FACTS / "example.txt")
    times = sorted({float(r["Asked at t"]) for r in rows})
    return next(
        r[column]
        for r in rows
        if r["Question"] == question and float(r["Asked at t"]) == times[time]
    )


def moments():
    """What the method holds at the two moments of page 1's example (report/cases.py)."""
    return json.loads(read(FACTS / "inside.json"))


def example_gap():
    first, last = (m["t"] for m in moments())
    return f"{last - first:.1f}"


def b_is(n, key):
    """How much of the weight takes B for this earlier thing, at the first or second moment."""
    part = 100 * moments()[n]["b_is"][key]
    return f"{part:.0f}%" if part >= 1 else f"{part:.1f}%"


def to_b(n, place):
    """Log-odds that this place and B show one object."""
    return drawings.signed(moments()[n]["places"][place]["to_b"]["odds"])


def alike(measure, against="look-alikes"):
    """How often a pair of one object scores higher than a pair of two (AUC)."""
    both_ = json.loads(read(FACTS / "space.json"))[measure]["auc"]
    return f"{both_[against == 'look-alikes']:.2f}"


def space_cell(measure, column):
    return cell(FACTS / "space.txt", column, "| Best by", **{"Best by": measure}).split(" of ")[0]


def noisy(name, system="ours"):
    return cell(FACTS / "robustness_synthetic.txt", "At 80%", Input=name, System=system)


def worst_noise(tier="synthetic"):
    """The most that any worse input costs our method, in points."""
    rows = rows_of(FACTS / f"robustness_{tier}.txt")
    values = [100 * share(r["At 80%"]) for r in rows if r["System"] == "ours"]
    return f"{values[0] - min(values):.1f}"


def noise_leads():
    """'6.1 and 9.0': least and largest lead over the HiPer-style map, over all inputs."""
    rows = rows_of(FACTS / "robustness_synthetic.txt")
    find = {(r["Input"], r["System"]): 100 * share(r["At 80%"]) for r in rows}
    gaps = [v - find[i, "persistence_map"] for (i, s), v in find.items() if s == "ours"]
    return f"{min(gaps):.1f} and {max(gaps):.1f}"


def label_calls():
    """How far the correct “unknown” of ours moves if a rule behind the labels is reversed."""
    rows = [r for r in rows_of(CLEAN / "labels_3rscan.txt") if r["System"] == "ours"]
    values = [100 * share(r["Correct 'unknown'"]) for r in rows]
    return f"{max(abs(v - values[0]) for v in values[1:]):.0f}"


def as_built(system, column):
    """A required baseline without calibration and fitted threshold, on the real rooms."""
    heading = "## The required baselines as built"
    return cell(REAL_MORE / "extra.txt", column, heading, System=system, Part="all")


def settled(run, system="ours"):
    """'60%': the share of the questions that can be settled, and that it answers rightly."""
    rows = [r for r in load(RUNS / run)[system] if r.supported]
    return f"{100 * sum(r.answered and r.correct for r in rows) / len(rows):.0f}%"


def moved_gain():
    """'20': points at 80% coverage won on moved synthetic objects by the second version."""
    first, second = (
        by_case_value(p / "extra_synthetic.txt", "moved", "ours") for p in (MORE, CLEAN)
    )
    return f"{100 * (share(second) - share(first)):.0f}"


def no_mistake():
    """“makes no mistake”, if ours links every pair rightly after the short gap."""
    path = FACTS / "exchange_synthetic.txt"
    keys = ("Swapped at", "Half swapped")
    if [exchange_rate(path, "short", "ours", k) for k in keys] != ["0.0%", "0.0%"]:
        raise SystemExit("FAILED: ours makes mistakes after the short gap")
    return "makes no mistake"


def more_answers(run, rival):
    """'2.1': how many times as many questions ours answers."""
    return f"{metric(run, 'ours', 'coverage') / metric(run, rival, 'coverage'):.1f}"


# -- tables ----------------------------------------------------------------------------------


def table(head, rows, groups=None, best=None, kind=""):
    """The first column to the left, numbers to the right. `groups`: a line above the head, as
    (words, columns). `best`: columns whose best value is set in bold, the highest one, or for a
    negative number the lowest one of that column."""

    def line(cells, tag):
        kinds = ["l"] + ["r"] * (len(cells) - 1)
        return "".join(f'<{tag} class="{k}">{c}</{tag}>' for c, k in zip(cells, kinds, strict=True))

    for column in best or ():
        k, sign = abs(column), 1 if column > 0 else -1
        found = [re.match(r"\d+\.\d+", str(r[k])) for r in rows]
        values = [sign * float(m[0]) if m else float("-inf") for m in found]
        for r, v in zip(rows, values, strict=True):
            r[k] = f"<b>{r[k]}</b>" if v == max(values) else r[k]
    body = "".join(
        f"<tr{' class=ours' if 'Ours</b>' in str(r[0]) else ''}>{line(r, 'td')}</tr>" for r in rows
    )
    top = "".join(f'<th class="g" colspan="{n}">{w}</th>' for w, n in groups or ())
    top = f"<tr><th></th>{top}</tr>" if groups else ""
    start = f'<table class="{kind}">' if kind else "<table>"
    return f"{start}<thead>{top}<tr>{line(head, 'th')}</tr></thead><tbody>{body}</tbody></table>"


def label(system):
    return "<b>Ours</b>" if system == "ours" else NAMES[system]


def results(run):
    """The table the assignment asks for, with how far ours is ahead at 80% coverage."""
    head = ["", "Right at 80% coverage", "Ours ahead, points", "Answered", "Right when answering"]
    head += ["Correct “unknown”", "Needless “unknown”", "AURC", "ECE"]
    keys = ("coverage", "selective_accuracy", "correct_abstention", "missed_answers")
    out = []
    for s in MAIN:
        reached = metric(run, s, "accuracy_at_80") is not None
        ahead = short(RUNS / run / "compare.txt", s) if reached and s != "ours" else "–"
        cells = [pct(run, s, "accuracy_at_80"), ahead, *(pct(run, s, k) for k in keys)]
        out.append([label(s), *cells, num(run, s, "aurc"), num(run, s, "ece")])
    return table(head, out, best=[1, 3, -6, -7, -8])


TYPES = (
    ("same_object", "Same object?"),
    ("left_right", "Left or right?"),
    ("last_seen", "Last seen?"),
)


def by_type(run):
    """The required baselines, both maps and ours on every type of question."""
    keys = ("accuracy_at_80", "coverage", "selective_accuracy", "correct_abstention")
    short_ = ("at 80%", "ans-<br>wered", "right of<br>these", "correct<br>“unknown”")
    shown = [s for s in MAIN if s != "single_hypothesis"]
    rows = [[label(s), *(pct(run, s, k, part) for part, _ in TYPES for k in keys)] for s in shown]
    groups = [(name, len(keys)) for _, name in TYPES]
    return table(["", *(list(short_) * len(TYPES))], rows, groups, best=[1, 5, 9], kind="many")


def first_test():
    """What the first version reached in its own held-out run."""
    runs = ("heldout_3rscan", "heldout_synthetic")
    rows = []
    for s in FOUR:
        cells = ["<b>Ours</b>" if s == "ours" else PLAIN[s]]
        for r in runs:
            ahead = "–" if s == "ours" else short(RUNS / r / "compare.txt", s)
            cells += [pct(r, s, "accuracy_at_80"), ahead]
        rows.append(cells)
    groups = [("20 real rooms", 2), ("16 synthetic rooms", 2)]
    return table(["", *(["at 80%", "ours ahead"] * 2)], rows, groups, kind="many")


def with_looks():
    """Colour against learned features, for the two maps and for ours."""
    head = ["Right at 80% coverage", "colours", "DINOv2", "gain", "ours, as submitted, ahead of it"]
    rows = []
    for s in ("ours", "persistence_map", "greedy_map"):
        gap = looks_gap(f"{s}_features", s).replace(" points", "")
        ahead = "–" if s == "ours" else looks_gap("ours", f"{s}_features").replace(" points", "")
        at = [cell(LOOKS, "At 80%", System=name) for name in (s, f"{s}_features")]
        rows.append([label(s), *at, gap, ahead])
    return table(head, rows)


def fitted():
    """The fitted weights of the three sums of the matching, real and synthetic."""
    words = {
        "bias": "Start",
        "cover_most": "Overlap, larger share",
        "cover_least": "Overlap, smaller share",
        "gap": "Gap between them, m",
        "center": "Distance, m",
        "away": "Distance, log(d / 10 cm)",
        "left": "Old place empty (0 or 1)",
        "color": "Unlike colours (0 to 1)",
        "base": "Height above floor, m",
        "height": "Height, log",
        "footprint": "Length and width, logs",
    }
    kinds = {"piece": "Same visit", "still": "Still there", "moved": "Moved"}
    tiers = {t: json.loads(read(f"configs/identity_{t}.json")) for t in ("3rscan", "synthetic")}
    value = lambda v: f"{v:.2f}".replace("-", "−")  # noqa: E731
    rows = []
    for key, name in words.items():
        cells = [name]
        for kind in kinds:
            names = (*FEATURES[kind], "bias")
            for t in tiers.values():
                cells.append(value(t[kind][names.index(key)]) if key in names else "")
        rows.append(cells)
    head = ["What is compared", *(["real", "synth."] * 3)]
    return table(head, rows, [(name, 2) for name in kinds.values()], kind="many")


def fitted_numbers(sums=False):
    """25: how many numbers the matching has learned, the same for both kinds of room. With `sums`,
    only those of the three sums, which stand in the table."""
    left_out = ("new", "box") if sums else ()
    many = {
        sum(
            len(v)
            for k, v in json.loads(read(f"configs/identity_{t}.json")).items()
            if k not in left_out
        )
        for t in ("3rscan", "synthetic")
    }
    (number,) = many
    return number


def beside(kind, which):
    """'0.67 and 0.58': a fitted number that is not in the table, for real and synthetic rooms."""
    values = [
        json.loads(read(f"configs/identity_{t}.json"))[kind][which] for t in ("3rscan", "synthetic")
    ]
    return " and ".join(f"{v:.2f}".replace("-", "−") for v in values)


def fewer(rooms):
    """How far the correct “unknown” of the second version is below that of the first when both
    give the same number of answers."""
    held = "As many answers as the first version gave"
    text = cell(CLEAN / "per_type.txt", "Correct 'unknown'", held, Tier=rooms)
    middle, low, high = (-float(v) for v in re.findall(r"[+-]\d+\.\d+", text))
    return f"{middle:.1f} points ({high:.1f} to {low:.1f})".replace("-", "−")


def centimetres(run):
    """How far the centre given for "last seen" typically is from the true one."""
    return f"{100 * metric(run, 'ours', 'position_median', 'last_seen'):.0f}"


def reproduction():
    """The published numbers of Living Scenes and mine, side by side."""
    saved = "runs/repro_flyingshapes/check.txt"
    paper = re.search(r"paper +instance (\S+) +scene @50 (\S+) +@75 (\S+) +@100 (\S+)", read(saved))
    mine = re.search(
        r"greedy +instance recall (\S+) +scene recall @25: \S+ @50: (\S+) @75: (\S+) @100: (\S+)",
        read("runs/repro_flyingshapes/output.txt"),
    )
    if paper.groups() != mine.groups():
        raise SystemExit("FAILED: the reproduced numbers are not the published ones")
    head = ["", "Instance recall", *(f"Pairs with recall ≥ {n}%" for n in (50, 75, 100))]
    rows = [["Published", *(f"{v}%" for v in paper.groups())]]
    rows.append(["<b>Reproduced</b>", *(f"<b>{v}%</b>" for v in mine.groups())])
    return table(head, rows)


# -- tables in words -------------------------------------------------------------------------


def in_words(head, rows, widths=()):
    """A table of texts, all to the left. `widths`: of the first columns, in mm."""
    sizes = [f' style="width:{w}mm"' for w in widths] + [""] * (len(head) - len(widths))
    top = "".join(f"<th{size}>{cell_}</th>" for size, cell_ in zip(sizes, head, strict=True))
    body = "".join(
        f"<tr{' class=ours' if r[0] == '<b>Ours</b>' else ''}>"
        + "".join(f"<td>{cell_}</td>" for cell_ in r)
        + "</tr>"
        for r in rows
    )
    return f'<table class="words"><tr>{top}</tr>{body}</table>'


def criteria():
    code = "<code>{}</code>"
    return in_words(
        ["Criterion", "What this work shows", "Section", "Check it without a GPU"],
        [
            (
                "<b>Research depth</b>",
                "A result reproduced to the last digit, an assumption that breaks, three rules",
                "2",
                code.format("repro/living_scenes/README.md"),
            ),
            (
                "<b>System design</b>",
                "Architecture, matching space and spatial rules, drawn with real numbers",
                "4",
                code.format("psm explain") + ", " + code.format("psm serve"),
            ),
            (
                "<b>Evaluation rigor</b>",
                "Three tests in unseen rooms, each run once; accuracy at equal coverage",
                "3, 5, 6, 7",
                code.format("report/records.py check"),
            ),
            (
                "<b>Reproducibility</b>",
                "A small replay, one question with its pictures, all tables from saved records",
                "10",
                code.format("psm replay --small"),
            ),
            (
                "<b>Bonus</b>",
                "Look-alikes swapped after short and long gaps; a match that is overturned",
                "9",
                code.format("psm overturn"),
            ),
        ],
        (25, 97, 17),
    )


def survey():
    head = ["Work", "Identity from", "When an object is not seen", "Can decline?"]
    head.append("What this work takes from it")
    return in_words(
        head,
        [
            (
                "Living Scenes (2024) [1]",
                "Learned shape",
                "“Removed or added”",
                "No",
                "The result reproduced below, and the assumption put to the test",
            ),
            (
                "ConceptGraphs (2023) [2]",
                "Overlap and semantic features",
                "Assumed still there",
                "No",
                "Its matching rule, as a rival",
            ),
            (
                "Out of Sight, Not Out of Mind (2025) [3]",
                "Distance and looks",
                "Keeps the last position",
                "No",
                "To keep what is out of sight, but not to trust it equally",
            ),
            (
                "Khronos (2024) [4]",
                "Geometry; moved objects not re-linked",
                "Checks whether a ray passed through the old spot",
                "State only",
                "To look through an old place with depth",
            ),
            (
                "HiPer (2026) [5]",
                "Looks and distance",
                "Doubted only if the spot was visible",
                "A probability",
                "Its matching rule and its fading belief, as the strongest rival",
            ),
            (
                "SafeVantage (2026) [6]",
                "Category, not identity",
                "“No evidence” kept apart from “evidence of absence”",
                "Yes",
                "To keep these two apart, for single objects",
            ),
        ],
        (31, 30, 39, 18),
    )


def systems():
    return in_words(
        ["System", "Who is it?", "Where is it?"],
        [
            (
                "Latest view (required)",
                "Compares the asked box with the boxes of the newest picture only: colours, size, "
                "distance",
                "Only what the newest picture shows",
            ),
            (
                "Last sighting (required)",
                "Each new box goes to the nearest stored object, one to one, or starts a new one. "
                "Never revised",
                "The last position, believed 10% less with every visit",
            ),
            (
                "ConceptGraphs-style map",
                "Each box goes to the object it overlaps and resembles most, or starts a new one. "
                "Never revised",
                "The merged surface of all its boxes. Nothing is ever removed",
            ),
            (
                "HiPer-style map",
                "Visit by visit, places are matched one to one by colours and distance. Never "
                "revised by later visits",
                "Belief falls with every visit and whenever depth passes through the place; below "
                "one half the object leaves the map",
            ),
            ("Ours, one explanation", "As ours, but only the best explanation is kept", "As ours"),
            (
                "<b>Ours</b>",
                "Up to 100 explanations over all visits, built again for every question",
                "In view now, remembered, or seen empty",
            ),
        ],
        (37, 74),
    )


def relations():
    return in_words(
        ["Relation", "What is compared", "Ruled out if"],
        [
            ("Same visit", "Overlap, gap, height, colours", "one picture has a box for each"),
            (
                "Still there",
                "Overlap, distance, height, colours, size",
                "the place was seen empty in between",
            ),
            ("Moved", "Colours, size, height, how far, old place seen empty", "–"),
        ],
        (17, 36),
    )


def evidence():
    """The question of the assignment: what warrants updating an identity or a location?"""
    return in_words(
        ["What the camera sees", "Identity: who is it?", "Location: where is it?"],
        [
            (
                "Boxes of one visit on one surface",
                "One place, one object",
                "More exact with every picture",
            ),
            ("Two boxes in one picture", "Two objects, for certain", "–"),
            (
                "A similar thing at the old place, later",
                "Most likely the same object",
                "In view now",
            ),
            (
                "A similar thing somewhere else",
                "The same one, moved, or another: both stay open",
                "The old place is doubted until this is settled",
            ),
            (
                "Depth passes through the old place",
                "A similar thing elsewhere is now likelier the same",
                "Seen empty: no longer given as its location",
            ),
            (
                "Old place hidden, or only the box missing",
                "Nothing changes",
                "Remembered: still given, with less confidence",
            ),
            ("Only boxes cut off by the picture’s edge", "Size counts as a lower limit", "–"),
        ],
        (57, 67),
    )


def real_failures():
    notes, name = REAL_MORE / "notes.txt", "<code>rio_fresh_{}</code>"
    apart = seen("1.2 m", notes, "t=0 to 204: 1.17 m from A's first true place, 0.00 m from B's")
    boxes = seen("142 and 39 boxes", notes, "boxes really of 142 o6 (cabinet), 39 o10 (armchair)")
    single = (
        "visit 2, boxes really of 1 o7 (kitchen cabinet); seen 1.53 m from A's first true place"
    )
    single = seen("a single box", notes, single)
    near = "visit 1, boxes really of 10 o9 (chair); seen 0.59 m from A's first true place"
    near = seen("0.59 m", notes, near)
    return in_words(
        ["Kind", "Question", "What happened"],
        [
            (
                "Identity swap",
                name.format("09_q017"),
                f"A cabinet and an armchair {apart} apart were taken for one place for good "
                f"({boxes})",
            ),
            (
                "Outdated location",
                name.format("02_q027"),
                f"A chair was gone; {single} of a kitchen cabinet near its old place was taken "
                "for it",
            ),
            (
                "Cannot be settled",
                name.format("03_q033"),
                f"A piece of furniture was gone; a chair {near} from its old place was taken "
                "for it",
            ),
            (
                "Needless “unknown”",
                name.format("16_q006"),
                "An oven front and a stool: size and colour alone were not enough, “different” "
                "stayed a best guess",
            ),
        ],
        (28, 26),
    )


def commands():
    code = "<code>{}</code>"
    return in_words(
        ["Command", "What it does"],
        [
            (code.format("uv sync --locked"), "Installs the pinned packages"),
            (
                code.format("uv run psm replay --small"),
                "Runs a small clip again and compares every answer and the results table",
            ),
            (
                code.format("uv run python robot/replay.py"),
                "The same with real pictures, from a small clip of the robot’s kitchen",
            ),
            (
                code.format("uv run psm explain syn_dev_00_q015 --data data_small --run "
                "data_small/expected"),
                "Replays one question from nothing and draws the pictures its answer rests on",
            ),
            (
                code.format("uv run python report/records.py check"),
                "Writes the results tables of all main runs again, with their intervals",
            ),
        ],
        (84,),
    )  # fmt: skip


def limits():
    kinds = hint("knows_kind", "Minus ours")
    second = [limit("3rscan", "correct 'unknown'", k) for k in ("Old limit", "New limits")]
    ceiling = trial("Ceiling: one box per thing, grouped by the truth", "At 80%")
    moved = [
        cell(ROBOT_CUES, "Places", "| Rooms | The thing", Rooms=r, **{"The thing": "has moved"})
        for r in ("Real 3RScan, 12 development rooms", "Robot, two rooms")
    ]
    low, high = (re.search(r"(\d+%)", v)[1] for v in moved)
    return in_words(
        ["Limit", "What was measured", "Next step"],
        [
            (
                "<b>Boxes from labels.</b> The main results use them, with noise and misses added",
                f"With OWLv2 {ours_with('detector', 'At 80%')} instead of "
                f"{ours_with('usual', 'At 80%')}; with the boxes grouped rightly {ceiling}",
                "Outlines instead of boxes, and “A is a part of B”",
            ),
            (
                "<b>Weights belong to a kind of room.</b> How much is carried around differs",
                f"{low} of what is found again had moved in 3RScan, {high} in the robot’s rooms",
                "Estimate this share from the visits seen so far, and let the weights follow it",
            ),
            (
                "<b>Looks are colours and size only,</b> no kinds and no learned features",
                f"Knowing kinds: {kinds} on 3RScan. DINOv2: a gain only in the robot’s rooms",
                "A learned look as one more part of the sum, fitted with the others",
            ),
            (
                "<b>One threshold for three types of question.</b> “Left or right” gets the "
                "boldest answers",
                f"A second limit raises correct “unknown” from {second[0]} to {second[1]}% on real "
                "development rooms",
                "Confidence in whether the pictures can settle a question, tested in new rooms",
            ),
            (
                "<b>Few rooms:</b> 36 in the final test and two with a robot",
                "All intervals come from drawing whole rooms again; they cover the choice of rooms",
                "More recordings with people at work, a clock, and several cameras",
            ),
        ],
        (58, 66),
    )


# -- drawings: drawings.py draws, these gather the values ------------------------------------

ON_MAP = {0: ("A", 1), 1: ("rack", 0), 2: ("C", 1), 4: ("D", -1), 5: ("box", 0)}
ON_MAP |= {6: ("E", 1), 7: ("B", 1), 8: ("A", 1)}  # place number -> name, side it stands on
B_CAN_BE = {"2": "C", "0": "A", "4": "D", "new": "new", "1": "rack"}


def content(name):
    """A picture of report/figures as text, to be put into a page."""
    path = HERE / "figures" / name if "/" not in name else Path(name)
    kind = "jpeg" if path.suffix == ".jpg" else "png"
    return f"data:image/{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


def compared_with_b():
    """Log-odds of B with the bins of the first visit, for the small drawings."""
    places = moments()[0]["places"]
    return [
        (name, places[i]["to_b"]["odds"]) for i, name in ((0, "A"), (2, "C"), (4, "D"), (3, "E"))
    ]


def three_stories():
    """Three explanations as links (earlier place, later place), with their weight in the end."""
    links = {"2": [(0, 0), (1, 1)], "4": [(0, 0), (2, 1)], "0": [(0, 1)]}
    return [(b_is(1, key), found) for key, found in links.items()]


def idea():
    photos = [content("see_color.jpg"), content("see_depth.jpg")]
    return drawings.idea(photos, compared_with_b(), three_stories())


def architecture():
    names = [f"time_{i}" for i in range(1, 9)] + ["see_color", "see_depth", "kept_depth"]
    pictures = {n: content(f"{n}.jpg") for n in names}
    return drawings.architecture(pictures, compared_with_b(), three_stories())


def explanations():
    """The three explanations, before and after the camera has looked at A's old place."""
    kinds = (("2", "C has moved", "C"), ("4", "D has moved", "D"), ("0", "A has moved", "A"))
    rows = []
    for key, title, moved in kinds:
        links = [(moved, "B", "moved")] + ([("A", "?", "stayed")] if moved != "A" else [])
        rows.append((title, links, b_is(0, key), b_is(1, key)))
    return drawings.explanations(rows)


def asked():
    """One real question of each type, as answered in the test on the robot's recordings."""
    said = [json.loads(x) for x in read(ROBOT["main"] / "predictions_ours.jsonl").splitlines()]
    said = {a["query_id"]: a for a in said}
    known = [json.loads(x) for x in read(ROBOT["main"] / "queries.jsonl").splitlines()]
    known = {q["query_id"]: q for q in known}

    def picture_of(frame):
        visit, number = re.search(r"_v(\d+)_(\d+)$", frame).groups()
        return f"visit {int(visit) + 1}, picture {int(number)}"

    out = []
    for name, i, words in (
        ("same", "robot_kitchen_q034", "Do A and B show the same object?"),
        ("side", "robot_kitchen_q040", "Is A left or right of B now?"),
        ("seen", "robot_kitchen_q110", "Where and when was A last seen?"),
    ):
        a, q, value = said[i], known[i], said[i]["value"]
        below = [f"A: {picture_of(q['box_a']['frame_id'])}"]
        rows = [("Because", WHY[a["reason"]])]
        if isinstance(value, dict):
            x, y, _ = value["position"]
            below.append(f"answer: {picture_of(value['frame_id'])}")
            rows = [("When", f"{value['t']:.0f} s, asked at {q['t']:.0f} s")]
            value = f"x {x:.2f} m, y {y:.2f} m".replace("-", "−")
        else:
            below.append(f"B: {picture_of(q['box_b']['frame_id'])}")
        if name == "same":
            rows = [("Because", "their places are linked")]
        rows.append(("Proof", f"{len(a['evidence'])} pictures, named by ID"))
        pictures = [content(f"ask_{name}_{k}.jpg") for k in (1, 2)]
        out.append((words, pictures, below, value, f"{a['confidence']:.1%} sure", rows))
    return drawings.asked(out)


def empty_but_there(more):
    """'0 of 4': objects still at a place that ours calls seen empty, in one held-out test."""
    found = {"System": "ours", "Status": "refuted"}
    return f"{cell(more / 'places.txt', 'there', **found)} of " + cell(
        more / "places.txt", "Places", **found
    )


def emptied_before():
    """'4 of 27': the same on the real rooms used before, in the first test (first version) and in
    development (final version). Places whose truth was not recorded do not count."""
    still = known = 0
    for path in (RUNS / "heldout_3rscan_extra/places.txt", FACTS / "places_3rscan.txt"):
        row = next(r for r in rows_of(path) if (r["System"], r["Status"]) == ("ours", "refuted"))
        still += int(row["there"])
        known += int(row["there"]) + int(row["elsewhere or gone"])
    return f"{still} of {known}"


def road():
    """The work step by step, with what came out of each step."""
    before, after = (
        float(by_case_value(path / "extra_synthetic.txt", "moved", "ours").rstrip("%"))
        for path in (MORE, CLEAN)
    )
    real, synthetic = (pct(r, "ours", "accuracy_at_80") for r in (REAL, SYNTHETIC))
    steps = (
        (
            "Read",
            "13 published systems, compared|by what they do with a thing|that is out of sight",
        ),
        (
            "Reproduce",
            "Living Scenes, Table 2: all four|published numbers matched to|the last digit",
        ),
        (
            "Question",
            f"“not matched” means “gone”?|Of {gone('all')} unmatched objects {gone('gone')}|were "
            "shown to be gone",
        ),
        (
            "Build, freeze",
            "first version: places, up to 100|explanations, and “unknown”|as an answer",
        ),
        (
            "First test",
            "36 unseen rooms, run once:|first on real rooms, level with|the best on synthetic ones",
        ),
        (
            "Repair, freeze",
            f"weights fitted on the real choice:|moved objects {before:.0f}% → {after:.0f}% right|"
            "(synthetic, development)",
        ),
        (
            "Second test",
            f"36 new rooms, run once: {real}|(real) and {synthetic} (synthetic),|first on both",
        ),
        (
            "Robot test",
            "a real kitchen and living area,|run once with the frozen|method, then explained",
        ),
    )
    places = ("§2", "§2", "§2", "§3, 4", "§5", "§5", "§6", "§7")
    return drawings.road([(*step, place) for step, place in zip(steps, places, strict=True)])


def rules():
    path = CLEAN / "ablation_synthetic.txt"
    gain = lead(path, "fitted_on_pairs")
    found = RUNS / "repro_3rscan/output.txt"
    first = seen("38 of 143", found, "matched to something else anyway: 26.57% (38 of 143)")
    still = seen("53 of 137", found, "not removed: 38.69% (53 of 137)")
    unseen = seen("61 of 137", found, "(61 of 137)")
    return drawings.rules(
        [
            (
                (first, "objects that were not there|were matched to another one"),
                ("“New” is an option", "every match competes|with “a new object”"),
                ("Cost of a new object", "fitted on the real choice|among all earlier places"),
                (f"+{gain.split(' (')[0]}", f"synthetic development rooms|({gain.split('(')[1]}"),
            ),
            (
                (still, "objects without a match were|still in the room"),
                ("Unmatched ≠ removed", "only “not seen again”,|until it is proven"),
                ("Three states of a place", "in view now, remembered,|seen empty"),
                (
                    there(REAL_MORE, "remembered"),
                    "of the “remembered” places|still hold it (real rooms)",
                ),
            ),
            (
                (unseen, "old places had not been|looked at again"),
                ("Only depth proves it", "a later picture must look|through the old place"),
                ("Stored depth", "every 4th row and column,|to look again at old places"),
                (
                    f"{empty_but_there(REAL_MORE)}, {empty_but_there(SYNTHETIC_MORE)}",
                    "“seen empty” places still held it|(real, then synthetic rooms)",
                ),
            ),
        ]
    )  # fmt: skip


def rooms():
    rows = [("Real rooms", "3RScan", (12, 20, 20)), ("Synthetic", "rendered", (16, 16, 16))]
    for n, run in ((12, DEV["3rscan"]), (20, "heldout_3rscan"), (20, REAL)):
        seen("", RUNS / run / "table.md", f"{n} rooms")
    for run in (DEV["synthetic"], "heldout_synthetic", SYNTHETIC):
        seen("", RUNS / run / "table.md", "16 rooms")
    rows.append(("Robot’s rooms", "ObChange", (0, 0, 2)))
    heads = [("Development", "build and tune"), ("First test", "version 1, once")]
    return drawings.rooms(rows, [*heads, ("Final test", "version 2, once")])


def states():
    """What a reported state is worth: is the object really there when the question is asked?"""
    rows = []
    for state, key, title in (
        ("now", "observed_now", "In view now"),
        ("remembered", "remembered", "Remembered"),
        ("empty", "refuted", "Seen empty"),
    ):
        cells = [there(more, key) for more in (REAL_MORE, SYNTHETIC_MORE)]
        rows.append((state, title, *((f"{100 * share(c):.0f}%", share(c)) for c in cells)))
    return drawings.states(rows)


def data():
    """The three kinds of rooms, with a picture of each."""
    cards = (
        (
            f"<svg viewBox{drawings.plan().split('<svg viewBox', 1)[1]}",
            "<b>Real rooms: 3RScan [7].</b> Scanned several times, with furniture moved, removed "
            "or added in between. Real colour, depth and pose; boxes from the labels, with noise "
            "and misses added.",
        ),
        (
            cut("room_test.jpg", (0, 0.16, 1, 0.867)),
            "<b>Synthetic rooms.</b> Bins, boxes and racks, three visits, exact truth. "
            "Look-alikes, swaps and removals on purpose; every pose has an error. New layouts, "
            "shapes, colours and textures in each test.",
        ),
        (
            cut("room_robot.jpg", (0, 0.16, 1, 0.867)),
            "<b>A robot’s rooms: ObChange [10].</b> A robot passes a kitchen and a living area "
            "five times; in between somebody moves small things. Real clock, and the pose as the "
            "robot itself knew it.",
        ),
    )
    cells = "".join(
        f'<div class="card">{picture_}<p>{words}</p></div>' for picture_, words in cards
    )
    return f'<div class="g3">{cells}</div>'


def future():
    return drawings.future(
        [
            ("later pictures as recorded", ("6", "7", "8", "9")),
            ("their content changed", ("!", "!", "!", "!")),
            ("their order shuffled", ("8", "6", "9", "7")),
            ("deleted", ("", "", "", "")),
        ]
    )


def chance():
    """The question "where was A last seen?" at the two moments of the example."""
    rows, curves = [], json.loads(read("configs/decision_synthetic.json"))["ours"]
    limit_ = curves["threshold"]
    for m, when in zip(
        moments(), ("A’s old place is|not in view", "a bin stands at|A’s old place"), strict=True
    ):
        s = m["last_seen"]
        together = s["share"] * s["box"] * s["doubt"]
        given = s["calibrated"] >= s["threshold"]
        cells = [f"{100 * v:.0f}%" for v in (s["share"], s["box"])]
        cells += [f"{s['doubt']:.2f}" if s["doubt"] < 1 else "1"]
        cells += [f"{100 * v:.0f}%" for v in (together, s["calibrated"])]
        rows.append((when, *cells, "x, y, t" if given else "unknown", given))
    way = [
        (c / 100, calibrated(curves["curves"], "last_seen", "last_stay", c / 100))
        for c in range(1, 100)
    ]
    return drawings.chance(rows, way, limit_)


def side(gap=0.18, first=0.12, second=0.10):
    """An invented pair of places, to show how a distance and two errors become a chance."""
    p = 0.5 * (1 + erf(gap / hypot(first, second) / sqrt(2)))
    return drawings.side(gap, first, second, f"{100 * p:.0f}%")


def compared():
    """B against every place of the first visit, input by input."""
    rows = [(7, "B"), (0, "A"), (2, "C"), (4, "D"), (3, "E"), (1, "rack")]
    size = ["height", "footprint", "base"]
    terms = {"start": ["bias"], "colours": ["color"], "size,|height": size}
    return drawings.compared(
        moments()[0], rows, terms | {"how|far": ["away"], "place|empty": ["left"]}
    )


def inside():
    """The example from above at both moments: places, what B can be, and the answers."""
    found, answers = moments(), []
    for n in (0, 1):
        ask = lambda q, column, n=n: example(q, n, column)  # noqa: E731
        last = ask("Where and when was A last seen?", "Answer")
        if last != "unknown":
            last = ask("Where and when was A last seen?", "Places").removeprefix("A ")
        rows = [("Same as A?", "Same object?", None)]
        rows += [("A left or right of B?", "Is A left or right of B now?", None)]
        rows += [("A last seen?", "Where and when was A last seen?", last)]
        answers.append([(w, a or ask(q, "Answer"), ask(q, "Confidence")) for w, q, a in rows])
    titles = [f"{found[0]['t'] % 1000:.1f} seconds into visit 2", f"{example_gap()} seconds later"]
    words = [
        "A’s old place is not in view, C’s old place is empty",
        "A bin stands at A’s old place",
    ]
    return drawings.inside(found, [ON_MAP, ON_MAP], titles, words, B_CAN_BE, answers)


def space():
    """How well colours, learned features and all evidence tell objects apart, real rooms."""
    found = json.loads(read(FACTS / "space.json"))
    apart = lambda k: [(found[k]["edges"][0], "far apart"), (found[k]["edges"][-1], "alike")]  # noqa: E731
    low = found["all"]["edges"][0]
    ticks = [(low, f"{low:.0f} or less".replace("-", "−")), (0, "0"), (5, "+5")]
    looks = (
        "Learned features alone",
        "DINOv2: tested, not used",
        found["learned"],
        apart("learned"),
    )
    return drawings.space(
        [
            ("Colours alone", "distance of the 29 shares", found["colour"], apart("colour")),
            looks,
            ("All evidence", "log-odds of the submitted method", found["all"], ticks),
        ]
    )


# -- charts: charts.py draws, these gather the values ----------------------------------------

CASE = {
    "moved": "Moved",
    "appeared": "Appeared",
    "removed": "Removed",
    "look_alike": "Look-alike in the room",
    "missed_detection": "Missed detection",
    "camera_motion": "Camera has moved on",
}


def ranking():
    """The main result: both kinds of rooms of the second test, at 80% coverage."""
    panels = []
    for name, run in (("Real rooms", REAL), ("Synthetic rooms", SYNTHETIC)):
        shares = {}
        for s in (*FOUR, "latest_view"):
            most = f"has a guess for only {pct(run, s, 'max_coverage')}"
            shares[s] = metric(run, s, "accuracy_at_80") or most
        leads = {s: short(RUNS / run / "compare.txt", s) for s in FOUR[1:]}
        many = re.search(r"(\d+) rooms", read(RUNS / run / "table.md"))[1]
        panels.append((f"{name}: {many} rooms, {count(run):,} questions", shares, leads))
    return charts.ranking(panels, {s: NAMES[s] for s in (*FOUR, "latest_view")})


def gone(what):
    """Objects that the published matcher left unmatched on real rooms: all of them, those still in
    the room, those whose old place was never looked at, and those shown to be gone."""
    text = read(RUNS / "repro_3rscan/output.txt").split("== hungarian matching ==")[0]
    whole = int(re.search(r"old place never looked at: \S+ \(\d+ of (\d+)\)", text)[1])
    count_of = lambda words: int(re.search(rf"{words}: \S+ \((\d+) of {whole}\)", text)[1])  # noqa: E731
    empty = count_of("not in the scan, old place empty")
    return {
        "all": whole,
        "still": count_of("still in the later scan, so not removed"),
        "unseen": count_of("not in the scan, old place never looked at"),
        "gone": count_of("listed as removed") + empty,
    }[what]


def unmatched():
    """What had become of these objects, as one bar."""
    still, unseen, away = gone("still"), gone("unseen"), gone("gone")
    return charts.segments(
        [
            ("still in the room", still, "#b45309", "white"),
            ("old place never looked at", unseen, "#d5d9e0", charts.INK),
            ("cannot be told", gone("all") - still - unseen - away, "#eceef2", charts.INK),
            ("shown to be gone", away, charts.COLORS["ours"], "white"),
        ]
    )


def tally():
    """What the questions of the final test contain, as a share of all."""
    shares = []
    for run in (REAL, SYNTHETIC):
        asked_ = [json.loads(x) for x in read(RUNS / run / "queries.jsonl").splitlines()]
        tags = Counter(tag for q in asked_ for tag in q["case_tags"])
        cannot = metric(run, "ours", "unanswerable_share")
        shares.append({k: tags[k] / len(asked_) for k in CASE} | {"unsettled": cannot})
    names = CASE | {"unsettled": "Nobody could know"}
    if not all(v for tier in shares for v in tier.values()):
        raise SystemExit("FAILED: a case in the figure of the questions has no questions")
    rows = [(names[k], shares[0][k], shares[1][k]) for k in names]
    return charts.pairs(rows, ("real rooms", "synthetic rooms"), ("#334155", "#9fb0c6"))


def versions():
    """The two versions of our method on the same development questions."""
    panels = []
    for name, tier in (("Real rooms", "3rscan"), ("Synthetic rooms", "synthetic")):
        old, new = OLD_DEV[tier], DEV[tier]
        extra = [path / f"extra_{tier}.txt" for path in (MORE, CLEAN)]
        moved = [share(by_case_value(p, "moved", "ours")) for p in extra]
        value = lambda key, runs=(old, new): [metric(r, "ours", key) for r in runs]  # noqa: E731
        rows = [("Right at 80% coverage", *value("accuracy_at_80"))]
        rows += [("… on moved objects", *moved), ("Questions answered", *value("coverage"))]
        rows += [("Right when answering", *value("selective_accuracy"))]
        panels.append((name, rows))
    return charts.moves(panels, 30, 100)


def forest():
    """Points at 80% coverage lost when a part is taken out, with 95% intervals."""
    order = ["fitted_on_pairs", "single_hypothesis", "no_answerability", "one_hop", "no_outlines"]
    order += ["no_calibration", "no_visibility", "sizes_as_measured", "no_position_spread"]
    panels = []
    for name, tier in (("Real rooms", "3rscan"), ("Synthetic rooms", "synthetic")):
        rows = rows_of(CLEAN / f"ablation_{tier}.txt")
        found = {r["Other system"]: r["Difference, points"] for r in rows}
        shown = []
        for part in order:
            words = "Several explanations" if part == "single_hypothesis" else NAMES[part]
            values = [float(v) for v in re.findall(r"[+-]?\d+\.\d+", found[part])]
            shown.append((words, *values, found[part]))
        if tier == "3rscan":
            told = cell(
                CLEAN / "not_told_3rscan.txt", "Difference, points", **{"Other system": "ours"}
            )
            mid, low, high = (-float(v) for v in re.findall(r"[+-]?\d+\.\d+", told))
            words = f"{mid:+.1f} ({high:+.1f} to {low:+.1f})"
            shown.append((NAMES["told"], mid, high, low, words))
        else:
            shown.append((NAMES["told"], None, 0, 0, "does not apply"))
        panels.append((name, [(*r[:4], r[4].replace("-", "−")) for r in shown]))
    return charts.intervals(panels, -5, 15, 5, left=178)


def curve(rows):
    """Coverage and share of right answers when the surest guesses are given first."""
    given = sorted((r for r in rows if r.has_guess), key=lambda r: -r.confidence)
    level = np.array([r.confidence for r in given])
    right = np.cumsum([r.correct for r in given])
    ends = np.append(np.flatnonzero(np.diff(level)), len(given) - 1)  # ties are given together
    return (ends + 1) / len(rows), right[ends] / (ends + 1)


def curves():
    parts = (coverage_plot(REAL, "Real rooms"), coverage_plot(SYNTHETIC, "Synthetic rooms"))
    return f'<div class="three">{"".join(parts)}{reliability_plot()}</div>{legend()}'


def coverage_plot(run, title):
    judged = load(RUNS / run)
    return charts.curves(title, {s: curve(judged[s]) for s in charts.COLORS})


def reliability_plot(groups=8):
    """Ours: is a confidence of 90% right in 90% of the cases? Groups of equal size."""
    found = {}
    for name, run, style in (
        ("real", REAL, ""),
        ("synthetic", SYNTHETIC, 'stroke-dasharray="4 3"'),
    ):
        given = sorted((r.confidence, r.correct) for r in load(RUNS / run)["ours"] if r.has_guess)
        parts = np.array_split(np.array(given, dtype=float), groups)
        found[name] = (style, [p[:, 0].mean() for p in parts], [p[:, 1].mean() for p in parts])
    return charts.reliability("Ours: is confidence true?", found)


def fates():
    """What became of all questions of the final test, at each system's own threshold."""
    kinds = {
        "good": ("#15803d", "right, or a correct “unknown”"),
        "none": ("#d5d9e0", "“unknown”, though it can be settled"),
        "lucky": ("#e3a63b", "right by luck"),
        "wrong": ("#c02626", "wrong"),
    }
    panels = []
    for name, run in (("Real rooms", REAL), ("Synthetic rooms", SYNTHETIC)):
        judged = load(RUNS / run)
        for can, words in ((True, "can be settled"), (False, "nobody could know")):
            shares, rows = {}, []
            for s in FOUR:
                rows = [r for r in judged[s] if r.supported == can]
                right = sum(r.answered and r.correct for r in rows)
                wrong = sum(r.answered and not r.correct for r in rows)
                rest = len(rows) - right - wrong
                parts = [("good", right), ("none", rest), ("wrong", wrong)]
                if not can:
                    parts = [("good", rest), ("lucky", right), ("wrong", wrong)]
                shares[s] = [(kind, n / len(rows)) for kind, n in parts]
            panels.append((name, f"{len(rows)} {words}", shares))
    return charts.fates(panels, PLAIN, kinds)


def by_case():
    """All four systems at 80% coverage, by what the question involves."""
    panels, names = [], CASE | {"no_look_alike": "No look-alike"}
    for name, folder in (("Real rooms", REAL_MORE), ("Synthetic rooms", SYNTHETIC_MORE)):
        rows = []
        cases = rows_of(folder / "extra.txt", "## Accuracy at 80% coverage by case")
        at = 1 + next(i for i, r in enumerate(cases) if r["Case"] == "look_alike")
        for r in [*cases[:at], *rows_of(folder / "no_look_alike.txt"), *cases[at:]]:
            shares = {s: share(r[s]) for s in FOUR if r[s] != "-"}
            gap = r["ours minus persistence_map"]
            words = "–" if "nan" in gap else points(gap).replace(" points", "")
            rows.append((names[r["Case"]], shares, words))
        panels.append((name, rows))
    return charts.dots(panels, 20, 100, "ours − HiPer-style")


def over_time():
    """At 80% coverage by how long ago, and correct "unknown" at an equal share of answers."""
    panels = []
    steps = {
        "3rscan": ("same visit", "1 visit", "2 or more"),
        "synthetic": ("≤ 5 s", "> 5 s", "1 visit", "2+"),
    }
    for name, run, tier in (
        ("Real: time since seen", REAL, "3rscan"),
        ("Synthetic: time since seen", SYNTHETIC, "synthetic"),
    ):
        rows = rows_of(RUNS / run / "gap.txt")
        gaps = list(dict.fromkeys(r["Gap"] for r in rows))
        find = {(r["Gap"], r["System"]): share(r["At 80%"]) for r in rows}
        panels.append((name, steps[tier], {s: [find[g, s] for g in gaps] for s in FOUR}))
    for name, more in (
        ("Real: correct “unknown”", REAL_MORE),
        ("Synthetic: correct “unknown”", SYNTHETIC_MORE),
    ):
        rows = rows_of(more / "extra.txt", "## At an equal share of answers")
        find = {(r["Share answered"], r["System"]): share(r["Correct 'unknown'"]) for r in rows}
        parts = ("40%", "50%", "60%", "70%", "80%")
        panels.append((name, parts, {s: [find[k, s] for k in parts] for s in FOUR}))
    return charts.levels(panels, 20, 100, step=20, tall=96, told=1)


def noise_chart():
    """Accuracy at 80% coverage while the input gets worse, synthetic development rooms."""
    rows = rows_of(FACTS / "robustness_synthetic.txt")
    find = {(r["Input"], r["System"]): share(r["At 80%"]) for r in rows}
    usual = "as developed"
    shown = [
        ("Boxes missing", {"0%": "no missed boxes", "10%": usual, "25%": "25% missed boxes"}),
        ("Box edges off by", {"5%": usual, "10%": "box edges off by 10%"}),
        ("Error of the pose", {"1 cm": usual, "3 cm": "pose noise x3", "6 cm": "pose noise x6"}),
        ("Noise of the depth", {"×1": usual, "×3": "depth noise x3", "×6": "depth noise x6"}),
    ]
    shown[0][1]["40%"], shown[1][1]["20%"] = "40% missed boxes", "box edges off by 20%"
    panels = [
        (title, list(steps), {s: [find[k, s] for k in steps.values()] for s in FOUR})
        for title, steps in shown
    ]
    return charts.levels(panels, 60, 95, tall=92, close=14.5)


def detector_chart():
    """Accuracy at 80% coverage with three kinds of boxes."""
    rows = {(r["Boxes"], r["System"]): r for r in rows_of(DETECTOR, "| Boxes | System")}
    kinds = [("full", "boxes from labels"), ("hollow", "boxes of a detector")]
    kinds.append(("diamond", "the same, one box per thing"))
    order = ("usual", "detector", "single")
    found = [(s, PLAIN[s], [share(rows[b, s]["At 80%"]) for b in order]) for s in FOUR]
    return charts.shifts(kinds, found, 45, 85)


def slopes():
    """Best guesses right on the robot's recordings: as frozen, and with what was added after."""
    steps = ("as frozen", "weights from|the other room", "and a learned|look (DINOv2)")
    panels = []
    for room, name in (("kitchen", "Kitchen"), ("living", "Living area")):
        value = lambda s, k, room=room: int(robot(room, s, "right", k, "{}")) / 100  # noqa: E731
        found = {s: [value(s, k) for k in ("main", "refit", "looks")] for s in FOUR}
        panels.append((f"{name}: right of 120 questions", steps, found))
    return charts.levels(panels, 50, 100, tall=98, inset=34, unit="")


def carried():
    """How much of what is found on a later visit has been moved, in three kinds of rooms."""
    names = (("Real 3RScan, 12 development rooms", "3RScan rooms"),)
    names += (
        ("Synthetic, 16 development rooms", "synthetic rooms"),
        ("Robot, two rooms", "robot’s rooms"),
    )
    rows = []
    for key, name in names:
        text = cell(
            ROBOT_CUES, "Places", "| Rooms | The thing", Rooms=key, **{"The thing": "has moved"}
        )
        value = int(re.search(r"\((\d+)%\)", text)[1])
        color = charts.COLORS["persistence_map"] if "robot" in name else "#9fb0c6"
        rows.append((name, value, color, f"{value}%"))
    groups = [("Things found again that had been moved", 100, rows)]
    order = (
        ("By nearness only", "nearness alone", "#c9cfd8"),
        ("All evidence, as submitted", "all, weights as frozen", "#9fb0c6"),
        ("By colour only", "colours alone", "#c9cfd8"),
        (
            "All, weights from the other room",
            "all, weights from the other room",
            charts.COLORS["ours"],
        ),
        ("By a learned look only (DINOv2)", "a learned look alone (DINOv2)", "#c9cfd8"),
    )
    found = {r["Room"]: r for r in rows_of(ROBOT_MATCH)}
    whole = sum(int(r["Found again"]) for r in found.values())
    rows = []
    for column, name, color in order:
        value = sum(int(r[column]) for r in found.values())
        rows.append((name, value, color, f"{value} of {whole}"))
    groups.append((f"Best earlier match is the same thing ({whole} cases)", whole, rows))
    return charts.bars(groups, left=172)


def exchange_chart():
    """Look-alikes exchanged or half exchanged, at the same coverage: three tests side by side."""
    test, real = FACTS / "exchange_synthetic.txt", RUNS / REAL / "exchange.txt"
    panels = []
    for path, gap, name, where in (
        (test, "short", "After 2 to 10 seconds", "synthetic"),
        (test, "long", "After a new visit", "synthetic"),
        (real, "long", "After a new visit", "held-out real"),
    ):
        rows = rows_of(path, f"## {gap} gap, all pairs")
        at = next(k for k in rows[0] if k.startswith("Swapped at"))
        part = at.removeprefix("Swapped at ").removesuffix(" coverage")
        value = lambda s, k, p=path, g=gap: share(exchange_rate(p, g, s, k))  # noqa: E731
        many = re.search(rf"## {gap} gap, all pairs: (\d+) pairs", read(path))[1]
        found = {s: (value(s, "Swapped at"), value(s, "Half swapped")) for s in FOUR}
        panels.append(((name, f"{where}, {many} pairs, {part} linked"), found))
    most = max(a + b for _, found in panels for a, b in found.values())
    return charts.mistakes(panels, PLAIN, most)


def legend():
    return charts.legend(NAMES)


# -- figures, tables and the page itself -----------------------------------------------------


def numbers(kind):
    """The number of every figure or table, in the order in which they stand in the text."""
    names = re.findall(rf'\b{kind}\("(\w+)"', read(HERE / "report.html"))
    return {name: i for i, name in enumerate(dict.fromkeys(names), 1)}


def fig(name):
    return f"Figure&nbsp;{numbers('figure')[name]}"


def tab(name):
    return f"Table&nbsp;{numbers('titled')[name]}"


def figure(name, drawing, title, words=""):
    """A drawing with its number, what it shows in one line, and how to read it."""
    head = f'<p class="ft"><b>{fig(name)}.</b> {title}</p>'
    below = f"<figcaption>{words}</figcaption>" if words else ""
    return f"<figure>{head}{drawing}{below}</figure>"


def titled(name, content_, title, words=""):
    """The same for a table."""
    head = f'<p class="ft"><b>{tab(name)}.</b> {title}</p>'
    below = f'<p class="tn">{words}</p>' if words else ""
    return f'<div class="tab">{head}{content_}{below}</div>'


def image(name, more=""):
    return f'<img src="{content(name)}" {more}>'


def cut(name, box, more=""):
    """A part of a picture: left, top, right, bottom as shares of its size."""
    from io import BytesIO

    from PIL import Image

    whole = Image.open(HERE / "figures" / name if "/" not in name else name)
    part = whole.crop([round(v * whole.size[i % 2]) for i, v in enumerate(box)])
    file = BytesIO()
    part.save(file, "JPEG", quality=90, subsampling=0)
    data = base64.b64encode(file.getvalue()).decode()
    return f'<img src="data:image/jpeg;base64,{data}" {more}>'


def chip(question, time):
    """The answer of the example as a coloured label, with how sure it is."""
    answer, sure = (example(question, time, c) for c in ("Answer", "Confidence"))
    kind = "none" if answer == "unknown" else "given"
    return f'<span class="chip {kind}">{answer}</span> <span class="sure">{sure}</span>'


def teaser():
    """The example of page 1: three pictures, and the answers at two moments."""
    asked_ = (("Same object?", "Same object?"),)
    asked_ += (("A left or right of B?", "Is A left or right of B now?"),)
    answers = [
        "".join(f"<div class='ask'><span>{w}</span>{chip(q, time)}</div>" for w, q in asked_)
        for time in (0, 1)
    ]
    words = [
        "<b>Visit 1.</b> Bin A stands beside a rack.",
        "<b>Visit 2.</b> A bin, B, comes into view. Is it A? The place where A stood is not in "
        "view.",
        f"<b>{example_gap()} seconds later</b> two bins are in view, one of them where A stood.",
    ]
    cells = zip((1, 2, 3), words, ("", *answers), strict=True)
    return "".join(
        ["<div class='g3'>"]
        + [f"<div>{image(f'example_{i}.jpg')}<p class='c'>{w}</p>{a}</div>" for i, w, a in cells]
        + ["</div>"]
    )


def tiles(*found):
    """Large numbers with a few words below."""
    cells = "".join(f"<div><b>{big}</b><p>{words}</p></div>" for big, words in found)
    return f'<div class="tiles">{cells}</div>'


def strip(name, words):
    """A strip of pictures with its text at the right."""
    return f'<div class="strip">{image(name)}<p>{words}</p></div>'


def written():
    """The report with every {{ expression }} filled in, and the number of its pages.

    Every page gets a line of sections above, with the ones on it marked, and its number below."""
    fill = lambda m: str(eval(html.unescape(m[1].strip()), globals()))  # noqa: E731
    done = re.sub(r"\{\{(.+?)\}\}", fill, read(HERE / "report.html"), flags=re.S)
    start, *parts = re.split(r'(?=<section class="page)', done)
    known = re.findall(r'<h2 data-nav="([^"]+)"', done)
    out, open_ = [start], None
    for i, part in enumerate(parts, 1):
        here = re.findall(r'<h2 data-nav="([^"]+)"', part)
        starts = re.match(r"<section[^>]*>\s*<h2", part)
        marked = here if starts or open_ is None else [open_, *here]
        open_ = here[-1] if here else open_
        names = [f"<b>{n}</b>" if n in marked else f"<span>{n}</span>" for n in known]
        nav = f'<div class="nav">{"".join(names)}</div>' if i > 1 else ""
        foot = '<div class="foot"><span>Persistent spatial understanding across views</span>'
        foot += f"<span>{i} / {len(parts)}</span></div>"
        head, body = re.match(r"(<section[^>]*>)(.*)", part, flags=re.S).groups()
        body, rest = body.rsplit("</section>", 1)
        out.append(f'{head}<div class="in">{nav}{body}{foot}</div></section>{rest}')
    return "".join(out), len(parts)


def chrome(browser, *options):
    options = ["--headless", "--disable-gpu", *options]
    return subprocess.run([browser, *options], check=True, capture_output=True).stdout


def build():
    done, pages = written()
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    page = (out / "report.html").resolve()
    page.write_text(done, encoding="utf-8", newline="\n")
    if pages > MOST_PAGES:
        raise SystemExit(f"FAILED: {pages} pages, at most {MOST_PAGES} are allowed")
    known = [
        "google-chrome",
        "chromium",
        "chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    browser = next((p for k in known if (p := shutil.which(k))), None)
    if browser is None:
        print("no Chrome found: open report.html and print it")
        return
    # The page measures itself: how many pixels are left on each page.
    shown = chrome(browser, "--dump-dom", page.as_uri()).decode()
    left = [int(v) for v in re.findall(r'data-left="(-?\d+)"', shown)]
    over = [int(v) for v in re.findall(r'data-over="(-?\d+)"', shown)]
    print("pixels left below on each page:", *left)
    if len(left) != pages or min(left) < 0 or max(over) > 1:
        raise SystemExit(f"FAILED: a page holds more than fits on it, to the right: {over}")
    target = f"--print-to-pdf={out.resolve() / 'report.pdf'}"
    chrome(browser, "--no-pdf-header-footer", target, page.as_uri())
    print(f"report.pdf written, {pages} pages")
    # The same architecture as a picture, for the README.
    page = page.with_name("architecture.html")
    look = "body{margin:12px;width:660px} text{font-family:'Segoe UI',Arial,sans-serif}"
    drawn = architecture()
    page.write_text(
        f"<!doctype html><meta charset=utf-8><style>{look}</style>{drawn}",
        encoding="utf-8",
        newline="\n",
    )
    high = int(re.match(r'<svg viewBox="0 0 \d+ (\d+)"', drawn)[1]) + 24
    target = f"--screenshot={(HERE / 'figures/architecture.png').resolve()}"
    options = ["--hide-scrollbars", "--force-device-scale-factor=2", f"--window-size=684,{high}"]
    chrome(browser, *options, target, page.as_uri())


if __name__ == "__main__":
    build()
