"""The tables and the pictures of README.md. Every number is looked up in the saved outputs.

    python report/readme.py                          writes the tables into README.md again
    python report/readme.py banner results alike     draws these pictures of showcase/ again; the
                                                     banner needs the robot's recordings

A table stands between <!--name--> and <!--/name-->. The banner also keeps its words as text in the
file. tests/test_readme.py compares both with the outputs.
"""

import json
import re
import sys
from pathlib import Path

import yaml
from PIL import Image

sys.path[:0] = [str(Path(__file__).parent), "robot"]
import build  # noqa: E402
import shown  # noqa: E402

OUT, WIDE = Path("showcase"), 1280
SIX = (*build.FOUR[:1], "single_hypothesis", *build.FOUR[1:], "latest_view")
NAMES = {
    "ours": "**Ours**",
    "single_hypothesis": "Ours, with only the best explanation",
    "persistence_map": "Map built from HiPer's published rules",
    "greedy_map": "Map built from ConceptGraphs' published rules",
    "last_sighting": "Last sighting",
    "latest_view": "Latest view",
}
SHORT = NAMES | {
    "single_hypothesis": "Ours, one explanation",
    "persistence_map": "HiPer-style map",
    "greedy_map": "ConceptGraphs-style map",
}
BOTH = ((build.REAL, build.REAL_MORE), (build.SYNTHETIC, build.SYNTHETIC_MORE))
EXAMPLE = Path("data_robot/expected/predictions_ours.jsonl"), "robot_kitchen_q053"


# -- tables ------------------------------------------------------------------------------------


def table(head, rows, words=1):
    """The first columns, `words` of them, to the left, the others in the middle."""
    line = lambda cells: f"| {' | '.join(cells)} |"  # noqa: E731
    sides = [*["---"] * words, *[":-:"] * (len(head) - words)]
    return "\n".join([line(head), line(sides), *map(line, rows)])


def best(values):
    """The highest share in bold."""
    highest = max(v for v in values if re.fullmatch(r"[\d.]+%", v))
    return [f"**{v}**" if v == highest else v for v in values]


def name(system):
    return SHORT[system] + " (required)" * (system in ("last_sighting", "latest_view"))


def answer():
    """One saved answer, as it is."""
    path, asked = EXAMPLE
    lines = map(json.loads, build.read(path).splitlines())
    (row,) = [r for r in lines if r["query_id"] == asked]
    order = ("query_id", "value", "confidence", "location_status", "evidence", "reason", "guess")
    assert set(order) == set(row)
    body = ",\n".join(f'  "{key}": {json.dumps(row[key])}' for key in order)
    return f"```json\n{{\n{body}\n}}\n```"


def reproduced():
    """Table 2 of Living Scenes: published, and out of our own run."""
    saved = "runs/repro_flyingshapes/"
    four = r"instance (?:recall )?(\S+) +scene (?:recall @25: \S+ )?@50:? (\S+) +@75:? (\S+)"
    four += r" +@100:? (\S+)"
    published = re.search(r"paper +" + four, build.read(saved + "check.txt")).groups()
    mine = re.search(r"greedy +" + four, build.read(saved + "output.txt")).groups()
    return table(
        ["Living Scenes, Table 2", "Instance recall", *(f"Pairs ≥ {n}%" for n in (50, 75, 100))],
        [
            ["Published", *(f"{v}%" for v in published)],
            ["**Reproduced here**", *(f"**{v}%**" for v in mine)],
        ],
    )


def rules():
    """What the reproduction showed, what follows from it, and what that is worth."""
    found = "runs/repro_3rscan/output.txt"
    forced = "matched to something else anyway: 26.57% (38 of 143)"
    gain = build.lead(build.CLEAN / "ablation_synthetic.txt", "fitted_on_pairs")
    empty = " and ".join(build.empty_but_there(more) for _, more in BOTH)
    return table(
        ["What the experiment showed", "The rule", "In the method", "What it is worth"],
        [
            [
                f"{build.seen('38 of 143', found, forced)} objects that were no longer offered "
                "were matched to another one",
                "“New” is always an option",
                "A cost for a new object, fitted on the real choice among all earlier places",
                f"+{gain} on synthetic development rooms",
            ],
            [
                f"{build.gone('still')} of {build.gone('all')} objects without a match were still "
                "in the room",
                "“No match” is not “removed”",
                "Three states of a place: in view now, remembered, seen empty",
                f"{build.there(build.REAL_MORE, 'remembered')} of the “remembered” places still "
                "hold their object (real rooms)",
            ],
            [
                f"{build.gone('unseen')} of these {build.gone('all')} had stood where the camera "
                "did not look again",
                "Only depth proves a place empty",
                "Later pictures look through every old place",
                f"{empty} places called “seen empty” still held their object (real, synthetic "
                f"test); in the real rooms used before it was {build.emptied_before()}",
            ],
        ],
        words=4,
    )


def states():
    """A remembered position and a current one, and how often each was true."""
    told = {
        "observed_now": ("In view now", "The newest picture shows it"),
        "remembered": ("Remembered", "Seen there before. Since then hidden, missed or out of view"),
        "refuted": (
            "Seen empty",
            "Later depth went through the place. Still the answer to “last seen”, never to “now”",
        ),
    }
    rows = []
    for state, (words, meaning) in told.items():
        cells = [f"**{words}**<br>`{state}`", meaning]
        for _, more in BOTH:
            saved = build.rows_of(more / "places.txt")
            (row,) = [r for r in saved if (r["System"], r["Status"]) == ("ours", state)]
            known = int(row["there"]) + int(row["elsewhere or gone"])
            cells.append(f"{row['there']} of {known} ({row['Share there']})")
        rows.append(cells)
    head = ["State of a place", "What it means", "Object really there, real rooms"]
    return table([*head, "… synthetic rooms"], rows, words=2)


def settings():
    """What is assumed, and the two settings that had to be chosen before the final test."""
    frozen = yaml.safe_load(build.read("configs/frozen.yaml"))
    real, made = (frozen["confidence_threshold"][k]["ours"] for k in ("3rscan", "synthetic"))
    silent = build.seen("34 of 960", build.SYNTHETIC_MORE / "notes.txt", "34 of 960:")
    before = [build.by_the_old_rule(run) for run in (build.REAL, build.SYNTHETIC)]
    return table(
        ["Setting or assumption", "Value", "Why, and how it was chosen"],
        [
            [
                "**Position tolerance** of “last seen”",
                f"At most {100 * frozen['position_tolerance_m']:.0f} cm outside the object's true "
                "box, and the right time",
                "On development rooms, with the true identities, so it does not depend on our "
                "matching. By the rule before it, 25 cm from the centre, ours is first in the "
                f"final test as well: {before[0]} in real rooms, {before[1]} in synthetic ones",
            ],
            [
                "**Confidence threshold** of ours",
                f"{real:.2f} in real rooms, {made:.2f} in synthetic ones",
                "The lowest at which 90% of the given answers are right on development rooms. "
                "Every system has its own, by the same rule",
            ],
            [
                "Two boxes in one picture",
                "Two things",
                "True for boxes made from labels. A detector boxes a thing and its parts",
            ],
            [
                "One visit of 3RScan",
                "Nothing moves in it",
                "It is one still scan. Results without this knowledge stand beside the others",
            ],
            [
                "Twins that change places between two visits",
                "Nobody can notice",
                f"Counted and kept: {silent} questions of the synthetic test",
            ],
        ],
        words=3,
    )


def final():
    """Right at 80% coverage in the final test, and how far ours is ahead."""
    rows = []
    for system in SIX:
        cells = [name(system)]
        for run, _ in BOTH:
            value = build.pct(run, system, "accuracy_at_80")
            if system == "ours":
                cells += [f"**{value}**", ""]
            elif system == "latest_view":
                most = build.metric(run, system, "max_coverage")
                cells += [f"(max {100 * most:.1f}%)", ""]
            else:
                cells += [value, build.short(build.RUNS / run / "compare.txt", system)]
        rows.append(cells)
    real, synthetic = (f"{build.count(run):,} questions" for run, _ in BOTH)
    head = ["Right at 80% coverage", f"20 real rooms<br>{real}", "Ours ahead<br>points"]
    return table([*head, f"16 synthetic rooms<br>{synthetic}", "Ours ahead<br>points"], rows)


def kinds(which):
    """Right at 80% coverage, by type of question and by what happened to the things."""
    run, more = BOTH[which]
    given = {"same_object": "Same object?", "left_right": "Left or right now?"}
    given["last_seen"] = "Where and when last seen?"
    rows = []
    for kind, words in given.items():
        values = [build.pct(run, s, "accuracy_at_80", kind) for s in SIX[:-1]]
        rows.append([words, f"{build.count(run, kind)}", *best(values)])
    told = {
        "look_alike": "… with a look-alike in the room",
        "moved": "… about something that was moved",
        "missed_detection": "… with missed detections",
        "appeared": "… about something new",
        "removed": "… about something taken away",
    }
    saved = build.rows_of(more / "cases_every_system.txt")
    for case, words in told.items():
        (row,) = [r for r in saved if r["Case"] == case]
        values = [row[s].replace("-", "not reached") for s in SIX[:-1]]
        rows.append([words, row["Questions"], *best(values)])
    return table(["Right at 80% coverage", "Questions", *(SHORT[s] for s in SIX[:-1])], rows)


def own():
    """What each system does when it may decide itself when to say "unknown"."""
    keys = ("coverage", "selective_accuracy", "correct_abstention")
    rows = [
        [SHORT[s], *(build.pct(run, s, key).replace("–", "") for run, _ in BOTH for key in keys)]
        for s in SIX
    ]
    head = ["Answered", "Of these right", "Correct “unknown”"]
    head = [f"{words}<br>{rooms}" for rooms in ("real", "synthetic") for words in head]
    right = [build.pct(run, "ours", "selective_accuracy") for run, _ in BOTH]
    return (
        f"{table(['At its own threshold', *head], rows)}\n\n"
        "*Each threshold is the lowest at which 90% of the given answers were right on "
        f"development rooms. {build.out_of_reach()} In the final test ours came to {right[0]} in "
        f"real rooms and to {right[1]} in synthetic ones, with their new shapes and colours. "
        "Correct “unknown”: of the questions that nobody can settle, the share that was "
        "declined.*"
    )


def opposite():
    """Ours against the same method that keeps only the best explanation at every step."""
    more, count = build.SYNTHETIC_MORE / "opposite.txt", build.opposite
    other = build.seen("630", build.REAL_MORE / "extra.txt", "630 questions; in 608 both")
    right = "of the 630 different answers, ours is right in 559"
    right = build.seen("559", build.REAL_MORE / "extra.txt", right)
    ours = build.seen("96%", more, "ours: different 0.96")
    alone = build.seen("92%", more, "single_hypothesis: same 0.92")
    return (
        "The alternative is the same method, but it keeps only the single best explanation at "
        f"every step. The two respond differently to {other} of the {build.count(build.REAL):,} "
        f"real questions, and ours is right in {right} of them, mostly because only ours is sure "
        f"enough to give the answer. In {count('Synthetic', 'Opposite answers')} synthetic "
        f"questions they say the opposite: ours is right in {count('Synthetic', 'Ours right')}, "
        f"the alternative in {count('Synthetic', 'The other right')}. The first of these:\n\n"
        "![Four pictures of two visits with barrel A in the first and barrel B in the second]"
        "(report/figures/opposite_ours.jpg)\n\n"
        f"*Same object? Ours: “different”, {ours}. The alternative: “same”, {alone}. When visit 2 "
        "begins only one barrel is boxed, and the best explanation is that A has moved there; the "
        "alternative settles on that. Then an equal barrel is boxed where A had stood. Ours "
        "changes its mind: A never moved, and B is another one.*"
    )


def failures():
    """The four failures of the report, with their frames."""
    notes, found = build.SYNTHETIC_MORE / "notes.txt", build.RUNS / build.SYNTHETIC / "failures.txt"
    silent = build.seen("34 of 960", notes, "34 of 960:")
    stale = build.seen("72%", found, "ours: left  confidence 0.72  (later_lookalike)")
    edge = build.seen("9 of its 10", notes, "9 of these boxes touch the edge of the image")
    told = (
        (
            "swap",
            "Identity swap that nobody could notice",
            "Is A the same as B? “Same”, wrongly. Two equal barrels had changed places between the "
            f"visits, and the pictures look as if nothing had moved. {silent} questions hold such "
            "a change; all stay in the tables",
        ),
        (
            "stale",
            "Outdated location",
            f"Is A left or right of B now? “Left”, {stale}, but A was gone. Table A stood there "
            "only during visit 2, half outside the picture. A barrel of the same blue was linked "
            "with it, and its place was given. Colour and rough size are not a shape",
        ),
        (
            "unanswerable",
            "Too sure from a sliver",
            f"Only the top edge of barrel A was ever in the picture; {edge} boxes touch the "
            "border. So nothing spoke against another green barrel 1.2 m away, and an answer was "
            "given where nobody could know",
        ),
        (
            "needless",
            "Needless “unknown”",
            "A never moved, and in visit 2 both barrels are in view at once, so they are "
            "different. The proof rests on first linking A to its later sighting. On development "
            "rooms such proofs were right less often than direct ones, so it was not trusted",
        ),
    )
    rows = [
        f'<tr>\n<td width="56%"><img src="report/figures/failure_{kind}.jpg" '
        f'alt="Frames of the failure: {title}"></td>\n'
        f"<td><b>{n}. {title}</b><br>{words}.</td>\n</tr>"
        for n, (kind, title, words) in enumerate(told, 1)
    ]
    return "<table>\n" + "\n".join(rows) + "\n</table>"


def cost():
    """Time and memory, as measured in the final test."""

    def spent(system):
        cells = []
        for run, _ in BOTH:
            ms = json.loads(build.read(build.RUNS / run / "run.json"))["cost"]["query_ms"][system]
            cells.append(f"{ms / 1000:.2f} s" if ms >= 100 else f"{ms:.0f} ms")
        return cells

    runs = [run for run, _ in BOTH]
    gpu = {build.cost(run, "peak_gpu_memory_mb") for run in runs}
    assert gpu == {"0.0"}
    read = [f"{build.cost(run, 'perception_ms_per_frame')} ms" for run in runs]
    memory = [f"{build.cost(run, 'peak_python_memory_mb')} MB" for run in runs]
    return table(
        ["Measured in the final test", "20 real rooms", "16 synthetic rooms"],
        [
            ["Reading and storing one picture", *read],
            ["One question, **ours**", *spent("ours")],
            ["One question, HiPer-style map", *spent("persistence_map")],
            ["One question, last sighting", *spent("last_sighting")],
            ["Peak memory of all Python objects", *memory],
            ["GPU memory", "0", "0"],
        ],
    )


def twins():
    """Look-alike pairs that were linked wrongly, all systems at the same coverage."""
    made, real = build.FACTS / "exchange_synthetic.txt", build.RUNS / build.REAL / "exchange.txt"
    head, columns = [], []
    for path, gap, words in (
        (made, "short", "After 2 to 10 seconds<br>synthetic"),
        (made, "long", "After a new visit<br>synthetic"),
        (real, "long", "After a new visit<br>real, final test"),
    ):
        text = build.read(path)
        text = text[text.index(f"## {gap} gap, all pairs") :]
        pairs = re.match(r"## \w+ gap, all pairs: (\d+) pairs", text)[1]
        level = re.search(r"Swapped at (\d+%) coverage", text)[1]
        head.append(f"{words}<br>{pairs} pairs, {level} linked")
        columns.append((path, gap))
    rows = []
    for system in SIX[:-1]:
        cells = [SHORT[system]]
        for path, gap in columns:
            both, one = (
                build.share(build.exchange_rate(path, gap, system, key))
                for key in ("Swapped at", "Half swapped")
            )
            cells.append(f"{wrong(path, gap, system, both + one)}<br>{both:.1%} exchanged")
        rows.append(cells)
    return table(["Pairs of look-alikes linked wrongly", *head], rows)


def wrong(path, gap, system, total):
    """Any wrong link in a pair; saved without rounding for the two gaps with a new visit."""
    if gap == "short":
        return f"**{total:.1%}**" if total < 0.0005 else f"{total:.1%}"
    words = build.mistake("real_test" if build.REAL in str(path) else "synthetic_dev", system)
    assert abs(build.share(words) - total) < 0.0011
    return f"**{words}**" if system == "ours" else words


def robot():
    """The robot's rooms: as submitted, and what was tried afterwards to find the cause."""
    rows = []
    for system in SIX[:-1]:
        cells = [
            build.robot(room, system, "right", run, "{}")
            for run in ("main", "refit", "looks")
            for room in ("kitchen", "living")
        ]
        rows.append([NAMES[system], *cells])
    tried = ("as submitted", "learned in the other room", "and a learned look")
    head = [f"{r}<br>{t}" for t in tried for r in ("Kitchen", "Living area")]
    return table(["Best guesses right, of 120", *head], rows)


TABLES = {
    "answer": answer,
    "reproduced": reproduced,
    "rules": rules,
    "states": states,
    "settings": settings,
    "final": final,
    "kinds-real": lambda: kinds(0),
    "kinds-synthetic": lambda: kinds(1),
    "own": own,
    "opposite": opposite,
    "failures": failures,
    "cost": cost,
    "twins": twins,
    "robot": robot,
}


def filled(text):
    """The text with every table written again."""
    for key, made in TABLES.items():
        start, end = f"<!--{key}-->", f"<!--/{key}-->"
        assert (text.count(start), text.count(end)) == (1, 1), key
        before, after = text.split(start)[0], text.split(end)[1]
        text = f"{before}{start}\n\n{made()}\n\n{end}{after}"
    return text


# -- pictures ----------------------------------------------------------------------------------


def facts():
    """What the banner says: a number, and two lines on what it is."""
    ahead = build.short(build.RUNS / build.REAL / "compare.txt", "last_sighting")
    points, between = ahead.split(" ", 1)
    ours, other = (build.mistake("real_test", s) for s in ("ours", "last_sighting"))
    picture = build.cost(build.REAL, "perception_ms_per_frame")
    question = float(build.cost(build.REAL, "query_ms", "ours")) / 1000
    return [
        [
            build.pct(build.REAL, "ours", "accuracy_at_80"),
            "right at 80% coverage in 20 real rooms",
            "final test, run once",
        ],
        [f"+{points} points", "over last sighting, the required", f"baseline {between}"],
        [ours, "of look-alike pairs linked wrongly after", f"a new visit; last sighting {other}"],
        ["0 GPU", f"{picture} ms per picture, {question:.2f} s per question", "on a laptop CPU"],
    ]


def banner():
    """The name, the task, one thing in five visits, and four results."""
    import film
    from look import BLUE, FINE, INK, SKY, SOFT, Page, slope

    high, told = 470, facts()
    page = Page(WIDE, high, head=0)
    page.image.paste(slope(FINE * WIDE, FINE * high), (0, 0))
    page.text(40, 34, "Computer vision · posed RGB-D · several visits to one room", 17, SKY)
    page.text(38, 60, "Persistent spatial memory", 54, "white", face="half")
    asked = "Is this the same thing as before? Is it left or right of that one?"
    for k, words in enumerate((asked, "Where was it last seen?")):
        page.text(40, 142 + 32 * k, words, 22, (214, 230, 250))
    page.text(40, 222, "Answered only from what the camera had seen by then.", 19, SKY)
    page.text(40, 250, "If the pictures cannot settle it: “unknown”.", 19, SKY)
    size, step, left = 92, 104, 740
    page.line([(left + size / 2, 196), (left + size / 2 + 4 * step, 196)], (88, 138, 200), 2)
    for k, cut in enumerate(film.cuttings()):
        x = left + step * k
        page.paste(cut, x, 84, size, size, 10)
        page.ring(x + size / 2, 196, 6, fill="white")
        page.text(x + size / 2, 210, f"visit {k + 1}", 15, SKY, "ma")
    words = "One mug in five visits of a real robot (ObChange, CC BY 4.0)"
    page.text(left + size / 2 + 2 * step, 242, words, 15, SKY, "ma")
    for k, (number, *rows) in enumerate(told):
        x = 24 + 311 * k
        page.box([x, 312, x + 299, 446], 12, fill="white")
        page.text(x + 18, 322, number, 36, BLUE, face="bold")
        for n, row in enumerate(rows):
            page.text(x + 18, 378 + 24 * n, row, 15.5, INK if n == 0 else SOFT)
    words = json.dumps(told, ensure_ascii=False).encode()
    save(page.image, OUT / "banner.jpg", comment=words)


def results():
    """The chart of the report, on a page of its own."""
    import film
    from look import HEAD, Page

    chart = film.drawn(shown.result(), 1200)
    high = HEAD + 1200 * chart.height / chart.width + 56
    page = Page(WIDE, high, [(16, HEAD + 14, WIDE - 32, high - HEAD - 30)])
    page.title("Final test", "run once, in rooms that no version had used before")
    film.put(page, chart, 40, HEAD + 28, 1200)
    save(page.image, OUT / "results.png")


def alike():
    """Two things that look the same: first "unknown", then a picture settles it."""
    import film
    from look import FINE

    page = film.alike()[-1][0]
    save(page.image.crop((0, 0, FINE * WIDE, FINE * 648)), OUT / "alike.jpg")


def save(picture, out, **more):
    size = 1920, round(1920 * picture.height / picture.width)
    more |= {"subsampling": 0} if out.suffix == ".jpg" else {}
    picture.resize(size, Image.Resampling.LANCZOS).save(out, quality=90, **more)
    print(f"{out}: {size[0]} x {size[1]}, {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    if not sys.argv[1:]:
        page = Path("README.md")
        page.write_text(filled(page.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        print(f"README.md: {len(TABLES)} tables written from the saved outputs")
    for picture in sys.argv[1:]:
        {"banner": banner, "results": results, "alike": alike}[picture]()
