"""The paper must say what the saved outputs say, and keep to the form of a conference paper."""

import re
import sys
import zlib
from pathlib import Path

sys.path.insert(0, "ieee_paper")
sys.path.insert(0, "report")
import build
import make
import shown

PAPER = Path("ieee_paper")
TEXT = (PAPER / "paper.tex").read_text(encoding="utf-8")
BODY = re.sub(r"(?m)(?<!\\)%.*$", "", TEXT)  # without comments
FLAT = re.sub(r"\s+", " ", BODY)
TESTS = ((build.REAL, build.REAL_MORE), (build.SYNTHETIC, build.SYNTHETIC_MORE))
SIX = tuple(build.MAIN)
RIVALS = ("persistence_map", "greedy_map", "last_sighting")
AI = (
    "for the literature search, the code, running the experiments, the blind check of labels and "
    "drafting this {}. I set the goals and constraints, approved each phase and its design "
    "decisions, and am responsible for the content. The correction of the label rule before the "
    "held-out run was decided by Claude, at my request to follow common practice.",
    "by a person, but by the AI model that also wrote the label code (Claude). From the pictures "
    "alone it judged whether they settle the question",
)


def at_80(run, system, kind):
    return build.metric(run, system, "accuracy_at_80", kind)


# -- form ------------------------------------------------------------------------------------


def test_the_paper_has_at_most_ten_pages():
    data, pages = (PAPER / "paper.pdf").read_bytes(), 0
    for part in re.findall(rb"stream\r?\n(.*?)endstream", data, flags=re.S):
        try:
            data += zlib.decompressobj().decompress(part)
        except zlib.error:
            continue
    pages = len(re.findall(rb"/Type\s*/Page\b", data))
    assert 0 < pages <= make.MOST_PAGES == 10


def test_the_abstract_is_short_and_stands_alone():
    abstract = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", BODY, re.S)[1]
    assert 150 <= len(re.sub(r"\\N\{.*?\}", "1", abstract).split()) <= 250
    assert "\\cite" not in abstract and "\\ref" not in abstract and "$" not in abstract


def test_figures_and_tables_are_named_in_their_order_and_exist():
    labels = re.findall(r"\\label\{((?:fig|tab):\w+)\}", BODY)
    named = list(dict.fromkeys(re.findall(r"\\ref\{((?:fig|tab):\w+)\}", BODY)))
    assert len(labels) == len(set(labels)) and set(labels) == set(named)
    for kind in ("fig", "tab"):
        assert [x for x in labels if x.startswith(kind)] == [x for x in named if x.startswith(kind)]
    used = re.findall(r"\\includegraphics\[.*?\]\{figures/(\w+)\}", BODY)
    assert sorted(used) == sorted(make.FIGURES)
    assert all(
        (PAPER / "figures" / f"{n}.{kind}").exists() for n in used for kind in ("pdf", "svg")
    )


def test_every_source_is_cited_and_every_citation_has_a_source():
    keys = re.findall(r"@\w+\{([\w-]+),", (PAPER / "refs.bib").read_text(encoding="utf-8"))
    cited = {k.strip() for x in re.findall(r"\\cite\{(.*?)\}", BODY) for k in x.split(",")}
    assert len(keys) == len(set(keys)) and set(keys) == cited


def test_the_use_of_ai_is_told_in_the_same_words_as_in_the_report():
    report = re.sub(r"\s+", " ", build.written()[0])
    for words in AI:
        assert words.format("paper") in FLAT and words.format("report") in report


# -- numbers ---------------------------------------------------------------------------------


def test_the_numbers_and_tables_are_those_of_the_saved_outputs(tmp_path, monkeypatch):
    committed = {n: (PAPER / n).read_text(encoding="utf-8") for n in ("numbers.tex", "tables.tex")}
    (tmp_path / "paper.tex").write_text(TEXT, encoding="utf-8")
    monkeypatch.setattr(make, "HERE", tmp_path)
    make.write_numbers()
    make.write_tables()
    for name, text in committed.items():
        assert (tmp_path / name).read_text(encoding="utf-8") == text, f"{name}: run make.py text"


def test_every_number_named_in_the_text_exists():
    named = set(re.findall(r"\\N\{([a-z\d.]+)\}", BODY))
    assert len(named) > 80 and named <= set(make.numbers())


def test_the_figures_show_the_words_and_numbers_of_the_saved_outputs():
    words = lambda svg: re.findall(r"<text[^>]*>(.*?)</text>", svg, flags=re.S)  # noqa: E731
    for name in make.FIGURES:
        committed = (PAPER / "figures" / f"{name}.svg").read_text(encoding="utf-8")
        assert words(committed) == words(getattr(shown, name)()), f"{name}: run make.py figures"


# -- what the text says in words -------------------------------------------------------------


def test_first_at_equal_coverage_and_on_every_type_of_question():
    for run, _ in TESTS:
        for kind in ("all", "same_object", "left_right", "last_seen"):
            value = {s: at_80(run, s, kind) or 0 for s in SIX}
            assert max(value, key=value.get) == "ours"
        leads = build.rows_of(build.RUNS / run / "compare.txt")
        for row in leads:
            if row["Other system"] in (*RIVALS, "single_hypothesis"):
                assert shown.triple(row["Difference, points"])[1] > 0  # no interval holds zero
    assert "no interval of its lead includes zero" in FLAT


def test_where_a_map_is_ahead():
    behind = []
    for _, more in TESTS:
        table = build.rows_of(more / "extra.txt", "## Accuracy at 80% coverage by case")
        given = {
            r["Case"]: {s: build.share(r[s]) for s in build.FOUR if r[s] != "-"} for r in table
        }
        behind.append({c: max(v.values()) - v["ours"] for c, v in given.items()})
    real, synthetic = ({c for c, gap in b.items() if gap > 0} for b in behind)
    assert real == {"removed"} and synthetic == {"removed", "appeared", "look_alike"}
    assert behind[1]["look_alike"] < 0.01  # "narrowly"
    said = (
        "for removed objects in both tests, and in synthetic rooms for new ones and, narrowly, for"
    )
    assert said in FLAT


def test_ahead_of_the_rivals_however_long_ago_and_close_to_one_half_at_the_end():
    for run, _ in TESTS:
        rows = build.rows_of(build.RUNS / run / "gap.txt")
        for gap in {r["Gap"] for r in rows}:
            v = {r["System"]: build.share(r["At 80%"]) for r in rows if r["Gap"] == gap}
            assert all(v["ours"] > v[s] for s in RIVALS)
            if run == build.SYNTHETIC and gap.startswith("2"):
                assert all(0.4 < x < 0.6 for x in v.values())


def test_what_each_part_is_worth_in_words():
    """Which intervals leave out zero, and so which parts the text may say help where."""
    clear = {}
    for tier in ("3rscan", "synthetic"):
        rows = build.rows_of(build.CLEAN / f"ablation_{tier}.txt")
        clear[tier] = {
            r["Other system"] for r in rows if shown.triple(r["Difference, points"])[1] > 0
        }
    assert clear["3rscan"] == {"single_hypothesis", "no_outlines"}
    moved = {"single_hypothesis", "fitted_on_pairs", "no_answerability", "one_hop"}
    assert clear["synthetic"] == moved
    assert "Calibration and the seen-empty check gain little here" in FLAT


def test_learned_features_gain_nothing_that_can_be_measured():
    rows = build.rows_of(build.LOOKS, "| This | minus this")
    for system in ("ours", "persistence_map", "greedy_map"):
        (row,) = [r for r in rows if (r["This"], r["minus this"]) == (f"{system}_features", system)]
        _, low, high = shown.triple(row["Points at 80% coverage"])
        assert low < 0 < high
    assert "None gains measurably on these rooms" in FLAT


def test_who_leads_in_the_rooms_of_the_robot():
    right = {
        (when, room): {s: int(build.robot(room, s, "right", when, "{}")) for s in build.FOUR}
        for when in ("main", "refit")
        for room in ("kitchen", "living")
    }
    first = {k: max(v, key=v.get) for k, v in right.items()}
    assert first["main", "kitchen"] == "last_sighting"
    assert first["main", "living"] == "persistence_map"
    assert first["refit", "kitchen"] == first["refit", "living"] == "ours"
    assert "last sighting led in the kitchen, the HiPer-style map in the living area" in FLAT


def test_look_alikes_several_explanations_pay_off():
    """Fewer pairs linked wrongly than with one explanation; the synthetic interval is clear."""
    table = build.rows_of(build.FACTS / "pair_mistakes.txt")
    row = {(r["Rooms"], r["System"]): r for r in table}
    gap = shown.triple(row["synthetic_dev", "single_hypothesis"]["Ours minus it, points"])
    assert max(gap) < 0
    for rooms in ("real_test", "synthetic_dev"):
        value = {s: build.share(row[rooms, s]["Any mistake"]) for s in shown.FIVE}
        assert min(value, key=value.get) == "ours"
