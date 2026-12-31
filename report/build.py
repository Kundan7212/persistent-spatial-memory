"""Build the technical report. Results are read from saved outputs. The few written in the text
go through `seen`, which stops the build if the output they come from says something else.

report.html holds the text, with {{ expressions }} that call the functions below. A part that needs
the held-out run prints a red "pending" note until that run exists.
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
import charts
import drawings
from records import load

from psm.memory.identity import FEATURES

HERE, RUNS = Path("report"), Path("runs")
FACTS = RUNS / "v3_facts"  # development rooms, the present version
OLD, MORE = RUNS / "phase4_facts", RUNS / "phase5_facts"  # the version tested first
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
    "latest_view",
    "last_sighting",
    "greedy_map",
    "persistence_map",
    "single_hypothesis",
    "ours",
]
PENDING = '<span class="pending">[pending: held-out run]</span>'
DETECTOR = FACTS / "detector_3rscan.txt"  # written by report/detector.py table
LOOKS = FACTS / "features.txt"  # written by report/features.py table
ROBOT = {"main": RUNS / "robot_synthetic_set", "other": RUNS / "robot_3rscan_set"}  # D52
ROBOT |= {"detector": RUNS / "robot_detector", "refit": RUNS / "robot_refit"}
ROBOT["looks"] = RUNS / "robot_refit_looks"
ROBOT_CUES = RUNS / "robot_facts" / "cues.txt"  # written by robot/cues.py
ROBOT_CLIPS = RUNS / "robot_facts" / "clips.txt"  # written by robot/showcase.sh
ROBOT_MATCH = RUNS / "robot_facts" / "matching.txt"  # written by robot/matching.py
ROBOT_ROOMS = RUNS / "robot_facts" / "rooms.txt"  # written by robot/run.sh rooms
FOUR = ("ours", "persistence_map", "greedy_map", "last_sighting")


class Missing(Exception):
    """Raised by anything that needs an output which does not exist yet."""


def read(path):
    path = Path(path)
    if not path.exists():
        if any(k in path.as_posix() for k in ("heldout", "robot")) or path in (DETECTOR, LOOKS):
            raise Missing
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


def points(text):
    """'+5.8 (+0.4 to +12.1)' as '5.8 points (0.4 to 12.1)'."""
    a, b, c = re.findall(r"[+-]?\d+\.\d+", text)
    return f"{float(a):.1f} points ({float(b):.1f} to {float(c):.1f})"


def lead(path, other, heading=None):
    """'6.9 points (3.8 to 10.6)': how far the first system is ahead at 80% coverage."""
    row = next(r for r in rows_of(path, heading) if r["Other system"] == other)
    return points(row["Difference, points"])


def table(head, rows, wrap=False):
    """The first column to the left, numbers to the right. `wrap`: the first column holds text."""

    def line(cells, tag):
        kinds = ["l"] + ["r"] * (len(cells) - 1)
        return "".join(f'<{tag} class="{k}">{c}</{tag}>' for c, k in zip(cells, kinds, strict=True))

    body = "".join(
        f"<tr{' class=ours' if 'Ours</b>' in str(r[0]) else ''}>{line(r, 'td')}</tr>" for r in rows
    )
    top = f"<table class={'w' if wrap else 'n'}><thead><tr>{line(head, 'th')}</tr></thead>"
    return f"{top}<tbody>{body}</tbody></table>"


def label(system):
    return "<b>Ours</b>" if system == "ours" else NAMES[system]


def results(run, compare):
    """The table the assignment asks for, with how far ours is ahead at 80% coverage."""
    head = ["System", "Answered", "Right when answering", "Correct “unknown”", "Needless “unknown”"]
    head += ["Right at 80% coverage", "Ours ahead, points", "AURC", "ECE"]
    keys = ("coverage", "selective_accuracy", "correct_abstention", "missed_answers")
    out = []
    for s in MAIN:
        reached = metric(run, s, "accuracy_at_80") is not None
        ahead = short(compare, s) if reached and s != "ours" else "–"
        cells = [*(pct(run, s, k) for k in keys), pct(run, s, "accuracy_at_80"), ahead]
        out.append([label(s), *cells, num(run, s, "aurc"), num(run, s, "ece")])
    return table(head, out)


TYPES = (
    ("same_object", "Same object?"),
    ("left_right", "Left or right?"),
    ("last_seen", "Last seen?"),
)


def by_type(runs):
    """Both kinds of rooms side by side, for every question type and every main system."""
    keys = ("coverage", "selective_accuracy", "accuracy_at_80", "correct_abstention")
    short = ["Answered", "Right when answering", "Right at 80%", "Correct “unknown”"]
    head = ["System", *(f"{name}: {k.lower()}" for name in ("Real", "Synthetic") for k in short)]
    rows = []
    for part, name in TYPES:
        rows.append([f"<b>{name}</b>", *[""] * (2 * len(keys))])
        for s in MAIN:
            cells = [pct(run, s, k, part) for run in runs for k in keys]
            rows.append([label(s), *cells])
    return table(head, rows)


CASE = {
    "moved": "Moved",
    "appeared": "Appeared",
    "removed": "Removed",
    "look_alike": "Look-alike in the room",
    "missed_detection": "Missed detection",
}


def by_case(path):
    out = []
    for r in rows_of(path, "## Accuracy at 80% coverage by case"):
        cells = [r[s] for s in ("ours", "persistence_map", "greedy_map", "last_sighting")]
        gap = r["ours minus persistence_map"]
        out.append([CASE[r["Case"]], r["Questions"], *cells, "–" if "nan" in gap else gap])
    names = [NAMES[s] for s in ("ours", "persistence_map", "greedy_map", "last_sighting")]
    return table(["The question involves", "Questions", *names, "Ours minus HiPer-style"], out)


def by_case_value(path, case, system):
    rows = rows_of(path, "## Accuracy at 80% coverage by case")
    return next(r[system] for r in rows if r["Case"] == case)


def overturned(kind):
    """How many right or wrong matches our method believed and later dropped."""
    return read(FACTS / "overturned_synthetic.txt").count(f"{kind} match dropped")


def as_built(path):
    rows = rows_of(path, "## The required baselines as built")
    names = {"all": "all", "same_object": "same object?", "left_right": "left or right?"}
    names["last_seen"] = "last seen?"
    return table(
        ["System", "Questions", "Answered", "Right when answering", "Correct “unknown”"],
        [[NAMES[r["System"]], names[r["Part"]], *list(r.values())[2:]] for r in rows],
    )


def outdated():
    """Left/right answers about places that were no longer true, both kinds of rooms."""
    found = [
        {r["System"]: list(r.values())[1:4] for r in rows_of(f / "extra.txt", "## Outdated places")}
        for f in (REAL_MORE, SYNTHETIC_MORE)
    ]
    names = ("left/right answers", "A or B had moved or left", "of these wrong")
    head = ["System", *(f"{w}: {n}" for w in ("Real", "Synthetic") for n in names)]
    return table(head, [[label(s), *found[0][s], *found[1][s]] for s in MAIN])


def there(more, state):
    """How often an object really was at a place that ours reported with this state."""
    return cell(more / "places.txt", "Share there", System="ours", Status=state)


def place_states():
    """What a reported state is worth: real and synthetic held-out rooms side by side."""
    words = {"observed_now": "in view now", "remembered": "remembered", "refuted": "seen empty"}
    find = [
        {(r["System"], r["Status"]): r for r in rows_of(RUNS / f"heldout_{tier}_extra/places.txt")}
        for tier in ("v3_3rscan", "v3_synthetic")
    ]
    out = []
    for s in ("ours", "persistence_map", "last_sighting"):
        for state, name in words.items():
            rows = [f.get((s, state)) for f in find]
            if any(rows):
                cells = [(r["Places"], r["Share there"]) if r else ("–", "–") for r in rows]
                out.append([label(s), name, *cells[0], *cells[1]])
    head = ["System", "It says", "Real: places", "really there", "Synthetic: places"]
    return table([*head, "really there"], out)


def hint(version, key):
    """What knowing the truth about looks would give at most (report/feature_ceiling.py)."""
    row = next(r for r in rows_of(CLEAN / "feature_ceiling.txt") if r["Version"] == version)
    return points(row[key]) if key == "Minus ours" else row[key]


def limit(tier, share, column):
    """The third version's two limits against the present one (D46), on the corrected answers."""
    path = RUNS / f"v4_facts/limits_{tier}_corrected.txt"
    return cell(path, column, System="ours", Share=share)


def trial(tried, column):
    """One of the tries with a detector's boxes for the third version (D46)."""
    return cell(RUNS / "v4_facts/trials.txt", column, Tried=tried)


def opposite(rooms, column):
    """Questions that ours and its version with one explanation answer the opposite way."""
    return cell(SYNTHETIC_MORE / "opposite.txt", column, Rooms=rooms)


def growth(path):
    rows = rows_of(path)[1::2]
    keys = ["Read, ms/frame", "Update, ms/frame", "Explain one object, median ms", "Slowest ms"]
    head = ["Frames", "Remembered places", "Read a frame, ms", "Store it, ms"]
    head += ["Explain one object, ms", "slowest", "Memory, MB"]
    return table(
        head,
        [
            [r["Frames"], r["Remembered places"], *(r[k] for k in keys), r["Memory, MB"]]
            for r in rows
        ],
    )


def speed():
    """Milliseconds per question for every system, and what reading a frame costs."""
    runs = (("Real rooms", REAL), ("Synthetic rooms", SYNTHETIC))
    head = ["Milliseconds", "Read one frame", *(f"One question: {NAMES[s]}" for s in MAIN)]
    rows = []
    for name, run in runs:
        costs = [cost(run, "query_ms", s) for s in MAIN]
        rows.append([name, cost(run, "perception_ms_per_frame"), *costs])
    return table(head, rows)


def inside_types(run, systems):
    """Accuracy at 80% coverage and AURC within each question type."""
    kinds = (("all", "All"), ("same_object", "Same object?"), ("left_right", "Left or right?"))
    kinds += (("last_seen", "Last seen?"),)
    return table(
        ["At 80% coverage / AURC", *(n for _, n in kinds)],
        [
            [
                w,
                *(
                    f"{pct(run, s, 'accuracy_at_80', k)} / {num(run, s, 'aurc', k)}"
                    for k, _ in kinds
                ),
            ]
            for s, w in systems.items()
        ],
    )


def within_a_type(run, other):
    """The largest change of accuracy at 80% coverage inside one question type, in points."""
    kinds = ("same_object", "left_right", "last_seen")
    at_80 = [[metric(run, s, "accuracy_at_80", k) for k in kinds] for s in ("ours", other)]
    return f"{max(100 * abs(a - b) for a, b in zip(*at_80, strict=True)):.1f} points"


def equal_share():
    """Correct and needless "unknown" when every system answers the same share."""
    out = []
    for name, folder in (("Real", REAL_MORE), ("Synthetic", SYNTHETIC_MORE)):
        try:
            rows = rows_of(folder / "extra.txt", "## At an equal share of answers")
        except Missing:
            out.append([f"<b>{name}</b>", PENDING, *[""] * 5])
            continue
        find = {(r["System"], r["Share answered"]): list(r.values())[2:] for r in rows}
        for s in ("ours", "persistence_map", "last_sighting"):
            out.append([f"{name}: {NAMES[s]}", *find[(s, "50%")], *find[(s, "70%")]])
    keys = ["right", "correct “unknown”", "needless “unknown”"]
    return table(["Rooms: system", *(f"At {n}: {k}" for n in ("50%", "70%") for k in keys)], out)


def two_versions():
    """Both versions of our method on the same development questions."""
    keys = (
        ("accuracy_at_80", "Right at 80% coverage"),
        ("coverage", "Answered"),
        ("selective_accuracy", "Right when answering"),
        ("correct_abstention", "Correct “unknown”"),
        ("missed_answers", "Needless “unknown”"),
    )
    rows = []
    for tier, where in (("3rscan", "Real"), ("synthetic", "Synthetic")):
        for name, run in (("first version", OLD_DEV), ("present version", DEV)):
            cells = [pct(run[tier], "ours", k) for k, _ in keys]
            rows.append([f"{where}, {name}", *cells, num(run[tier], "ours", "aurc")])
    return table(["Development rooms", *(n for _, n in keys), "AURC"], rows)


def looks(system, column="At 80%"):
    """One number of the test with learned features (D47)."""
    return cell(LOOKS, column, System=system)


def looks_gap(this, minus):
    where = {"This": this, "minus this": minus}
    return points(cell(LOOKS, "Points at 80% coverage", "| This | minus this", **where))


def cue(pairs, name):
    """How well one cue alone tells one object from two (AUC), on pairs of sightings."""
    return cell(FACTS / "features_pairs.txt", name, Pairs=pairs)


def with_looks():
    """Colour against learned features, for the two maps and for ours."""
    head = ["Right at 80% coverage", "With colour", "With features", "Gain, points"]
    rows = []
    for s in ("greedy_map", "persistence_map", "ours"):
        gap = looks_gap(f"{s}_features", s).replace(" points", "")
        ahead = "–" if s == "ours" else looks_gap("ours", f"{s}_features").replace(" points", "")
        best = "–" if s == "ours" else looks_gap("ours_features", f"{s}_features")
        rows.append(
            [label(s), looks(s), looks(f"{s}_features"), gap, ahead, best.replace(" points", "")]
        )
    ours = ["Ours as submitted ahead of it", "Ours with features ahead of it"]
    return table([*head, *ours], rows)


def corrected():
    """Ours on development rooms with the first fit of the left-out weights, and corrected (D48)."""
    keys = (
        ("accuracy_at_80", "Right at 80% coverage"),
        ("coverage", "Answered"),
        ("selective_accuracy", "Right when answering"),
        ("correct_abstention", "Correct “unknown”"),
        ("missed_answers", "Needless “unknown”"),
    )
    rows = []
    for tier, where in (("3rscan", "Real"), ("synthetic", "Synthetic")):
        for name, run in (("before", f"v3_{tier}_leave_one_out"), ("corrected", DEV[tier])):
            cells = [pct(run, "ours", k) for k, _ in keys]
            ahead = FACTS if name == "before" else CLEAN
            gap = short(ahead / f"compare_{tier}.txt", "persistence_map")
            cells += [num(run, "ours", "aurc"), num(run, "ours", "ece"), gap]
            rows.append([f"{where}, {name}", *cells])
    names = [n for _, n in keys]
    return table(["Ours", *names, "AURC", "ECE", "Ahead of the HiPer-style map, points"], rows)


def typed(rooms, limit, question, column):
    """One threshold for all questions, or one for each type, on development rooms (D49)."""
    return cell(CLEAN / "per_type.txt", column, Rooms=rooms, Limit=limit, Question=question)


def per_type():
    keys = {"Answered": "answered", "Right": "right", "Correct 'unknown'": "correct “unknown”"}
    limits = {"one for all": "One threshold", "one per type": "One per type"}
    head = ["Rooms: question", *(f"{n}: {k}" for n in limits.values() for k in keys.values())]
    rows = []
    for rooms, where in (("3rscan", "Real"), ("synthetic", "Synthetic")):
        for question in ("all", "same object?", "left or right?", "last seen?"):
            cells = [typed(rooms, limit, question, k) for limit in limits for k in keys]
            rows.append([f"{where}: {question}", *cells])
    return table(head, rows)


def fewer(rooms, column):
    """How far the present version is below the first when both give the same number of answers."""
    where = {"Tier": rooms}
    text = cell(
        CLEAN / "per_type.txt", column, "As many answers as the first version gave", **where
    )
    middle, low, high = (-float(v) for v in re.findall(r"[+-]\d+\.\d+", text))
    return f"{middle:.1f} points ({high:.1f} to {low:.1f})"


def wrong_answers(run, system, kind):
    """How many answers of one type were wrong."""
    given = metric(run, system, "coverage", kind) * count(run, kind)
    return round(given * (1 - metric(run, system, "selective_accuracy", kind)))


def first_test():
    """What the first version reached in its own held-out run."""
    keys = ("coverage", "selective_accuracy", "accuracy_at_80")
    names = ("answered", "right when answering", "right at 80%")
    head = ["First version", *(f"{w}: {n}" for w in ("Real", "Synthetic") for n in names)]
    runs = ("heldout_3rscan", "heldout_synthetic")
    return table(head, [[label(s), *(pct(r, s, k) for r in runs for k in keys)] for s in MAIN])


def ambiguity(run):
    parts = (("look-alike seen", "With a look-alike"), ("no look-alike seen", "Without"))
    keys = ("coverage", "selective_accuracy", "accuracy_at_80")
    head = ["System", *(f"{n}<br>answered / right / at 80%" for _, n in parts)]
    return table(
        head,
        [
            [label(s), *(" / ".join(pct(run, s, k, p) for k in keys) for p, _ in parts)]
            for s in MAIN
            if s != "latest_view"
        ],
    )


def differences(path):
    out = []
    for r in rows_of(path):
        out.append([NAMES[r["Other system"]], *list(r.values())[1:]])
    return table(["Ours minus …", "Its accuracy at 80%", "Points", "Its AURC", "Difference"], out)


def exchange(path, gap):
    rows = rows_of(path, f"## {gap} gap, all pairs")
    at = next(k for k in rows[0] if k.startswith("Swapped at"))
    head = ["System", at.replace("Swapped at", "Both swapped, at"), "95% interval", "One wrong"]
    head += ["Pairs answered", "Both swapped among those"]
    keys = [at, "95% interval", "Half swapped", "Pairs answered", "Swapped among those"]
    return table(head, [[label(r["System"]), *(r[k] for k in keys)] for r in rows])


def pairs(path, gap):
    return re.search(rf"## {gap} gap, all pairs: (\d+) pairs", read(path)).group(1)


def exchange_rate(path, gap, system, key):
    rows = rows_of(path, f"## {gap} gap, all pairs")
    return next(v for r in rows if r["System"] == system for k, v in r.items() if k.startswith(key))


def mistake(rooms, system, gap=False):
    """Look-alike pairs with any wrong link, or how far ours is from the system in points."""
    rows = rows_of(FACTS / "pair_mistakes.txt")
    row = next(r for r in rows if (r["Rooms"], r["System"]) == (rooms, system))
    if not gap:
        return row["Any mistake"]
    a, b, c = re.findall(r"[+-]\d+\.\d+", row["Ours minus it, points"])
    return f"difference {a} points, {b} to {c}"


def noise(path, chosen):
    rows = [r for r in rows_of(path) if r["System"] in ("ours", "persistence_map")]
    inputs = [x for x in dict.fromkeys(r["Input"] for r in rows) if x in chosen]
    find = {(r["Input"], r["System"]): r["At 80%"] for r in rows}
    return table(
        ["Input", "Ours", "HiPer-style map"],
        [[x, find[(x, "ours")], find[(x, "persistence_map")]] for x in inputs],
    )


def with_detector():
    """Usual boxes, those of a real detector, and those with one box per thing. Same frames."""
    boxes = {"usual": "labels", "detector": "detector", "single": "detector, one per thing"}
    order = ("last_sighting", "greedy_map", "persistence_map", "single_hypothesis", "ours")
    find = {(r["Boxes"], r["System"]): r for r in rows_of(DETECTOR, "| Boxes | System")}
    head = [f"{k}: {b}" for k in ("Right at 80%", "Answered / right") for b in boxes.values()]

    def cells(system):
        own = [find[b, system] for b in boxes]
        return [r["At 80%"] for r in own] + [f"{r['Answered']} / {r['Right']}" for r in own]

    return table(["System", *head], [[label(s), *cells(s)] for s in order])


def ours_with(boxes, column):
    rows = rows_of(DETECTOR, "| Boxes | System")
    return next(r[column] for r in rows if (r["Boxes"], r["System"]) == (boxes, "ours"))


def detected(boxes, column, heading="| Boxes | Frames"):
    """One cell of the detector tables, for a kind of boxes."""
    return next(r[column] for r in rows_of(DETECTOR, heading) if r["Boxes"] == boxes)


def gaps(path):
    rows = rows_of(path)
    names = list(dict.fromkeys(r["Gap"] for r in rows))
    find = {(r["Gap"], r["System"]): r for r in rows}
    shown = ["ours", "persistence_map", "last_sighting"]
    return table(
        ["Gap", "Questions", "Can be answered", *(NAMES[s] for s in shown)],
        [
            [
                n,
                find[(n, "ours")]["Questions"],
                find[(n, "ours")]["Answerable"],
                *(find[(n, s)]["At 80%"] for s in shown),
            ]
            for n in names
        ],
    )


def flips(path):
    rows = [r for r in rows_of(path) if r["System"] in ("ours", "persistence_map")]
    name = {
        "none": "as defined",
        "stay": "standing still no longer proves identity",
        "elimination": "without a look-alike, same even if the old place was not rechecked",
        "stale": "a place from an earlier visit counts as known now",
    }
    return table(
        ["Rule reversed", "Labels changed", "System", "Correct “unknown”", "Unsupported and wrong"],
        [
            [
                name[r["Rule reversed"]],
                r["Labels changed"],
                NAMES[r["System"]],
                r["Correct 'unknown'"],
                r["Unsupported and wrong"],
            ]
            for r in rows
        ],
        wrap=True,
    )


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


def robot_boxes(part, whole):
    """'87% and 83%': shares of the detector's boxes in the kitchen and in the living area."""
    c = json.loads(read(ROBOT["detector"] / "boxes.json"))
    shares = (c[f"robot_{room}"] for room in ("kitchen", "living"))
    return " and ".join(f"{r[part] / r[whole]:.0%}" for r in shares)


def both_rooms(names, value):
    """One row per system, the same columns for the kitchen and for the living area."""
    rooms = {"kitchen": "Kitchen", "living": "Living area"}
    groups = "".join(f'<th class="l" colspan="{len(names)}">{r}</th>' for r in rooms.values())
    rows = [[label(s), *(value(r, s, k) for r in rooms for k in names)] for s in MAIN]
    whole = table(["System", *(list(names.values()) * 2)], rows)
    return whole.replace("<thead>", f"<thead><tr><th></th>{groups}</tr>", 1)


def robot_table(settings="main"):
    """Two rooms allow no intervals, so these are counts."""
    names = {
        "right": "right",
        "at_80": "at 80%",
        "answered_right": "answered, right",
        "unknown_unsettled": "correct “unknown”",
    }

    def value(room, system, key):
        return robot(room, system, key, settings, "{}" if key == "right" else "{} of {}")

    return both_rooms(names, value)


def robot_cases():
    """Best guesses that are right, by what happened to the things asked about."""
    names = {"moved": "moved", "removed": "gone", "appeared": "new", "none": "none of these"}
    return both_rooms(names, robot)


# -- the method (section 4): drawings.py draws, these gather the values ----------------------

ON_MAP = {0: ("A", 1), 1: ("rack", 0), 2: ("C", 1), 4: ("D", -1), 5: ("box", 0)}
ON_MAP |= {6: ("E", 1), 7: ("B", 1), 8: ("A", 1)}  # place number -> name, side it stands on
B_CAN_BE = {"2": "C", "0": "A", "4": "D", "new": "new", "1": "rack"}


def moments():
    """What the method holds at the two moments of page 1's example (report/cases.py)."""
    return json.loads(read(FACTS / "inside.json"))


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


def b_is(n, key):
    """How much of the weight takes B for this earlier thing, at the first or second moment."""
    share = 100 * moments()[n]["b_is"][key]
    return f"{share:.0f}%" if share >= 1 else f"{share:.1f}%"


def against(n):
    """How much of the weight says that A and B are two objects."""
    return f"{100 * (1 - moments()[n]['b_is']['0']):.0f}%"


def turned(n):
    """How often "different" is right by its curve, where the best guess was turned around."""
    return f"{100 - int(example('Same object?', n, 'Confidence').rstrip('%'))}%"


def to_b(n, place):
    """Log-odds that this place and B show one object."""
    return drawings.signed(moments()[n]["places"][place]["to_b"]["odds"])


def space():
    """How well colours, learned features and all evidence tell objects apart, real rooms."""
    found = json.loads(read(FACTS / "space.json"))
    apart = lambda k: [(found[k]["edges"][0], "far apart"), (found[k]["edges"][-1], "alike")]  # noqa: E731
    low = found["all"]["edges"][0]
    ticks = [(low, f"{low:.0f} or less".replace("-", "−")), (0, "0"), (5, "+5")]
    return drawings.space(
        [
            ("Colours alone", "distance of the 29 bins", found["colour"], apart("colour")),
            (
                "Learned features alone",
                "DINOv2: tested, not used",
                found["learned"],
                apart("learned"),
            ),
            ("All evidence", "log-odds of the submitted method", found["all"], ticks),
        ]
    )


def alike(measure, against="look-alikes"):
    """How often a pair of one object scores higher than a pair of two (AUC)."""
    both = json.loads(read(FACTS / "space.json"))[measure]["auc"]
    return f"{both[against == 'look-alikes']:.2f}"


def space_cell(measure, column):
    return cell(FACTS / "space.txt", column, "| Best by", **{"Best by": measure}).split(" of ")[0]


def space_table():
    """The matching space in numbers, by what became of the object."""
    names = {"colour": "Colours", "learned": "Learned features", "all": "All evidence"}
    kinds = {
        "it moved, against things elsewhere": "moved",
        "it stayed, against things within 1 m": "stayed",
    }
    rows, path = [], FACTS / "space.txt"
    for measure, name in names.items():
        cells = [name]
        for pairs_, became in kinds.items():
            at = {"Pairs": pairs_, "Measure": measure}
            cells += [cell(path, c, **at) for c in ("AUC", "AUC against them")]
            cells.append(space_cell(measure, f"It {became}"))
        rows.append(cells)
    both = [space_cell("explanations", f"It {became}") for became in kinds.values()]
    rows.append(["All evidence, 100 explanations", "", "", both[0], "", "", both[1]])
    parts = ("against any", "against look-alikes", "best place right")
    return table(["", *(f"{b.capitalize()}: {w}" for b in kinds.values() for w in parts)], rows)


def fitted():
    """All 25 fitted numbers of the matching, real and synthetic."""
    words = {
        "bias": "Start",
        "cover_most": "Overlap of the surfaces, larger share",
        "cover_least": "Overlap of the surfaces, smaller share",
        "gap": "Gap between the surfaces, m",
        "center": "Distance of the centres, m",
        "away": "Distance of the centres, log(d / 10 cm)",
        "left": "Old place was seen empty (0 or 1)",
        "color": "Distance of the colours (0 to 1)",
        "base": "Difference in height above the floor, m",
        "height": "Difference in height, log",
        "footprint": "Difference in length and width, logs",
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
    head = [f"{k}, {t}" for k in kinds.values() for t in ("real", "synthetic")]
    return table(["What is compared", *head], rows)


def fitted_more(tier):
    """The cost of a new object, and the three numbers for how surely a box is in its place."""
    w = json.loads(read(f"configs/identity_{tier}.json"))
    a, b, c = (f"{abs(v):.2f}" for v in w["box"])
    return f"{w['new'][0]:.2f}; {a} · best fit − {b} · second-best fit + {c}"


def position_errors():
    """Distance from the true centre, of the answered questions."""
    order, rows = ("latest_view", "last_sighting", "persistence_map", "ours"), []
    for name, run in (("Real", REAL), ("Synthetic", SYNTHETIC)):
        found = {r["System"]: r for r in rows_of(RUNS / run / "table.md", "## Position error")}
        for s in order:
            if (r := found[s])["Median"] == "-":
                continue
            words = f"{name}: {NAMES[s].replace(' (required)', '')}"
            cells = [f"<b>{words}</b>" if s == "ours" else words]
            cells.append(pct(run, s, "coverage", "last_seen"))
            keys = ("Median", "90th pct", "95th pct", "Within 0.05 of the true box")
            rows.append(cells + [r[k] for k in keys])
    head = ["", "Answered", "Median, m", "90% are below, m", "95% are below, m"]
    return table([*head, "At most 5 cm outside the true box"], rows)


def noise_chart():
    """Accuracy at 80% coverage while the input gets worse, synthetic development rooms."""
    rows = rows_of(FACTS / "robustness_synthetic.txt")
    find = {(r["Input"], r["System"]): float(r["At 80%"].rstrip("%")) / 100 for r in rows}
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
    return charts.levels(panels, 60, 95)


def noisy(name, system="ours"):
    return cell(FACTS / "robustness_synthetic.txt", "At 80%", Input=name, System=system)


def worst_noise():
    """The most that any worse input costs our method, in points."""
    rows = rows_of(FACTS / "robustness_synthetic.txt")
    values = [float(r["At 80%"].rstrip("%")) for r in rows if r["System"] == "ours"]
    return f"{values[0] - min(values):.1f}"


def noise_leads():
    """'6.1 and 9.0': least and largest lead over the HiPer-style map, over all inputs."""
    rows = rows_of(FACTS / "robustness_synthetic.txt")
    find = {(r["Input"], r["System"]): float(r["At 80%"].rstrip("%")) for r in rows}
    gaps_ = [v - find[i, "persistence_map"] for (i, s), v in find.items() if s == "ours"]
    return f"{min(gaps_):.1f} and {max(gaps_):.1f}"


# -- pictures and charts: charts.py draws, these gather the values ---------------------------


def image(path):
    data = base64.b64encode(Path(path).read_bytes()).decode()
    kind = "jpeg" if Path(path).suffix == ".jpg" else "png"
    return f'<img src="data:image/{kind};base64,{data}">'


def picture(path, caption, wide=False):
    kind = ' class="wide"' if wide else ""
    return f"<figure{kind}>{image(path)}<figcaption>{caption}</figcaption></figure>"


def figure(drawing, caption):
    return f"<figure>{drawing}<figcaption>{caption}</figcaption></figure>"


def frames(*shown):
    """Frames side by side, each with its own words."""
    cells = "".join(picture(HERE / f"figures/{name}", words) for name, words in shown)
    return f'<div class="frames">{cells}</div>'


def example(question, time, column):
    """One cell of report/cases.py's table on the example of page 1."""
    rows = rows_of(FACTS / "example.txt")
    times = sorted({float(r["Asked at t"]) for r in rows})
    row = next(
        r for r in rows if r["Question"] == question and float(r["Asked at t"]) == times[time]
    )
    return row[column]


def example_gap():
    first, last = (m["t"] for m in moments())
    return f"{last - first:.1f}"


def curve(rows):
    """Coverage and share of right answers when the surest guesses are given first."""
    given = sorted((r for r in rows if r.has_guess), key=lambda r: -r.confidence)
    level = np.array([r.confidence for r in given])
    right = np.cumsum([r.correct for r in given])
    ends = np.append(np.flatnonzero(np.diff(level)), len(given) - 1)  # ties are given together
    return (ends + 1) / len(rows), right[ends] / (ends + 1)


def coverage_plot(run, title):
    if not (RUNS / run).exists():
        raise Missing
    judged = load(RUNS / run)
    return charts.curves(title, {s: curve(judged[s]) for s in charts.COLORS})


def legend():
    return charts.legend(NAMES)


def short(path, other):
    """'3.4 (1.2 to 5.9)': the lead without its unit."""
    return lead(path, other).replace(" points", "")


def ranking():
    """The main result: both kinds of rooms of the second test, at 80% coverage."""
    panels = []
    for name, run in (("Real rooms", REAL), ("Synthetic rooms", SYNTHETIC)):
        shares = {}
        for s in (*FOUR, "latest_view"):
            most = f"has a guess for only {pct(run, s, 'max_coverage')}"
            shares[s] = metric(run, s, "accuracy_at_80") or most
        leads = {s: short(RUNS / run / "compare.txt", s) for s in FOUR[1:]}
        rooms = re.search(r"(\d+) rooms", read(RUNS / run / "table.md"))[1]
        panels.append((f"{name}: {rooms} rooms, {count(run):,} questions", shares, leads))
    return charts.ranking(panels, {s: NAMES[s] for s in (*FOUR, "latest_view")})


def unmatched():
    """What had become of the objects that the published matcher left unmatched on real rooms."""
    text = read(RUNS / "repro_3rscan/output.txt").split("== hungarian matching ==")[0]
    whole = int(
        re.search(r"\((\d+) of (\d+)\)", text[text.index("old place never looked at: ") :])[2]
    )
    count_of = lambda words: int(re.search(rf"{words}: \S+ \((\d+) of {whole}\)", text)[1])  # noqa: E731
    still = count_of("still in the later scan, so not removed")
    unseen = count_of("not in the scan, old place never looked at")
    gone = count_of("listed as removed") + count_of("not in the scan, old place empty")
    parts = [
        ("still in the room", still, "#b45309", "white"),
        ("old place never looked at", unseen, "#d5d9e0", charts.INK),
        ("cannot be told", whole - still - unseen - gone, "#eceef2", charts.INK),
        ("shown to be gone", gone, charts.COLORS["ours"], "white"),
    ]
    words = (
        f"The paper’s rule would call all {whole} of them “removed or added”. Shown to be gone were"
    )
    return figure(charts.segments(parts), f"{words} {gone}.")


def by_case_chart():
    """Ours minus the HiPer-style map at 80% coverage, by what the question involves."""
    panels = []
    for name, folder in (("Real rooms", REAL_MORE), ("Synthetic rooms", SYNTHETIC_MORE)):
        rows = []
        for r in rows_of(folder / "extra.txt", "## Accuracy at 80% coverage by case"):
            gap = r["ours minus persistence_map"]
            if "nan" in gap:
                rows.append((CASE[r["Case"]], None, 0, 0, f"too few ({r['Questions']})"))
                continue
            values = [float(v) for v in re.findall(r"[+-]?\d+\.\d+", gap)]
            words = f"{r['ours']} / {r['persistence_map']}"
            rows.append((CASE[r["Case"]], *values, words))
        panels.append((name, rows))
    return charts.intervals(panels, -20, 20, 10, head="ours / the map")


def exchange_chart():
    """Look-alikes exchanged or half exchanged, at the same coverage: three tests side by side."""
    test, real = FACTS / "exchange_synthetic.txt", RUNS / REAL / "exchange.txt"
    panels = []
    for path, gap, name, rooms in (
        (test, "short", "After 2 to 10 seconds", "synthetic"),
        (test, "long", "After a new visit", "synthetic"),
        (real, "long", "After a new visit", "held-out real"),
    ):
        at = next(
            k for k in rows_of(path, f"## {gap} gap, all pairs")[0] if k.startswith("Swapped at")
        )
        share = at.removeprefix("Swapped at ").removesuffix(" coverage")
        value = lambda s, k, p=path, g=gap: float(exchange_rate(p, g, s, k).rstrip("%")) / 100  # noqa: E731
        words = f"{rooms}, {pairs(path, gap)} pairs, {share} linked"
        found = {s: (value(s, "Swapped at"), value(s, "Half swapped")) for s in FOUR}
        panels.append(((name, words), found))
    names = {s: NAMES[s].replace(" (required)", "") for s in FOUR}
    most = max(a + b for _, found in panels for a, b in found.values())
    return charts.mistakes(panels, names, most)


def detector_chart():
    """Accuracy at 80% coverage with three kinds of boxes."""
    rows = {(r["Boxes"], r["System"]): r for r in rows_of(DETECTOR, "| Boxes | System")}
    kinds = [("full", "boxes from labels"), ("hollow", "boxes of a detector")]
    kinds.append(("diamond", "the same, one box per thing"))
    order = ("usual", "detector", "single")
    found = [
        (s, NAMES[s], [float(rows[b, s]["At 80%"].rstrip("%")) / 100 for b in order]) for s in FOUR
    ]
    return charts.shifts(kinds, found, 45, 85)


def forest():
    """Points at 80% coverage lost when a part is taken out, with 95% intervals."""
    order = ["fitted_on_pairs", "no_calibration", "no_answerability", "single_hypothesis"]
    order += ["one_hop", "sizes_as_measured", "no_outlines", "no_position_spread", "no_visibility"]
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
            told = next(
                r for r in rows_of(CLEAN / "not_told_3rscan.txt") if r["Other system"] == "ours"
            )
            values = re.findall(r"[+-]?\d+\.\d+", told["Difference, points"])
            mid, low, high = (-float(v) for v in values)
            words = f"{mid:+.1f} ({high:+.1f} to {low:+.1f})"
            shown.append((NAMES["told"], mid, high, low, words))
        else:
            shown.append((NAMES["told"], None, 0, 0, "does not apply"))
        panels.append((name, shown))
    return charts.intervals(panels, -5, 15, 5, left=178)


def written():
    """The report with every {{ expression }} filled in, and how many parts still wait."""
    missing = 0

    def fill(m):
        nonlocal missing
        try:
            return str(eval(html.unescape(m[1].strip()), globals()))
        except Missing:
            missing += 1
            return PENDING

    done = re.sub(r"\{\{(.+?)\}\}", fill, read(HERE / "report.html"), flags=re.S)
    note = '<p class="draft">Draft: some results are not in yet.</p>' if missing else ""
    return done.replace("<!--draft-->", note), missing


def build():
    done, missing = written()
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    page = (out / "report.html").resolve()
    page.write_text(done, encoding="utf-8", newline="\n")
    print(f"{page.name}: {missing} parts wait for a result")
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
    options = ["--headless", "--disable-gpu", "--no-pdf-header-footer"]
    target = f"--print-to-pdf={out.resolve() / 'report.pdf'}"
    subprocess.run([browser, *options, target, page.as_uri()], check=True, capture_output=True)
    print("report.pdf written")
    # The same architecture as a picture, for the README.
    page = page.with_name("architecture.html")
    look = "body{margin:12px;width:660px} text{font-family:'Segoe UI',Arial,sans-serif}"
    head = f"<!doctype html><meta charset=utf-8><style>{look}</style>"
    page.write_text(head + drawings.architecture(), encoding="utf-8", newline="\n")
    options = ["--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2"]
    target = f"--screenshot={(HERE / 'figures/architecture.png').resolve()}"
    size = "--window-size=684,384"
    subprocess.run(
        [browser, *options, size, target, page.as_uri()], check=True, capture_output=True
    )


if __name__ == "__main__":
    build()
