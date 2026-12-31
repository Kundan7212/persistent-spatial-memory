"""What the large drawings show: takes the values from the saved outputs and has them drawn.

plates.py and graphs.py only draw. Every number a run has measured comes from here, by way of
build.py, so a drawing cannot differ from the tables. Used by the paper and by the report.
"""

import json
import re
from collections import Counter
from colorsys import hsv_to_rgb
from math import erf, hypot, sqrt

import build
import graphs
import numpy as np
import plates
import sketches
from build import CLEAN, FACTS, FOUR, REAL, REAL_MORE, RUNS, SYNTHETIC, SYNTHETIC_MORE, share

from psm.calibrate import calibrated
from psm.explain import WHY
from psm.memory.identity import FEATURES
from psm.perception import GREYS, HUES, SATS

NAMES = {
    "ours": "PSM (ours)",
    "single_hypothesis": "PSM, one explanation",
    "persistence_map": "HiPer-style",
    "greedy_map": "ConceptGraphs-style",
    "last_sighting": "Last sighting",
    "latest_view": "Latest view",
}
# The example of page 1: the things of the first visit by the number of their place, and what the
# sum "it has moved" is made of.
PLACE = {"A": 0, "C": 2, "D": 4, "E": 3, "rack": 1}
MOVED = {
    "|start": ("bias",),
    "|looks": ("color",),
    "|size": ("height", "footprint", "base"),
    "how|far": ("away",),
    "place|empty": ("left",),
}
STORIES = plates.STORIES  # title, place that B would have come from
TESTS = (("Real rooms", REAL, REAL_MORE), ("Synthetic rooms", SYNTHETIC, SYNTHETIC_MORE))
FIVE = ("ours", "single_hypothesis", *FOUR[1:])
KITCHEN = "showcase/robot_mug.json"
# One picture of each visit for the robot's story: when it was taken, in seconds.
MUG = (47.0, 288.0, 443.0, 642.0, 1003.0)


def triple(text):
    """'+3.4 (+1.2 to +5.9)' as three numbers."""
    return [float(v) for v in re.findall(r"[+-]?\d+\.\d+", text)]


def pictures(names):
    return {n: build.content(f"{n}.jpg") for n in names}


# -- the example room ------------------------------------------------------------------------


def said(moment, questions):
    """Rows of (words, answer, confidence) at one of the two moments."""
    out = []
    for words, question in questions:
        answer = build.example(question, moment, "Answer")
        answer = "in view now" if "at x" in answer else answer
        out.append((words, answer, share(build.example(question, moment, "Confidence"))))
    return out


def first():
    return json.loads(build.read(FACTS / "first.json"))


def limit(tier):
    return json.loads(build.read(f"configs/decision_{tier}.json"))["ours"]["threshold"]


def opening():
    asked = (
        ("Is B the bin A?", "Same object?"),
        ("A left of B?", "Is A left or right of B now?"),
    )
    baseline = build.pct(REAL, "last_sighting", "accuracy_at_80")
    fastest = float(build.cost(REAL, "query_ms", "ours")) / 1000
    numbers = (
        (
            build.pct(REAL, "ours", "accuracy_at_80"),
            f"right at 80% coverage|in unseen real rooms|(baseline: {baseline})",
        ),
        (
            f"{build.more_answers(REAL, 'persistence_map')}×",
            "as many answers as|the strongest rival,|and more often right",
        ),
        (
            build.mistake("real_test", "ours"),
            "of look-alike pairs|confused (the rivals:|"
            f"{build.mistake('real_test', 'last_sighting')} and more)",
        ),
        (
            str(build.fitted_numbers()),
            f"fitted weights match|places: no network,|no GPU, {fastest:.2f} s a question",
        ),
    )
    photos = [build.content(f"example_{i}.jpg") for i in (1, 2, 3)]
    answers = [said(n, asked) for n in (0, 1)]
    gap = f"{build.example_gap()} s later"
    return plates.opening(
        first(), build.moments(), photos, answers, limit("synthetic"), numbers, gap
    )


def architecture():
    names = [f"time_{i}" for i in range(1, 9)] + ["see_color", "see_depth"]
    asked = (
        ("Same object?", "Same object?"),
        ("Left or right?", "Is A left or right of B now?"),
        ("Last seen?", "Where and when was A last seen?"),
    )
    moment = build.moments()[0]
    found = [(n, moment["places"][PLACE[n]]["to_b"]["odds"]) for n in "ACDE"]
    shares = [build.b_is(1, str(i)) for _, i in STORIES]
    look = moment["places"][0]["look"]
    return plates.architecture(
        pictures(names), first(), moment, found, shares, said(1, asked), bin_colors(), look
    )


def bin_colors():
    """What each of the 29 colour bins stands for."""
    hues = [(h + 0.5) / HUES for h in range(HUES)]
    found = [hsv_to_rgb(h, s, 0.8) for h in hues for s in (0.4, 0.8)[:SATS]]
    found += [((g + 0.5) / GREYS,) * 3 for g in range(GREYS)]
    return ["#" + "".join(f"{round(255 * v):02x}" for v in c) for c in found]


def evidence():
    """The comparison, all its fitted weights, and the sum for each place that B could be."""
    cues = (
        ("overlap, larger share", "cover_most"),
        ("overlap, smaller share", "cover_least"),
        ("gap, m", "gap"),
        ("distance, m", "center"),
        ("distance, log", "away"),
        ("unlike colours", "color"),
        ("height above floor", "base"),
        ("height, log ratio", "height"),
        ("length, width", "footprint"),
        ("old place empty", "left"),
        ("start", "bias"),
    )
    tiers = [json.loads(build.read(f"configs/identity_{t}.json")) for t in ("3rscan", "synthetic")]
    weights = []
    for _, cue in cues:
        row = []
        for kind in ("piece", "still", "moved"):
            names = (*FEATURES[kind], "bias")
            row += [t[kind][names.index(cue)] if cue in names else None for t in tiers]
        weights.append(row)
    places = build.moments()[0]["places"]
    candidates = []
    for name, i in PLACE.items():
        to_b = places[i]["to_b"]
        parts_ = [sum(to_b[k] for k in keys) for keys in MOVED.values()]
        candidates.append((name, parts_, to_b["odds"]))
    looks = (places[0]["look"], places[7]["look"])
    return graphs.evidence(looks, bin_colors(), cues, weights, candidates, tuple(MOVED))


def explain():
    moment = build.moments()[0]
    shares = [[build.b_is(n, str(i)) for _, i in STORIES] for n in (0, 1)]
    later = f"+{build.example_gap()} s"
    found = [
        ("visit 2", "A’s place is|out of view", moment, shares[0], False),
        (later, "a bin stands|where A was", moment, shares[1], True),
    ]
    return graphs.explain(found, STORIES)


# -- the study -------------------------------------------------------------------------------


def study():
    cards = (
        (
            "Real rooms",
            "3RScan",
            None,
            "scanned again after furniture was|moved, removed or added; boxes|"
            "with noise and misses",
        ),
        (
            "Synthetic rooms",
            "rendered",
            build.content("room_test.jpg"),
            "look-alikes, swaps and removals|on purpose, exact truth, errors in|every camera pose",
        ),
        (
            "Robot’s rooms",
            "ObChange",
            build.content("room_robot.jpg"),
            "a robot passes a kitchen and a|living area five times; small|"
            "things are moved in between",
        ),
    )
    for n, run in ((12, build.DEV["3rscan"]), (20, "heldout_3rscan"), (20, REAL)):
        build.seen("", RUNS / run / "table.md", f"{n} rooms")
    for run in (build.DEV["synthetic"], "heldout_synthetic", SYNTHETIC):
        build.seen("", RUNS / run / "table.md", "16 rooms")
    tests = (
        ("develop", "#b9c3d3", (12, 16, 0)),
        ("first test", "#8db8e6", (20, 16, 0)),
        ("final test", plates.MATCH, (20, 16, 2)),
    )
    cannot = [100 * build.metric(run, "ours", "unanswerable_share") for _, run, _ in TESTS]
    heads = (
        "the pictures|can settle it",
        f"they cannot|({cannot[0]:.0f}% and {cannot[1]:.0f}%)",
    )
    matrix = (
        ("right|answer", ("right", "good"), ("a lucky guess,|not a success", "luck")),
        ("wrong|answer", ("wrong", "bad"), ("wrong", "bad")),
        ("“unknown”", ("needless|“unknown”", "none"), ("correct|“unknown”", "good")),
    )
    return graphs.study(cards, tests, (heads, matrix))


# -- results ---------------------------------------------------------------------------------


def final():
    """Both tests: right at 80% coverage with the leads, and right over all levels of coverage."""
    panels, curves = [], []
    for title, run, _ in TESTS:
        shares = {}
        for s in NAMES:
            most = f"has a guess for at most {build.pct(run, s, 'max_coverage')}"
            shares[s] = build.metric(run, s, "accuracy_at_80") or most
        rows = {r["Other system"]: r for r in build.rows_of(RUNS / run / "compare.txt")}
        leads = {s: triple(rows[s]["Difference, points"]) for s in list(NAMES)[1:5]}
        rooms = re.search(r"(\d+) rooms", build.read(RUNS / run / "table.md"))[1]
        panels.append((title, f"{rooms} rooms, {build.count(run):,} questions", shares, leads))
        judged = build.load(RUNS / run)
        curves.append((f"{title}: % right", {s: build.curve(judged[s]) for s in FOUR}))
    return panels, curves


def result():
    panels, curves_ = final()
    return graphs.result(panels, curves_, trust(), NAMES)


def ranking():
    return graphs.ranking(final()[0], NAMES)


def curves(tall=72):
    return graphs.curves(final()[1], trust(), tall)


def trust(groups=8):
    """Confidence and share of right answers of ours, in groups of equal size."""
    found = []
    for name, run, dash in (("real", REAL, ""), ("synthetic", SYNTHETIC, 'stroke-dasharray="3 2"')):
        rows = [r for r in build.load(RUNS / run)["ours"] if r.has_guess]
        given = np.array(sorted((r.confidence, r.correct) for r in rows), dtype=float)
        parts_ = np.array_split(given, groups)
        found.append(
            (name, dash, [p[:, 0].mean() for p in parts_], [p[:, 1].mean() for p in parts_])
        )
    return found


def cases():
    """Every type of question and every kind of event, all at 80% coverage."""
    types = {
        "same_object": "Same object?",
        "left_right": "Left or right?",
        "last_seen": "Last seen?",
    }
    events = {
        "moved": "moved",
        "appeared": "appeared",
        "removed": "removed",
        "look_alike": "look-alike in the room",
        "no_look_alike": "no look-alike",
        "missed_detection": "missed detection",
    }
    panels = []
    for title, _, more in TESTS:
        saved = build.rows_of(more / "extra.txt", "## Accuracy at 80% coverage by case")
        saved += build.rows_of(more / "no_look_alike.txt") + build.rows_of(more / "types.txt")
        rows = {r["Case"]: r for r in saved}
        groups = []
        for heading, names in (("Question", types), ("What happened to the object", events)):
            found = []
            for case, name in names.items():
                shares = {s: share(rows[case][s]) for s in FOUR if rows[case][s] != "-"}
                gap = rows[case]["ours minus persistence_map"]
                if "nan" in gap:
                    found.append((name, shares, "–", False))
                    continue
                mid, low, high = triple(gap)
                words = f"{mid:+.1f} ({low:.1f} to {high:.1f})".replace("-", "−")
                found.append((name, shares, words, low > 0))
            groups.append((heading, found))
        panels.append((title, groups))
    return graphs.cases(panels, NAMES)


def pairs():
    test, real = FACTS / "exchange_synthetic.txt", RUNS / REAL / "exchange.txt"
    panels = []
    for path, gap, title, rooms in (
        (real, "long", "Real, new visit", "real_test"),
        (test, "long", "Synth., new visit", "synthetic_dev"),
        (test, "short", "Synth., 2–10 s", None),
    ):
        many = re.search(rf"## {gap} gap, all pairs: (\d+) pairs", build.read(path))[1]
        value = lambda s, k, p=path, g=gap: share(build.exchange_rate(p, g, s, k))  # noqa: E731
        found = {}
        for s in FIVE:
            both, one = value(s, "Swapped at"), value(s, "Half swapped")
            words = build.mistake(rooms, s) if rooms else f"{100 * (both + one):.1f}%"
            assert abs(share(words) - both - one) < 0.0011  # the shares are rounded
            found[s] = (both, one, words if both + one else "0")
        panels.append((title, f"{many} pairs", found))
    most = max(a + b for *_, found in panels for a, b, _ in found.values())
    return graphs.pairs(panels, NAMES, most)


def parts():
    """Points at 80% coverage that are lost when a part of the method is taken out."""
    order = {
        "fitted_on_pairs": "fitted on real choices",
        "single_hypothesis": "several explanations",
        "no_answerability": "look-alike rule",
        "one_hop": "second search step",
        "no_outlines": "outlines without depth",
        "no_calibration": "calibration",
        "no_visibility": "seen-empty check",
        "sizes_as_measured": "cut-off sizes",
        "no_position_spread": "position spread",
    }
    panels = []
    for title, tier in (("Real rooms", "3rscan"), ("Synthetic rooms", "synthetic")):
        saved = build.rows_of(CLEAN / f"ablation_{tier}.txt")
        found = {r["Other system"]: triple(r["Difference, points"]) for r in saved}
        shown = [(name, *found[part]) for part, name in order.items()]
        if tier == "3rscan":
            text = build.cell(
                CLEAN / "not_told_3rscan.txt", "Difference, points", **{"Other system": "ours"}
            )
            mid, low, high = (-v for v in triple(text))
            shown.append(("“a visit is still”", mid, high, low))
        else:
            shown.append(("“a visit is still”", None, 0, 0))
        panels.append((title, shown))
    return graphs.parts(panels)


def worse(**size):
    rows = build.rows_of(FACTS / "robustness_synthetic.txt")
    find = {(r["Input"], r["System"]): share(r["At 80%"]) for r in rows}
    usual = "as developed"
    shown = (
        (
            "boxes|missing",
            {
                "0": "no missed boxes",
                "10": usual,
                "25": "25% missed boxes",
                "40%": "40% missed boxes",
            },
        ),
        (
            "box edges|off by",
            {"5": usual, "10": "box edges off by 10%", "20%": "box edges off by 20%"},
        ),
        ("camera pose|off by", {"1": usual, "3": "pose noise x3", "6 cm": "pose noise x6"}),
        ("depth|noise", {"×1": usual, "×3": "depth noise x3", "×6": "depth noise x6"}),
    )
    panels = [
        (title, list(steps), {s: [find[k, s] for k in steps.values()] for s in FOUR})
        for title, steps in shown
    ]
    return graphs.levels(panels, NAMES, (60, 70, 80, 90), 95, **size)


def times():
    """How often the systems are right by how long ago the object was last boxed."""
    panels = []
    for (name, run, _), words in zip(
        TESTS,
        (("same visit", "1 visit", "2+ visits"), ("≤ 5 s", "> 5 s", "1 visit", "2+ visits")),
        strict=True,
    ):
        saved = build.rows_of(RUNS / run / "gap.txt")
        gaps = list(dict.fromkeys(r["Gap"] for r in saved))
        find = {(r["Gap"], r["System"]): share(r["At 80%"]) for r in saved}
        panels.append((name, words, {s: [find[g, s] for g in gaps] for s in FOUR}))
    return graphs.levels(panels, NAMES, (40, 60, 80, 100), 112, told=True, tall=66)


def steps():
    """The first and the final version of the method on the same development questions."""
    panels = []
    for name, tier in (("Real rooms", "3rscan"), ("Synthetic rooms", "synthetic")):
        runs = build.OLD_DEV[tier], build.DEV[tier]
        extra = [path / f"extra_{tier}.txt" for path in (build.MORE, CLEAN)]
        moved = [share(build.by_case_value(p, "moved", "ours")) for p in extra]
        value = lambda key, runs=runs: [build.metric(r, "ours", key) for r in runs]  # noqa: E731
        rows = [("right at 80% coverage", *value("accuracy_at_80")), ("… on moved objects", *moved)]
        rows += [("questions answered", *value("coverage"))]
        rows += [("right when answering", *value("selective_accuracy"))]
        panels.append((name, rows))
    return graphs.steps(panels)


def examples():
    """Three questions of the final test, chosen by the rules in cases.py."""
    cards = []
    for case in json.loads(build.read(FACTS / "cases.json")):
        shown = [(build.content(p["file"]), p["words"]) for p in case["pictures"]]
        answers = [(s, a["words"], a["kind"]) for s, a in case["systems"].items()]
        cards.append((case["title"], shown, case["question"], case["truth"], answers))
    return graphs.examples(cards, NAMES)


def fates():
    """What became of all questions of the final test, at each system's own threshold."""
    kinds = {
        "good": (graphs.GOOD, "right"),
        "none": (graphs.NONE, "“unknown”"),
        "lucky": (graphs.LUCK, "luck"),
        "wrong": (graphs.BAD, "wrong"),
    }
    panels = []
    for name, run, _ in TESTS:
        judged = build.load(RUNS / run)
        for can, title, words in ((True, name, "can be settled"), (False, "", "cannot")):
            shares, rows = {}, []
            for s in FOUR:
                rows = [r for r in judged[s] if r.supported == can]
                right = sum(r.answered and r.correct for r in rows) / len(rows)
                wrong = sum(r.answered and not r.correct for r in rows) / len(rows)
                rest = 1 - right - wrong
                shares[s] = (
                    [("good", right), ("none", rest), ("wrong", wrong)]
                    if can
                    else [("good", rest), ("lucky", right), ("wrong", wrong)]
                )
            panels.append((title, words, shares))
    return graphs.fates(panels, NAMES, kinds)


def fate():
    """The objects that a published matcher left unmatched in real rooms."""
    still, unseen, away = build.gone("still"), build.gone("unseen"), build.gone("gone")
    rest = build.gone("all") - still - unseen - away
    return graphs.fate(
        [
            ("still in the room", still, "#c2570c", "white"),
            ("old place never looked at", unseen, "#cdd5e1", graphs.INK),
            ("cannot|be told", rest, "#e9edf3", graphs.INK),
            ("shown|gone", away, plates.MATCH, "white"),
        ]
    )


def again():
    rows = (("now", "in view now", "observed_now"), ("remembered", "remembered", "remembered"))
    rows += (("empty", "seen empty", "refuted"),)
    return graphs.again(
        [
            (state, words, *(share(build.there(more, key)) for _, _, more in TESTS))
            for state, words, key in rows
        ]
    )


def apart():
    found = json.loads(build.read(FACTS / "space.json"))
    return graphs.apart(
        [
            ("Colours", "29 shares", found["colour"]),
            ("DINOv2", "a learned look", found["learned"]),
            ("All evidence", "our log-odds", found["all"]),
        ]
    )


# -- the robot -------------------------------------------------------------------------------


def mug():
    """One step of the robot's story for each visit, the one closest to the time chosen."""
    steps = json.loads(build.read(KITCHEN))["steps"]
    return [
        min((s for s in steps if s["visit"] == n), key=lambda s: abs(s["t"] - when))
        for n, when in enumerate(MUG)
    ]


def robot():
    """Where is the mug? All answers over five visits, and what other weights and looks give."""
    saved = json.loads(build.read(KITCHEN))
    steps, visits, answers = saved["steps"], [], []
    kind = lambda s: "unknown" if not s["says"] else "right" if s["right"] else "wrong"  # noqa: E731
    said_ = {"right": "found again", "wrong": "wrong: a red bowl", "unknown": "“unknown”"}
    for n, step in enumerate(mug()):
        own = [s for s in steps if s["visit"] == n]
        name = "A" if step["says"] else 1  # in visit 3 the mug is boxed, but not taken for A
        box = next(b[:4] for b in step["boxes"] if b[4] == name)
        words = "first seen" if not n else said_[kind(step)]
        picture = build.content(f"mug_{n + 1}.jpg")
        visits.append((picture, (640, 480), box, words, kind(step)))
        answers.append([(s["confidence"], kind(s)) for s in own])
    panels = []
    for room, title in (("kitchen", "kitchen"), ("living", "living area")):
        value = lambda s, k, room=room: int(build.robot(room, s, "right", k, "{}"))  # noqa: E731
        found = {s: [value(s, k) for k in ("main", "refit", "looks")] for s in FOUR}
        panels.append((title, found))
    marks = ("frozen", "refit", "+ look")
    return graphs.robot(visits, answers, saved["limit"], marks, panels, NAMES)


# -- the smaller drawings of the report ------------------------------------------------------


def hard():
    return sketches.hard([build.content(f"time_{i}.jpg") for i in (4, 5, 7, 8)])


def asked():
    """One real question of each type, as answered in the test on the robot's recordings."""
    folder = build.ROBOT["main"]
    said_ = [json.loads(x) for x in build.read(folder / "predictions_ours.jsonl").splitlines()]
    said_ = {a["query_id"]: a for a in said_}
    known = [json.loads(x) for x in build.read(folder / "queries.jsonl").splitlines()]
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
        a, q, value = said_[i], known[i], said_[i]["value"]
        below = [f"A: {picture_of(q['box_a']['frame_id'])}"]
        facts = [("Because", "their places are linked" if name == "same" else WHY[a["reason"]])]
        if isinstance(value, dict):
            x, y, _ = value["position"]
            below.append(f"answer: {picture_of(value['frame_id'])}")
            facts = [("When", f"{value['t']:.0f} s, asked at {q['t']:.0f} s")]
            value = f"x {x:.2f} m, y {y:.2f} m".replace("-", "−")
        else:
            below.append(f"B: {picture_of(q['box_b']['frame_id'])}")
        facts.append(("Proof", f"{len(a['evidence'])} pictures, named by ID"))
        photos = [build.content(f"ask_{name}_{k}.jpg") for k in (1, 2)]
        out.append((words, photos, below, value, f"{a['confidence']:.1%} sure", facts))
    return sketches.asked(out)


def road():
    """The work step by step, with what came out of each step."""
    before, after = (
        100 * share(build.by_case_value(path / "extra_synthetic.txt", "moved", "ours"))
        for path in (build.MORE, CLEAN)
    )
    real, synthetic = (100 * build.metric(r, "ours", "accuracy_at_80") for r in (REAL, SYNTHETIC))
    kitchen = [build.robot("kitchen", "ours", "right", run, "{}") for run in ("main", "looks")]
    stations = (
        ("Read", "13 systems", "and what each does|with things that|are out of sight", "§2", False),
        ("Reproduce", "4 of 4", "published numbers,|to the last digit", "§2", False),
        (
            "Question",
            f"{build.gone('still')} of {build.gone('all')}",
            "objects “not matched”|were still there",
            "§2",
            False,
        ),
        ("Build, freeze", "100 stories", "at once, and|“unknown” as|an answer", "§3, 4", False),
        (
            "First test",
            "36 rooms",
            "first in real rooms,|level with the best in|synthetic ones",
            "§5",
            True,
        ),
        (
            "Repair, freeze",
            f"{before:.0f} → {after:.0f}%",
            "right on moved objects|(synthetic,|development)",
            "§5",
            False,
        ),
        (
            "Final test",
            f"{real:.0f}%, {synthetic:.0f}%",
            "36 new rooms, real|and synthetic: first|in both",
            "§6",
            True,
        ),
        (
            "Robot test",
            f"{kitchen[0]} → {kitchen[1]}",
            "of 120 in a kitchen:|run once, then|explained",
            "§7",
            True,
        ),
    )
    return sketches.road(stations)


def rules():
    gain = build.lead(CLEAN / "ablation_synthetic.txt", "fitted_on_pairs")
    found = RUNS / "repro_3rscan/output.txt"
    first_ = build.seen("38 of 143", found, "matched to something else anyway: 26.57% (38 of 143)")
    still = build.seen("53 of 137", found, "not removed: 38.69% (53 of 137)")
    unseen = build.seen("61 of 137", found, "(61 of 137)")
    empty = f"{build.empty_but_there(REAL_MORE)}, {build.empty_but_there(SYNTHETIC_MORE)}"
    return sketches.rules(
        (
            (
                (first_, "objects that were not there|were matched to another one"),
                ("“New” is an option", "every match competes|with “a new object”"),
                ("Cost of a new object", "fitted on the real choice|among all earlier places"),
                (f"+{gain.split(' (')[0]}", f"synthetic development|rooms ({gain.split('(')[1]}"),
            ),
            (
                (still, "objects without a match|were still in the room"),
                ("Unmatched ≠ removed", "only “not seen again”,|until it is proven"),
                ("Three states of a place", "in view now, remembered,|seen empty"),
                (
                    build.there(REAL_MORE, "remembered"),
                    "of the “remembered” places|still hold it (real rooms)",
                ),
            ),
            (
                (unseen, "old places had not been|looked at again"),
                ("Only depth proves it", "a later picture must look|through the old place"),
                ("Stored depth", "every 4th row and column,|to look again at old places"),
                (empty, "“seen empty” places still held|it (real, then synthetic)"),
            ),
        )
    )


def future():
    return sketches.future(
        (
            ("later pictures as recorded", "6789"),
            ("their content changed", "!!!!"),
            ("their order shuffled", "8697"),
            ("all of them deleted", ("", "", "", "")),
        )
    )


def chance():
    """The question "where was A last seen?" at the two moments of the example."""
    curves_ = json.loads(build.read("configs/decision_synthetic.json"))["ours"]
    whens = (
        ("visit 2", "A’s place not in view"),
        (f"+{build.example_gap()} s", "a bin stands there"),
    )
    found, lines = [], []
    # Each reason has a curve of its own: a look-alike seen later, or the thing still stands there.
    for m, when, reason in zip(
        build.moments(), whens, ("later_lookalike", "last_stay"), strict=True
    ):
        s = m["last_seen"]
        together, given = s["share"] * s["box"] * s["doubt"], s["calibrated"] >= s["threshold"]
        cells = [f"{100 * v:.0f}%" for v in (s["share"], s["box"])]
        cells += [f"{s['doubt']:.2f}" if s["doubt"] < 1 else "1"]
        cells += [f"{100 * v:.0f}%" for v in (together, s["calibrated"])]
        found.append((*when, *cells, "x, y, t" if given else "unknown", given))
        curve = lambda c, reason=reason: calibrated(curves_["curves"], "last_seen", reason, c)  # noqa: E731
        if abs(curve(together) - s["calibrated"]) > 1e-3:
            raise SystemExit(f"FAILED: the curve for {reason} does not lead to this answer")
        lines.append([(c / 100, curve(c / 100)) for c in range(1, 100)])
    return sketches.chance(found, lines, curves_["threshold"])


def side(gap=0.18, one=0.12, two=0.10):
    """An invented pair of places, to show how a distance and two errors become a chance."""
    p = 0.5 * (1 + erf(gap / hypot(one, two) / sqrt(2)))
    return sketches.side(gap, one, two, f"{100 * p:.0f}%")


def tally():
    """What the questions of the final test contain, as a share of all."""
    shares = []
    for _, run, _ in TESTS:
        questions = [json.loads(x) for x in build.read(RUNS / run / "queries.jsonl").splitlines()]
        tags = Counter(tag for q in questions for tag in q["case_tags"])
        cannot = build.metric(run, "ours", "unanswerable_share")
        shares.append({k: tags[k] / len(questions) for k in build.CASE} | {"unsettled": cannot})
    if not all(v for tier in shares for v in tier.values()):
        raise SystemExit("FAILED: a case in the figure of the questions has no questions")
    names = build.CASE | {"unsettled": "Nobody could know"}
    found = [(words, shares[0][k], shares[1][k]) for k, words in names.items()]
    return sketches.tally(found, ("real rooms", "synthetic rooms"))


def equal():
    """Correct "unknown" when every system answers the same share of the questions."""
    panels, parts_ = [], ("40%", "50%", "60%", "70%", "80%")
    for name, _, more in TESTS:
        saved = build.rows_of(more / "extra.txt", "## At an equal share of answers")
        find = {(r["Share answered"], r["System"]): share(r["Correct 'unknown'"]) for r in saved}
        panels.append((name, parts_, {s: [find[k, s] for k in parts_] for s in FOUR}))
    return graphs.levels(panels, NAMES, (20, 40, 60, 80, 100), 114, told=True, tall=72)


def detector():
    """Accuracy at 80% coverage with three kinds of boxes, on the real development rooms."""
    saved = {
        (r["Boxes"], r["System"]): r for r in build.rows_of(build.DETECTOR, "| Boxes | System")
    }
    kinds = ("usual", "detector", "single")
    found = {s: [share(saved[b, s]["At 80%"]) for b in kinds] for s in FOUR}
    words = ("boxes from labels", "of a detector", "one box per thing")
    panels = [("Real rooms: % right", words, found)]
    return graphs.levels(panels, NAMES, (50, 60, 70, 80), 88, told=True, tall=92)


def carried():
    """How much of what is found on a later visit had been moved, and what finds it again."""
    names = (
        ("Real 3RScan, 12 development rooms", "3RScan rooms"),
        ("Synthetic, 16 development rooms", "synthetic rooms"),
        ("Robot, two rooms", "robot’s rooms"),
    )
    grey, moved = graphs.WHO["latest_view"], []
    for key, name in names:
        at = {"Rooms": key, "The thing": "has moved"}
        text = build.cell(build.ROBOT_CUES, "Places", "| Rooms | The thing", **at)
        value = int(re.search(r"\((\d+)%\)", text)[1])
        moved.append((name, value, plates.LOOK if "robot" in name else grey, f"{value}%"))
    order = (
        ("By nearness only", "nearness alone", grey),
        ("All evidence, as submitted", "all, weights as frozen", graphs.WHO["single_hypothesis"]),
        ("By colour only", "colours alone", grey),
        ("All, weights from the other room", "all, weights of the other room", graphs.WHO["ours"]),
        ("By a learned look only (DINOv2)", "a learned look alone", grey),
    )
    saved = {r["Room"]: r for r in build.rows_of(build.ROBOT_MATCH)}
    whole = sum(int(r["Found again"]) for r in saved.values())
    found = []
    for column, name, color in order:
        value = sum(int(r[column]) for r in saved.values())
        found.append((name, value, color, f"{value} of {whole}"))
    title = f"The best earlier place is the same thing’s ({whole} cases)"
    return sketches.carried((("Moved between two visits", 100, moved), (title, whole, found)))
