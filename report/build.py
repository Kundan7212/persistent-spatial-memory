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
from records import load

HERE, RUNS = Path("report"), Path("runs")
FACTS = RUNS / "v3_facts"  # development rooms, the present version
OLD, MORE = RUNS / "phase4_facts", RUNS / "phase5_facts"  # the version tested first
REAL, SYNTHETIC = "heldout_v3_3rscan", "heldout_v3_synthetic"
REAL_MORE, SYNTHETIC_MORE = RUNS / f"{REAL}_extra", RUNS / f"{SYNTHETIC}_extra"
DEV = {"3rscan": "v3_3rscan_leave_one_out", "synthetic": "v3_synthetic_leave_one_out"}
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
COLORS = {
    "ours": "#0b5cad",
    "persistence_map": "#d9730d",
    "greedy_map": "#7a5195",
    "last_sighting": "#6b7280",
}
PENDING = '<span class="pending">[pending: held-out run]</span>'
DETECTOR = FACTS / "detector_3rscan.txt"  # written by report/detector.py table


class Missing(Exception):
    """Raised by anything that needs an output which does not exist yet."""


def read(path):
    path = Path(path)
    if not path.exists():
        if "heldout" in path.as_posix() or path == DETECTOR:
            raise Missing
        raise SystemExit(f"FAILED: the report needs {path}")
    return path.read_text(encoding="utf-8")


def metric(run, system, key, part="all"):
    return json.loads(read(RUNS / run / "metrics.json"))["metrics"][system][part][key]


def pct(run, system, key, part="all"):
    v = metric(run, system, key, part)
    if v is None and key == "accuracy_at_80":
        most = metric(run, system, "max_coverage", part)
        return f"not reached (max {100 * most:.0f}%)"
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


def lead(path, other, heading=None):
    """'6.9 points (3.8 to 10.6)': how far the first system is ahead at 80% coverage."""
    row = next(r for r in rows_of(path, heading) if r["Other system"] == other)
    a, b, c = re.findall(r"[+-]?\d+\.\d+", row["Difference, points"])
    return f"{float(a):.1f} points ({float(b):.1f} to {float(c):.1f})"


def table(head, rows, first_left=True):
    def line(cells, tag):
        kinds = ["l"] + ["r"] * (len(cells) - 1) if first_left else ["l"] * len(cells)
        return "".join(f'<{tag} class="{k}">{c}</{tag}>' for c, k in zip(cells, kinds, strict=True))

    body = "".join(
        f"<tr{' class=ours' if 'Ours</b>' in str(r[0]) else ''}>{line(r, 'td')}</tr>" for r in rows
    )
    return f"<table><thead><tr>{line(head, 'th')}</tr></thead><tbody>{body}</tbody></table>"


def label(system):
    return "<b>Ours</b>" if system == "ours" else NAMES[system]


def results(run, part="all"):
    head = ["System", "Answered", "Right when answering", "Right at 80% coverage"]
    head += ["Correct “unknown”", "Needless “unknown”", "AURC", "ECE"]
    keys = ("coverage", "selective_accuracy", "accuracy_at_80")
    more = ("correct_abstention", "missed_answers")
    return table(
        head,
        [
            [
                label(s),
                *(pct(run, s, k, part) for k in keys + more),
                num(run, s, "aurc", part),
                num(run, s, "ece", part),
            ]
            for s in MAIN
        ],
    )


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
            rows.append([label(s), *(c.replace("not reached (max ", "(max&nbsp;") for c in cells)])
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


def outdated(path):
    rows = {r["System"]: r for r in rows_of(path, "## Outdated places")}
    return table(
        ["System", "Left/right answers given", "A or B had moved or left", "Of these wrong"],
        [[label(s), *list(rows[s].values())[1:4]] for s in MAIN],
    )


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
    row = next(r for r in rows_of(FACTS / "feature_ceiling.txt") if r["Version"] == version)
    if key != "Minus ours":
        return row[key]
    a, b, c = re.findall(r"[+-]?\d+\.\d+", row[key])
    return f"{float(a):.1f} points ({float(b):.1f} to {float(c):.1f})"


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


def first_test():
    """What the first version reached in its own held-out run."""
    keys = ("coverage", "selective_accuracy", "accuracy_at_80")
    names = ("answered", "right when answering", "right at 80%")
    head = ["First version", *(f"{w}: {n}" for w in ("Real", "Synthetic") for n in names)]
    runs = ("heldout_3rscan", "heldout_synthetic")
    return table(head, [[label(s), *(pct(r, s, k) for r in runs for k in keys)] for s in MAIN])


def to_write():
    """An explanation that can only be written after the held-out run."""
    raise Missing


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
    )


def cost(run, key, system=None):
    c = json.loads(read(RUNS / run / "run.json"))["cost"]
    return f"{c[key][system] if system else c[key]:.0f}"


def listing(path, heading, limit=14, both=True):
    """The first case under a heading of `psm failures` or `psm disagreements`, as printed.
    `both=False` leaves out what the one-explanation version said."""
    text = read(path)
    block = text[text.index(f"## {heading}") :].split("\n## ")[0].strip().splitlines()
    lines = [x for x in block[1:] if "frames drawn in" not in x][:limit]
    if not both:
        cut = [i for i, x in enumerate(lines) if x.strip().startswith("single_hypothesis:")]
        lines = lines[: cut[0]] if cut else lines
    return f"<pre>{html.escape(chr(10).join([block[0].strip('# '), *lines]))}</pre>"


def picture(path, caption):
    data = base64.b64encode(Path(path).read_bytes()).decode()
    return (
        f'<figure><img src="data:image/png;base64,{data}">'
        f"<figcaption>{caption}</figcaption></figure>"
    )


# -- drawings --------------------------------------------------------------------------------


def text_at(x, y, words, size=11, anchor="middle", fill="#1f2937", extra=""):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" '
        f'fill="{fill}" {extra}>{words}</text>'
    )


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
    judged, w, h, left, top = load(RUNS / run), 330, 215, 42, 24
    x = lambda v: left + v * (w - left - 12)  # noqa: E731
    y = lambda v: top + (1 - (v - 0.4) / 0.6) * (h - top - 36)  # noqa: E731
    out = [f'<svg viewBox="0 0 {w} {h}" width="{w}">', text_at(w / 2, 13, title, 12)]
    for v in (0.4, 0.6, 0.8, 1.0):
        out.append(f'<path d="M{x(0)} {y(v)}H{x(1)}" stroke="#e5e7eb"/>')
        out.append(text_at(x(0) - 5, y(v) + 4, f"{100 * v:.0f}%", 10, "end"))
    for v in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
        out.append(text_at(x(v), h - 22, f"{100 * v:.0f}%", 10))
    out.append(f'<path d="M{x(0.8)} {top}V{y(0.4)}" stroke="#9ca3af" stroke-dasharray="3 3"/>')
    out.append(text_at(x(0.5), h - 6, "share of questions answered", 10))
    for system, color in COLORS.items():
        c, a = curve(judged[system])
        keep = (c > 0.03) & (a >= 0.4)
        path = "L".join(f"{x(i):.1f} {y(j):.1f}" for i, j in zip(c[keep], a[keep], strict=True))
        out.append(f'<path d="M{path}" fill="none" stroke="{color}" stroke-width="1.8"/>')
    return "".join(out) + "</svg>"


def legend():
    return (
        '<p class="legend">'
        + "".join(
            f'<span><i style="background:{c}"></i>{NAMES[s]}</span>' for s, c in COLORS.items()
        )
        + "</p>"
    )


def forest(path, not_told=None):
    """Points at 80% coverage lost when a part is taken out, with 95% intervals."""
    order = ["fitted_on_pairs", "no_calibration", "no_answerability", "single_hypothesis"]
    order += ["one_hop", "sizes_as_measured", "no_outlines", "no_position_spread", "no_visibility"]
    rows = {r["Other system"]: r["Difference, points"] for r in rows_of(path)}
    if not_told is not None:
        told = next(r for r in rows_of(not_told) if r["Other system"] == "ours")
        values = re.findall(r"[+-]?\d+\.\d+", told["Difference, points"])
        mid, low, high = (-float(v) for v in values)
        rows["told"] = f"{mid:+.1f} ({high:+.1f} to {low:+.1f})"
        order.append("told")
    w, h, left = 440, 30 + 24 * len(order), 178
    x = lambda v: left + (v + 5) / 20 * (w - left - 92)  # noqa: E731
    out = [f'<svg viewBox="0 0 {w} {h}" width="{w}">']
    out.append(f'<path d="M{x(0)} 4V{h - 20}" stroke="#6b7280"/>')
    for v in (-5, 0, 5, 10, 15):
        out.append(text_at(x(v), h - 6, f"{v:+d}" if v else "0", 10))
    for i, name in enumerate(order):
        mid, low, high = map(float, re.findall(r"[+-]?\d+\.\d+", rows[name]))
        if not -5 <= low <= high <= 15:
            raise SystemExit(f"FAILED: {name} in {path} does not fit the drawing")
        line, clear = 18 + 24 * i, low > 0
        color = "#0b5cad" if clear else "#9ca3af"
        words = "Several explanations" if name == "single_hypothesis" else NAMES[name]
        out.append(text_at(left - 12, line + 4, words, 11, "end"))
        out.append(
            f'<path d="M{x(low):.1f} {line}H{x(high):.1f}" stroke="{color}" stroke-width="2"/>'
        )
        out.append(f'<circle cx="{x(mid):.1f}" cy="{line}" r="4" fill="{color}"/>')
        out.append(text_at(w - 90, line + 4, rows[name], 9.5, "start"))
    return "".join(out) + "</svg>"


def pipeline():
    boxes = [
        ("Frames up to t", "colour, depth, pose,", "nameless boxes"),
        ("Stays", "one object at one place", "in one visit"),
        ("100 explanations", "which stays are", "the same object"),
        ("Seen empty?", "did depth pass through", "the old place"),
        ("Answer", "calibrated chance, frames,", "or “unknown”"),
    ]
    w, step, wide = 720, 145, 128
    out = [f'<svg viewBox="0 0 {w} 82" width="100%">']
    for i, (a, b, c) in enumerate(boxes):
        x = 4 + i * step
        out.append(
            f'<rect x="{x}" y="8" width="{wide}" height="62" rx="6" fill="#eef4fb" '
            'stroke="#0b5cad"/>'
        )
        out.append(text_at(x + wide / 2, 28, a, 12, extra='font-weight="600"'))
        out += [text_at(x + wide / 2, 45, b, 9.5), text_at(x + wide / 2, 58, c, 9.5)]
        if i:
            out.append(
                f'<path d="M{x - 15} 39H{x - 4}m-5-4l5 4l-5 4" stroke="#374151" fill="none"/>'
            )
    return "".join(out) + "</svg>"


def build():
    text, missing = read(HERE / "report.html"), 0

    def fill(m):
        nonlocal missing
        try:
            return str(eval(html.unescape(m[1].strip()), globals()))
        except Missing:
            missing += 1
            return PENDING

    done = re.sub(r"\{\{(.+?)\}\}", fill, text, flags=re.S)
    note = '<p class="draft">Draft: the held-out results are not in yet.</p>' if missing else ""
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    page = (out / "report.html").resolve()
    page.write_text(done.replace("<!--draft-->", note), encoding="utf-8", newline="\n")
    print(f"{page.name}: {missing} parts wait for the held-out run")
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


if __name__ == "__main__":
    build()
