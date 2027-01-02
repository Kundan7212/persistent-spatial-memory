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
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import formulas
import graphs
import sketches
from records import load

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
    "ours": "PSM (ours)",
    "single_hypothesis": "PSM, one explanation",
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


def ours_with(boxes, column, system="ours"):
    """Ours, or its version with one explanation, with one kind of boxes in the detector test."""
    return cell(DETECTOR, column, "| Boxes | System", Boxes=boxes, System=system)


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
    return graphs.signed(moments()[n]["places"][place]["to_b"]["odds"])


def alike(measure, against="look-alikes"):
    """How often a pair of one object scores higher than a pair of two (AUC)."""
    both_ = json.loads(read(FACTS / "space.json"))[measure]["auc"]
    return f"{both_[against == 'look-alikes']:.2f}"


def space_cell(measure, column):
    return cell(FACTS / "space.txt", column, "| Best by", **{"Best by": measure}).split(" of ")[0]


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


def label_calls(run):
    """How far, at most, the correct “unknown” of ours moves if a rule behind the labels is
    reversed."""
    rows = [r for r in rows_of(RUNS / run / "labels.txt") if r["System"] == "ours"]
    values = [100 * share(r["Correct 'unknown'"]) for r in rows]
    return f"{max(abs(v - values[0]) for v in values[1:]):.0f}"


def by_the_old_rule(run):
    """Ours at 80% coverage if “last seen” is judged as before D19, by the distance to the centre.
    The texts say that it is first by that rule as well, so this is checked."""
    rows = rows_of(RUNS / run / "table.md", "## 'Last seen' judged")
    at_80 = {r["System"]: r["At 80%, old"] for r in rows if r["Part"] == "all questions"}
    reached = {s: share(v) for s, v in at_80.items() if v.endswith("%")}
    assert max(reached, key=reached.get) == "ours"
    return at_80["ours"]


def alone_by_case(more, case):
    """Our version with one explanation, right at 80% coverage where this had happened."""
    return by_case_value(more / "cases_every_system.txt", case, "single_hypothesis")


def by_gap(run, how_long, system="ours"):
    """Right at 80% coverage, for questions about an object last boxed that long ago."""
    return cell(RUNS / run / "gap.txt", "At 80%", Gap=how_long, System=system)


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
    """The first column to the left, numbers to the right. `rows`: a list, or {title: list} for
    several parts below one head. `groups`: a line above the head, as (words, columns). `best`:
    columns whose best value is set in bold, the highest one, or for a negative number the lowest
    one of that column."""

    def line(cells, tag):
        kinds = ["l"] + ["r"] * (len(cells) - 1)
        return "".join(f'<{tag} class="{k}">{c}</{tag}>' for c, k in zip(cells, kinds, strict=True))

    body = []
    for title, part in (rows if isinstance(rows, dict) else {"": rows}).items():
        for column in best or ():
            k, sign = abs(column), 1 if column > 0 else -1
            found = [re.match(r"\d+(\.\d+)?", str(r[k])) for r in part]
            values = [sign * float(m[0]) if m else float("-inf") for m in found]
            for r, v in zip(part, values, strict=True):
                r[k] = f"<b>{r[k]}</b>" if v == max(values) else r[k]
        if title:
            body.append(f'<tr class="part"><td colspan="{len(head)}">{title}</td></tr>')
        body += [f"<tr{own(r)}>{line(r, 'td')}</tr>" for r in part]
    top = "".join(f'<th class="g" colspan="{n}">{w}</th>' for w, n in groups or ())
    top = f"<tr><th></th>{top}</tr>" if groups else ""
    start = f'<table class="{kind}">' if kind else "<table>"
    body = "".join(body)
    return f"{start}<thead>{top}<tr>{line(head, 'th')}</tr></thead><tbody>{body}</tbody></table>"


def own(row):
    return " class=ours" if "(ours)</b>" in str(row[0]) else ""


def label(system, words=""):
    """The name of a system, with the colour that it has in all charts."""
    name = words or NAMES[system]
    mark = f'<i class="sq" style="background:{graphs.WHO[system]}"></i>'
    return mark + (f"<b>{name}</b>" if system == "ours" else name)


def tests():
    """The titles of the two parts of a table of the final test."""
    many = [re.search(r"(\d+) rooms", read(RUNS / r / "table.md"))[1] for r in (REAL, SYNTHETIC)]
    return {
        run: f"{name}: {n} rooms, {count(run):,} questions"
        for name, run, n in zip(
            ("Real rooms", "Synthetic rooms"), (REAL, SYNTHETIC), many, strict=True
        )
    }


def results():
    """The table the assignment asks for, with how far ours is ahead at 80% coverage."""
    head = ["", "Right at 80% coverage", "PSM ahead, points", "Answered", "Right when answering"]
    head += ["Correct “unknown”", "Needless “unknown”", "AURC&nbsp;↓", "ECE&nbsp;↓"]
    keys = ("coverage", "selective_accuracy", "correct_abstention", "missed_answers")
    parts = {}
    for run, title in tests().items():
        parts[title] = []
        for s in MAIN:
            reached = metric(run, s, "accuracy_at_80") is not None
            ahead = short(RUNS / run / "compare.txt", s) if reached and s != "ours" else "–"
            cells = [pct(run, s, "accuracy_at_80"), ahead, *(pct(run, s, k) for k in keys)]
            parts[title].append([label(s), *cells, num(run, s, "aurc"), num(run, s, "ece")])
    return table(head, parts, best=[1, 3, -7, -8])


TYPES = (
    ("same_object", "Same object?"),
    ("left_right", "Left or right?"),
    ("last_seen", "Last seen?"),
)


def by_type():
    """The required baselines, both maps and ours on every type of question."""
    keys = ("accuracy_at_80", "coverage", "selective_accuracy", "correct_abstention")
    short_ = ("at 80%", "ans-<br>wered", "right of<br>these", "correct<br>“unknown”")
    shown_ = [s for s in MAIN if s != "single_hypothesis"]
    parts = {
        title: [
            [label(s, NAMES[s].replace(" (required)", "").replace(" map", ""))]
            + [pct(run, s, k, part) for part, _ in TYPES for k in keys]
            for s in shown_
        ]
        for run, title in tests().items()
    }
    groups = [(name, len(keys)) for _, name in TYPES]
    return table(["", *(list(short_) * len(TYPES))], parts, groups, best=[1, 5, 9], kind="many")


def first_test():
    """What the first version reached in its own held-out run. Bold: the interval leaves out 0."""

    def ahead(run, system):
        middle, low, high = re.findall(r"−?\d+\.\d+", short(RUNS / run / "compare.txt", system))
        sure = low.startswith("−") == high.startswith("−") and "0.0" not in (low, high)
        return f"<b>{middle}</b>" if sure else middle

    rows = []
    for s in FOUR:
        cells = [label(s, "PSM, first version (ours)" if s == "ours" else PLAIN[s])]
        for r in ("heldout_3rscan", "heldout_synthetic"):
            cells += [pct(r, s, "accuracy_at_80"), "–" if s == "ours" else ahead(r, s)]
        rows.append(cells)
    groups = [("20 real rooms", 2), ("16 synthetic rooms", 2)]
    return table(["", *(["right", "PSM ahead"] * 2)], rows, groups, kind="many")


def robot_table():
    """Best guesses that are right in the robot's rooms: as frozen, and with later changes."""
    runs = {
        "as frozen": "main",
        "weights of the other room": "refit",
        "… and a learned look": "looks",
    }
    rows = [
        [label(s)]
        + [
            robot(room, s, "right", r, "{}")
            for r in runs.values()
            for room in ("kitchen", "living")
        ]
        for s in (*FOUR[:1], "single_hypothesis", *FOUR[1:])
    ]
    head = ["Right, of 120", *(["kitchen", "living area"] * len(runs))]
    return table(head, rows, [(name, 2) for name in runs], best=range(1, len(head)))


def with_looks():
    """Colour against learned features, for the two maps and for ours."""
    head = ["Right at 80% coverage", "colours", "DINOv2", "gain", "PSM, as submitted, ahead of it"]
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


def out_of_reach():
    """The systems that no threshold brings to 90%, and what the protocol does with them."""
    saved = read(FACTS / "decision_3rscan.txt") + read(FACTS / "decision_synthetic.txt")
    names = [line.split(":")[0] for line in saved.splitlines() if "out of reach" in line]
    if names != ["greedy_map", "latest_view"]:
        raise SystemExit(f"FAILED: 90% is out of reach for {names}")
    return (
        "In real rooms the ConceptGraphs-style map and latest view reach that at no threshold; "
        "theirs is the one with the most right answers after taking off twice the wrong ones."
    )


def in_words(head, rows, widths=()):
    """A table of texts, all to the left. `widths`: of the first columns, in mm."""
    sizes = [f' style="width:{w}mm"' for w in widths] + [""] * (len(head) - len(widths))
    top = "".join(f"<th{size}>{cell_}</th>" for size, cell_ in zip(sizes, head, strict=True))
    body = "".join(
        f"<tr{own(r)}>" + "".join(f"<td>{cell_}</td>" for cell_ in r) + "</tr>" for r in rows
    )
    return f'<table class="words"><tr>{top}</tr>{body}</table>'


def criteria():
    code = "<code>{}</code>"
    return in_words(
        ["Criterion", "What this work shows", "Section", "Check it without a GPU"],
        [
            (
                "<b>Research depth</b>",
                "A result reproduced to the last digit, a broken assumption, three rules",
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
                "A small replay, one question traced, all tables from saved records",
                "10",
                code.format("psm replay --small"),
            ),
            (
                "<b>Bonus</b>",
                "Look-alikes after short and long gaps; a match that is overturned",
                "9",
                code.format("psm overturn"),
            ),
        ],
        (26, 96, 15),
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
                "Its matching rule, to compare with",
            ),
            (
                "Out of Sight, Not Out of Mind [3]",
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
                "Probability",
                "Its matching rule and its fading belief, as the strongest system to compare with",
            ),
            (
                "SafeVantage (2026) [6]",
                "Category, not identity",
                "“No evidence” kept apart from “evidence of absence”",
                "Yes",
                "To keep these two apart, for single objects",
            ),
            (
                label("ours"),
                "All evidence, up to 100 explanations",
                "In view now, remembered, or seen empty",
                "Every answer",
                "Both of these, carried through to the answers, and measured",
            ),
        ],
        (37, 33, 38, 20),
    )


def systems():
    return in_words(
        ["System", "Who is it?", "Where is it?"],
        [
            (
                label("latest_view"),
                "Compares the asked box with the boxes of the newest picture only: colours, size, "
                "distance",
                "Only what the newest picture shows",
            ),
            (
                label("last_sighting"),
                "Each new box goes to the nearest stored object, one to one, or starts a new one. "
                "Never revised",
                "The last position, believed 10% less with every visit",
            ),
            (
                label("greedy_map"),
                "Each box goes to the object it overlaps and resembles most, or starts a new one. "
                "Never revised",
                "The merged surface of all its boxes. Nothing is ever removed",
            ),
            (
                label("persistence_map"),
                "Visit by visit, places are matched one to one by colours and distance. Never "
                "revised by later visits",
                "Belief falls with every visit and when depth passes through the place; below one "
                "half the object leaves the map",
            ),
            (label("single_hypothesis"), "As PSM, but only the best explanation is kept", "As PSM"),
            (
                label("ours"),
                "Up to 100 explanations over all visits, built again for every question",
                "In view now, remembered, or seen empty",
            ),
        ],
        (38, 68),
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
                "Every picture adds to its surface",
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
                "Seen empty: still “last seen”, never “now”",
            ),
            (
                "Old place hidden, or only the box missing",
                "Nothing changes",
                "Remembered: less sure “now” in later visits",
            ),
            ("Only boxes cut off by the picture’s edge", "Size counts as a lower limit", "–"),
        ],
        (57, 67),
    )


def in_formulas():
    """What the method computes, step by step."""
    rows = [(f"<b>{name}</b>", formula, words) for name, formula, words in formulas.rows()]
    return in_words(["", "Formula", "In words"], rows, (35, 67)).replace("words", "words maths", 1)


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
                "Replays one question from nothing and draws the pictures behind its answer",
            ),
            (
                code.format("uv run python report/records.py check"),
                "Writes the results tables of all main runs again, with their intervals",
            ),
            (
                code.format("uv run python report/again.py"),
                "Makes the whole synthetic final test again, from nothing, and compares it",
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
                "The kind and a learned look as further parts of the sum, fitted with the others",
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


# -- pictures, and single values that the text and the drawings share ------------------------


def content(name):
    """A picture of report/figures as text, to be put into a page."""
    path = HERE / "figures" / name if "/" not in name else Path(name)
    kind = "jpeg" if path.suffix == ".jpg" else "png"
    return f"data:image/{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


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


CASE = {
    "moved": "Moved",
    "appeared": "Appeared",
    "removed": "Removed",
    "look_alike": "Look-alike in the room",
    "missed_detection": "Missed detection",
    "camera_motion": "Camera has moved on",
}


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


def curve(rows):
    """Coverage and share of right answers when the surest guesses are given first."""
    given = sorted((r for r in rows if r.has_guess), key=lambda r: -r.confidence)
    level = np.array([r.confidence for r in given])
    right = np.cumsum([r.correct for r in given])
    ends = np.append(np.flatnonzero(np.diff(level)), len(given) - 1)  # ties are given together
    return (ends + 1) / len(rows), right[ends] / (ends + 1)


# -- figures, tables and the page itself -----------------------------------------------------


def numbers(kind):
    """The number of every figure or table, in the order in which they stand in the text."""
    names = re.findall(rf'\b{kind}\("(\w+)"', read(HERE / "report.html"))
    return {name: i for i, name in enumerate(dict.fromkeys(names), 1)}


def fig(name):
    return f"Figure&nbsp;{numbers('figure')[name]}"


def tab(name):
    return f"Table&nbsp;{numbers('titled')[name]}"


def figure(name, drawing, title, words="", below=False):
    """A drawing with its number, what it shows in one line, and how to read it."""
    head = f'<p class="ft"><b>{fig(name)}.</b> {title}</p>'
    if below:
        return f"<figure>{drawing}{head}<figcaption>{words}</figcaption></figure>"
    after = f"<figcaption>{words}</figcaption>" if words else ""
    return f"<figure>{head}{drawing}{after}</figure>"


def titled(name, content_, title, words=""):
    """The same for a table."""
    head = f'<p class="ft"><b>{tab(name)}.</b> {title}</p>'
    after = f'<p class="tn">{words}</p>' if words else ""
    return f'<div class="tab">{head}<div class="box">{content_}</div>{after}</div>'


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


def tiles(*found):
    """Large numbers with a few words below."""
    cells = "".join(f"<div><b>{big}</b><p>{words}</p></div>" for big, words in found)
    return f'<div class="tiles">{cells}</div>'


def written():
    """The report with every {{ expression }} filled in, and the number of its pages.

    Every page but the first gets the line of sections above, with the ones on it marked, and all
    get their number below."""
    import shown  # takes its values from this module

    known = globals() | {"shown": shown, "sketches": sketches}
    fill = lambda m: str(eval(html.unescape(m[1].strip()), known))  # noqa: E731
    done = re.sub(r"\{\{(.+?)\}\}", fill, read(HERE / "report.html"), flags=re.S)
    start, *parts = re.split(r'(?=<section class="page)', done)
    names = re.findall(r'<h2 data-nav="([^"]+)"', done)
    out, open_ = [start], None
    for i, part in enumerate(parts, 1):
        here = re.findall(r'<h2 data-nav="([^"]+)"', part)
        starts = re.match(r"<section[^>]*>\s*<h2", part)
        marked = here if starts or open_ is None else [open_, *here]
        open_ = here[-1] if here else open_
        nav = ""
        if i > 1:
            last = names.index(marked[-1])
            kinds = [
                "on" if n in marked else "past" if k < last else "" for k, n in enumerate(names)
            ]
            line = "".join(
                f'<span class="{k}">{n}</span>' for k, n in zip(kinds, names, strict=True)
            )
            nav = (
                f'<div class="nav" style="--at:{100 * (last + 0.5) / len(names):.1f}%">{line}</div>'
            )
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
    from shown import architecture

    page, drawn = page.with_name("architecture.html"), architecture()
    look = "body{margin:12px;width:1032px;background:white}"
    page.write_text(
        f"<!doctype html><meta charset=utf-8><style>{look}</style>{drawn}",
        encoding="utf-8",
        newline="\n",
    )
    high = 2 * float(re.search(r'viewBox="0 0 \S+ (\S+)"', drawn)[1]) + 24
    target = f"--screenshot={(HERE / 'figures/architecture.png').resolve()}"
    options = [
        "--hide-scrollbars",
        "--force-device-scale-factor=2",
        f"--window-size=1056,{high:.0f}",
    ]
    chrome(browser, *options, target, page.as_uri())


if __name__ == "__main__":
    build()
