"""Builds the paper: numbers, tables and figures from the saved outputs, then the PDF with LaTeX.

numbers.tex     every measured number of the text, as \\N{key}; an unknown key stops LaTeX
tables.tex      the large tables
figures/        every drawing as SVG and, printed by Chrome, as vector PDF for LaTeX
paper.pdf       pdflatex and bibtex; the build fails on an undefined reference, on a line that runs
                over its column, and on more than MOST_PAGES pages
All of these files are committed, so paper.tex also compiles by itself, for example on Overleaf.
Usage: python ieee_paper/make.py [figures] [text]     without a word: both
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "report"))

import build  # noqa: E402
import shown  # noqa: E402
from build import (  # noqa: E402
    CLEAN,
    DEV,
    FACTS,
    OLD_DEV,
    REAL,
    REAL_MORE,
    ROBOT_CUES,
    ROBOT_MATCH,
    RUNS,
    SYNTHETIC,
    SYNTHETIC_MORE,
    cell,
    lead,
    metric,
    pct,
    seen,
    short,
)

MOST_PAGES = 10
FIGURES = (
    "opening",
    "architecture",
    "evidence",
    "explain",
    "again",
    "apart",
    "fate",
    "study",
    "result",
    "cases",
    "fates",
    "pairs",
    "parts",
    "worse",
    "robot",
    "examples",
    "times",
    "steps",
)


# -- numbers ---------------------------------------------------------------------------------


def tex(words):
    """Words of the report as LaTeX."""
    for a, b in (
        ("%", r"\%"),
        ("−", "$-$"),
        ("×", r"$\times$"),
        ("–", "--"),
        ("≤", r"$\le$"),
        ("&nbsp;", "~"),
    ):
        words = words.replace(a, b)
    return words


def percent(value):
    return f"{100 * value:.0f}%"


def dev(tier, key):
    return pct(DEV[tier], "ours", key), pct(OLD_DEV[tier], "ours", key)


def one_more(run, how_long):
    """How many points PSM with one explanation is ahead of PSM, by time since the last box."""
    alone, ours = (build.by_gap(run, how_long, s) for s in ("single_hypothesis", "ours"))
    return f"{100 * (build.share(alone) - build.share(ours)):.1f}"


def gap(run, how_long, column, system="ours"):
    """A system, ours if none is named, by how long ago the object was last boxed."""
    return percent(build.share(cell(RUNS / run / "gap.txt", column, Gap=how_long, System=system)))


def moved_again(rooms):
    """The share of things found again that had been moved, in one kind of rooms."""
    text = cell(
        ROBOT_CUES, "Places", "| Rooms | The thing", Rooms=rooms, **{"The thing": "has moved"}
    )
    return re.search(r"\((\d+%)\)", text)[1]


def best_match(column):
    """Of the things found again in the robot's rooms: how often the best earlier place is right."""
    return str(sum(int(r[column]) for r in build.rows_of(ROBOT_MATCH)))


def numbers():
    """{key: words} for the text. Nothing here is typed that a run has measured."""
    repro, repro_real = "runs/repro_flyingshapes/output.txt", "runs/repro_3rscan/output.txt"
    exchange = FACTS / "exchange_synthetic.txt"
    old, new = (
        build.by_case_value(p / "extra_synthetic.txt", "moved", "ours") for p in (build.MORE, CLEAN)
    )
    n = {
        # The assumption that breaks.
        "gone.all": str(build.gone("all")),
        "gone.still": str(build.gone("still")),
        "gone.unseen": str(build.gone("unseen")),
        "gone.shown": str(build.gone("gone")),
        "repro.greedy": seen("88.75%", repro, "88.75"),
        "repro.all": seen("400", repro, "100 scenes, 400 scan pairs"),
        "repro.optimal": seen("90.58%", repro, "hungarian  instance recall 90.58"),
        "forced.of": seen(
            "38 of 143", repro_real, "matched to something else anyway: 26.57% (38 of 143)"
        ),
        "forced.share": seen("27%", repro_real, "matched to something else anyway: 26.57%"),
        "forced.interval": seen(
            "19 to 45%", repro_real, "matched although not offered: 19.3 to 45.2%"
        ),
        "forced.limit": seen(
            "42%", repro_real, "keeping 80% of true matches lets 42% of forced through"
        ),
        "repro.rooms": seen("19", repro_real, "19 rooms, 44 visit pairs"),
        "repro.pairs": seen("44", repro_real, "19 rooms, 44 visit pairs"),
        # The study.
        "real.cannot": percent(metric(REAL, "ours", "unanswerable_share")),
        "syn.cannot": percent(metric(SYNTHETIC, "ours", "unanswerable_share")),
        "real.n": f"{build.count(REAL):,}",
        "syn.n": str(build.count(SYNTHETIC)),
        "labels.real": build.label_calls(REAL),
        "labels.syn": build.label_calls(SYNTHETIC),
        "check.syn": seen(
            "26 of 29", "report/hand_check/result.txt", "29 questions, answerable or not: 26 agree"
        ),
        "check.real": seen(
            "10 of 10", "report/hand_check/result.txt", "10 questions, answerable or not: 10 agree"
        ),
        "late": seen("39 minutes", "runs/freeze_on_github.txt", "no, 39 minutes later"),
        # The method.
        "weights": str(build.fitted_numbers()),
        "weights.sums": str(build.fitted_numbers(sums=True)),
        "places.right": seen("95.9%", "runs/phase3_facts/memory_3rscan.txt", "right object: 95.9%"),
        "tau.real": f"{shown.limit('3rscan'):.2f}",
        "tau.syn": f"{shown.limit('synthetic'):.2f}",
        "space.pairs": seen("55,718", FACTS / "space.txt", "55718 pairs"),
        "space.colour": percent(float(build.alike("colour"))),
        "space.learned": percent(float(build.alike("learned"))),
        "space.all": percent(float(build.alike("all"))),
        "space.best": build.space_cell("all", "All").split(".")[0] + "%",
        "space.best.colour": build.space_cell("colour", "All").split(".")[0] + "%",
        "space.best.learned": percent(build.share(build.space_cell("learned", "All"))),
        "space.many": seen("64", FACTS / "space.txt", "(64 on average)"),
        "gap": build.example_gap(),
        "moved.old": percent(build.share(old)),
        "moved.new": percent(build.share(new)),
        "answered.old": dev("3rscan", "coverage")[1],
        "answered.new": dev("3rscan", "coverage")[0],
        "declined.real.old": dev("3rscan", "correct_abstention")[1],
        "declined.real.new": dev("3rscan", "correct_abstention")[0],
        # The final test.
        "lead.told": lead(REAL_MORE / "compare_not_told.txt", "persistence_map"),
        "real.settled": build.settled(REAL),
        "syn.settled": build.settled(SYNTHETIC),
        "too.sure": seen(
            "3 points", SYNTHETIC_MORE / "notes.txt", "| ours | 960 | 75.6% | 72.6% | +3.0 |"
        ),
        "pos.real": build.centimetres(REAL),
        "stale.ours": seen("17 of 215", REAL_MORE / "extra.txt", "| ours | 215 | 17 | 17 |"),
        "stale.hiper": seen(
            "45 of 169", REAL_MORE / "extra.txt", "| persistence_map | 169 | 45 | 27 |"
        ),
        "stale.cg": seen("92 of 298", REAL_MORE / "extra.txt", "| greedy_map | 298 | 92 | 66 |"),
        "gap.real.near": gap(REAL, "same visit", "At 80%"),
        "gap.real.near.one": one_more(REAL, "same visit"),
        "gap.real.far": gap(REAL, "2 or more visits later", "At 80%"),
        "gap.syn.far.can": gap(SYNTHETIC, "2 or more visits later", "Answerable"),
        "gap.syn.far": gap(SYNTHETIC, "2 or more visits later", "At 80%"),
        "gap.syn.far.one": gap(SYNTHETIC, "2 or more visits later", "At 80%", "single_hypothesis"),
        "taken.back.wrong": str(build.overturned("wrong")),
        "taken.back.right": str(build.overturned("right")),
        # Look-alikes.
        "pairs.ours": build.mistake("real_test", "ours"),
        "pairs.least": build.mistake("real_test", "last_sighting"),
        "pairs.most": build.mistake("real_test", "greedy_map"),
        "pairs.lead": build.mistake("real_test", "persistence_map", gap=True),
        "pairs.syn": build.mistake("synthetic_dev", "ours"),
        "pairs.syn.one": build.mistake("synthetic_dev", "single_hypothesis"),
        "pairs.syn.gain": build.mistake("synthetic_dev", "single_hypothesis", gap=True),
        "pairs.untold": build.mistake("real_dev_not_told", "ours"),
        "pairs.untold.hiper": build.mistake("real_dev", "persistence_map"),
        "swap.ours": build.exchange_rate(exchange, "long", "ours", "Swapped at"),
        "swap.hiper": build.exchange_rate(exchange, "long", "persistence_map", "Swapped at"),
        # Beyond the test.
        "noise.most": build.worst_noise(),
        "noise.leads": build.noise_leads(),
        "looks.lead": build.looks_gap("ours", "persistence_map_features"),
        "det.lead": lead(FACTS / "detector_compare.txt", "persistence_map", "Boxes: detector"),
        "one.lead": lead(FACTS / "detector_compare.txt", "persistence_map", "Boxes: single"),
        "det.right": build.ours_with("detector", "Right"),
        "det.at": build.ours_with("detector", "At 80%"),
        "det.one": build.ours_with("detector", "At 80%", "single_hypothesis"),
        "det.inside": build.detected("detector", "Lie inside another box"),
        "det.ceiling": build.trial("Ceiling: one box per thing, grouped by the truth", "At 80%"),
        "robot.main": build.both("ours", "main"),
        "robot.refit": build.both("ours", "refit"),
        "robot.refit.one": build.both("single_hypothesis", "refit"),
        "robot.looks": build.both("ours", "looks"),
        "robot.moved": moved_again("Robot, two rooms"),
        "syn.moved": moved_again("Synthetic, 16 development rooms"),
        "real.moved": moved_again("Real 3RScan, 12 development rooms"),
        "robot.found": str(sum(int(r["Found again"]) for r in build.rows_of(ROBOT_MATCH))),
        "robot.near": best_match("By nearness only"),
        "robot.colour": best_match("By colour only"),
        "robot.learned": best_match("By a learned look only (DINOv2)"),
        "kinds": build.hint("knows_kind", "Minus ours"),
        # Cost.
        "cost.frame": build.cost(REAL, "perception_ms_per_frame"),
        "cost.question": f"{float(build.cost(REAL, 'query_ms', 'ours')) / 1000:.2f}",
        "cost.memory": build.cost(REAL, "peak_python_memory_mb"),
        "cost.least": seen(
            "2 ms at 34", FACTS / "scaling_3rscan.txt", "| 982 | 34 | 3.5 | 1.9 | 2 |"
        ),
        "cost.most": seen(
            "40 ms at 93", FACTS / "scaling_3rscan.txt", "| 3928 | 93 | 3.9 | 3.1 | 40 |"
        ),
    }
    for tier, run in (("real", REAL), ("syn", SYNTHETIC)):
        for name, s in (
            ("ours", "ours"),
            ("hiper", "persistence_map"),
            ("cg", "greedy_map"),
            ("last", "last_sighting"),
        ):
            n[f"{tier}.at.{name}"] = pct(run, s, "accuracy_at_80")
            n[f"{tier}.answered.{name}"] = pct(run, s, "coverage")
            n[f"{tier}.right.{name}"] = pct(run, s, "selective_accuracy")
            n[f"{tier}.unknown.{name}"] = percent(metric(run, s, "correct_abstention"))
            if s != "ours":
                n[f"{tier}.lead.{name}"] = short(RUNS / run / "compare.txt", s)
                n[f"{tier}.ahead.{name}"] = short(RUNS / run / "compare.txt", s).split(" ")[0]
    for more, tier in ((REAL_MORE, "real"), (SYNTHETIC_MORE, "syn")):
        for state, key in (("now", "observed_now"), ("kept", "remembered")):
            n[f"{tier}.there.{state}"] = percent(build.share(build.there(more, key)))
        n[f"{tier}.empty"] = build.empty_but_there(more)
    for tier in ("3rscan", "synthetic"):
        rows = {
            r["Other system"]: r["Difference, points"]
            for r in build.rows_of(CLEAN / f"ablation_{tier}.txt")
        }
        for part, name in (
            ("fitted_on_pairs", "choice"),
            ("single_hypothesis", "many"),
            ("one_hop", "second"),
        ):
            n[f"part.{tier}.{name}"] = build.points(rows[part]).replace(" points", "")
    return {k: tex(v) for k, v in n.items()}


def write_numbers():
    """The numbers that the text names."""
    used = re.findall(r"\\N\{(.*?)\}", (HERE / "paper.tex").read_text(encoding="utf-8"))
    lines = ["% Written by ieee_paper/make.py from the saved outputs. Do not edit.\n"]
    lines += [
        rf"\expandafter\def\csname n@{k}\endcsname{{{v}}}" + "\n"
        for k, v in numbers().items()
        if k in used
    ]
    (HERE / "numbers.tex").write_text("".join(lines), encoding="utf-8", newline="\n")


# -- tables ----------------------------------------------------------------------------------


def main_table():
    """The final test: both kinds of rooms, all systems. Bold: the best of a column."""
    fair = {0: ("accuracy_at_80", max), 3: ("coverage", max), 7: ("aurc", min), 8: ("ece", min)}
    head = [
        r"System & Right at & \multicolumn{2}{c}{Lead of PSM, points} & Answered & Right of",
        r"& Correct",
        r"& Needless & AURC & ECE \\",
        r"& 80\% coverage & \multicolumn{2}{c}{(95\% interval)} & & these",
        r"& ``unknown'' & ``unknown''",
        r"& $\downarrow$ & $\downarrow$ \\",
    ]
    out = [
        r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}l r r@{\ }l r r r r r r@{}}",
        r"\toprule",
    ]
    out += [" ".join(head)]
    for title, run in (
        (f"Real rooms: 20 rooms, {build.count(REAL):,} questions", REAL),
        (f"Synthetic rooms: 16 rooms, {build.count(SYNTHETIC)} questions", SYNTHETIC),
    ):
        out += [
            r"\midrule",
            rf"\multicolumn{{10}}{{@{{}}l}}{{\textcolor{{deep}}{{\textit{{{title}}}}}}}\\[1pt]",
        ]
        best = {}
        for i, (name, pick) in fair.items():
            values = {s: metric(run, s, name) for s in shown.NAMES}
            best[i] = pick((v, s) for s, v in values.items() if v is not None)[1]
        for s, name in shown.NAMES.items():
            ahead, interval = "", ""
            if metric(run, s, "accuracy_at_80") is not None and s != "ours":
                ahead, interval = short(RUNS / run / "compare.txt", s).split(" ", 1)
            cells = [
                pct(run, s, "accuracy_at_80"),
                ahead,
                interval,
                pct(run, s, "coverage"),
                pct(run, s, "selective_accuracy"),
                pct(run, s, "correct_abstention"),
                pct(run, s, "missed_answers"),
                build.num(run, s, "aurc"),
                build.num(run, s, "ece"),
            ]
            cells = [tex(c) for c in cells]
            cells = [rf"\textbf{{{c}}}" if best.get(i) == s else c for i, c in enumerate(cells)]
            if s == "ours":
                name = r"\ourrow{\textwidth}\textbf{PSM (ours)}"
            out.append(f"{name} & " + " & ".join(cells) + r" \\")
    out += [r"\bottomrule", r"\end{tabular*}"]
    return "\n".join(out)


def input_table():
    """Accuracy at 80% coverage with learned features, and with the boxes of a detector."""
    at = lambda name: cell(build.LOOKS, "At 80%", System=name)  # noqa: E731
    boxes = lambda b, s: cell(build.DETECTOR, "At 80%", "| Boxes | System", Boxes=b, System=s)  # noqa: E731
    out = [r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}l r r r r r@{}}", r"\toprule"]
    out += [r"& \multicolumn{2}{c}{Looks} & \multicolumn{3}{c}{Boxes} \\[-1pt]"]
    out += [r"System & colours & DINOv2 & labels & OWLv2 & one per thing \\", r"\midrule"]
    for s in ("ours", "persistence_map", "greedy_map"):
        cells = [
            at(s),
            at(f"{s}_features"),
            *(boxes(b, s) for b in ("usual", "detector", "single")),
        ]
        cells = [tex(c) for c in cells]
        name = shown.NAMES[s]
        if s == "ours":
            name = r"\ourrow{\columnwidth}\textbf{PSM (ours)}"
            cells = [rf"\textbf{{{c}}}" for c in cells]
        out.append(f"{name} & " + " & ".join(cells) + r" \\")
    out += [r"\bottomrule", r"\end{tabular*}"]
    return "\n".join(out)


def write_tables():
    parts = {"maintable": main_table(), "inputtable": input_table()}
    text = "% Written by ieee_paper/make.py from the saved outputs. Do not edit.\n"
    text += "".join(f"\\newcommand{{\\{name}}}{{%\n{body}}}\n" for name, body in parts.items())
    (HERE / "tables.tex").write_text(text, encoding="utf-8", newline="\n")


# -- figures ---------------------------------------------------------------------------------


def browser():
    known = (
        "google-chrome",
        "chromium",
        "chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    )
    found = next((p for k in known if (p := shutil.which(k))), None)
    if found is None:
        raise SystemExit("FAILED: Chrome is needed to print the figures as PDF")
    return found


def figure(name, chrome, scratch):
    """One drawing as SVG and as a PDF of exactly its size."""
    drawn = getattr(shown, name)()
    (HERE / "figures" / f"{name}.svg").write_text(drawn, encoding="utf-8", newline="\n")
    wide, high = (float(v) for v in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', drawn).groups())
    look = f"@page{{size:{wide}pt {high}pt;margin:0}}html,body{{margin:0;padding:0}}"
    look += f"svg{{display:block;width:{wide}pt;height:{high}pt}}"
    page = scratch / f"{name}.html"
    page.write_text(
        f"<!doctype html><meta charset=utf-8><style>{look}</style>{drawn}", encoding="utf-8"
    )
    target = HERE / "figures" / f"{name}.pdf"
    options = ["--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={target}"]
    subprocess.run([chrome, *options, page.as_uri()], check=True, capture_output=True, timeout=90)
    return f"{name}: {wide:g} x {high:g} pt, {target.stat().st_size / 1024:.0f} kB"


def write_figures(names=FIGURES):
    scratch, chrome = HERE / "out", browser()
    scratch.mkdir(exist_ok=True)
    (HERE / "figures").mkdir(exist_ok=True)
    for name in names:
        print(figure(name, chrome, scratch.resolve()))


# -- LaTeX -----------------------------------------------------------------------------------


def run(*command):
    done = subprocess.run(command, cwd=HERE, capture_output=True, timeout=170)
    return done.returncode, done.stdout.decode("utf-8", "replace")


def compile_paper():
    latex = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-file-line-error"]
    if "MiKTeX" in run("pdflatex", "--version")[1]:
        latex.append("-disable-installer")
    for step in (latex, ["bibtex"], latex, latex):
        code, text = run(*step, "paper")
        if code:
            wrong = [x for x in text.splitlines() if re.search(r":\d+: |^! |rror", x)]
            raise SystemExit("FAILED: " + "\n".join(wrong[:12] or text.splitlines()[-12:]))
    log = (HERE / "paper.log").read_text(encoding="utf-8", errors="replace")
    pages = int(re.search(r"Output written on paper\.pdf \((\d+) pages?", log)[1])
    wrong = [x for x in log.splitlines() if "undefined" in x or "multiply defined" in x]
    wide = [
        x for x in re.findall(r"Overfull \\hbox \(([\d.]+)pt too wide\)", log) if float(x) > 1.5
    ]
    print(f"paper.pdf: {pages} pages, {len(wide)} lines too wide {wide[:8]}")
    if wrong:
        raise SystemExit("FAILED: " + "\n".join(wrong))
    if pages > MOST_PAGES:
        raise SystemExit(f"FAILED: {pages} pages, at most {MOST_PAGES} are allowed")


if __name__ == "__main__":
    asked = sys.argv[1:] or ["figures", "text"]
    if "figures" in asked:
        write_figures([n for n in asked if n in FIGURES] or FIGURES)
    if "text" in asked:
        write_numbers()
        write_tables()
        compile_paper()
