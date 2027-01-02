"""README.md must say what the saved outputs say, and all it points to must be in the repository."""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import unquote

import pytest
from PIL import Image

sys.path.insert(0, "report")
import build
import readme

PAGES = ("README.md", "showcase/README.md", "STATUS.md")
README = Path("README.md").read_text(encoding="utf-8")


def test_the_tables_are_those_of_the_saved_outputs():
    assert readme.filled(README) == README


def test_the_banner_says_what_the_saved_outputs_say():
    with Image.open("showcase/banner.jpg") as picture:
        words = json.loads(picture.info["comment"])
    assert words == readme.facts()
    told = re.search(r'banner\.jpg"[^>]* alt="([^"]+)"', README)[1]
    numbers = [set(re.findall(r"[\d.]*\d%?", text)) for text in (told, json.dumps(words))]
    assert len(numbers[0]) == 6 and numbers[0] <= numbers[1]


def test_the_numbers_outside_the_tables_are_those_of_the_saved_outputs():
    shares = [f"{100 * float(build.alike(cue)):.0f}%" for cue in ("colour", "learned", "all")]
    alike = "{} of the time by colours, {} by learned\nfeatures (DINOv2), and {} by all evidence"
    assert alike.replace("\n", " ").format(*shares) in README
    runs = [build.RUNS / run / "queries.jsonl" for run in (build.REAL, build.SYNTHETIC)]
    asked = [[json.loads(line) for line in build.read(path).splitlines()] for path in runs]
    rooms = [len({q["room"] for q in questions}) for questions in asked]
    assert f"{rooms[0]} real rooms (3RScan) and {rooms[1]} synthetic ones" in README
    told = f"{sum(rooms)} rooms that no version had used, {sum(map(len, asked)):,} questions"
    assert told in README and f"final_test-{sum(rooms)}_unseen_rooms" in README
    assert f"the matching rests on {build.fitted_numbers()} fitted numbers" in README
    assert f"Report (PDF, {build.written()[1]} pages)" in README
    ours, other = (build.mistake("real_test", s) for s in ("ours", "last_sighting"))
    pairs = f"{ours} of the look-alike pairs are linked wrongly, with last sighting {other}"
    assert pairs in README
    by_type = build.rows_of(build.SYNTHETIC_MORE / "types.txt", "| Case")
    same, side, seen = (build.points(r["ours minus persistence_map"]) for r in by_type)
    assert (
        f'"same object?", {same}; for "left or right" it is {side}, for "last seen" {seen}'
        in README
    )
    calls = [build.label_calls(run) for run in (build.REAL, build.SYNTHETIC)]
    assert "by up to {} points (real) and {} (synthetic). Which".format(*calls) in README
    cues = build.rows_of(build.ROBOT_CUES, "| Rooms | The thing")
    robot, made, real = ([r for r in cues if r["Rooms"].startswith(x)] for x in ("Ro", "Sy", "Re"))
    moved = [
        next(re.search(r"\d+%", r["Places"])[0] for r in rooms if r["The thing"] == "has moved")
        for rooms in (robot, real, made)
    ]
    assert f"In these rooms {moved[0]} of the places found in a later visit" in README
    assert f"it is {moved[1]} (real) and {moved[2]} (synthetic)" in README
    found, wrong = (
        sum(int(r[column].split()[0]) for r in robot)
        for column in ("Places", "linked to another thing")
    )
    assert f"linked {wrong} of these {found} places to another thing" in README
    wanted = tomllib.loads(Path("pyproject.toml").read_text())["project"]["requires-python"]
    assert wanted == ">=3.12,<3.14" and "Python-3.12_%7C_3.13" in README


def places(text):
    """The anchors GitHub makes out of the headings of a page."""
    found = []
    for title in re.findall(r"(?m)^#+ (.+)$", text):
        name = re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")
        found.append(f"{name}-{found.count(name)}" if name in found else name)
    return found


@pytest.mark.skipif(not Path(".git").exists(), reason="not a git checkout")
def test_every_link_of_every_page_leads_to_something_in_the_repository():
    listed = subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.split("\n")
    wrong, good = [], 0
    for page in (Path(f) for f in listed if f.endswith(".md")):
        text = re.sub(r"(?s)```.*?```", "", page.read_text(encoding="utf-8"))
        links = re.findall(r"\]\(([^)\s]+)\)|(?:src|href)=\"([^\"]+)\"", text)
        for link in (a or b for a, b in links if not (a or b).startswith("http")):
            path, _, place = unquote(link).partition("#")
            file = (page.parent / path.split("?")[0]) if path else page
            name = file.resolve().relative_to(Path.cwd()).as_posix()
            there = name in listed or any(f.startswith(f"{name}/") for f in listed)
            there = there and (not place or place in places(file.read_text(encoding="utf-8")))
            good += there
            wrong += [] if there else [f"{page}: {link}"]
    assert not wrong and good > 100


@pytest.mark.parametrize("page", PAGES)
def test_nothing_was_left_to_fill_in(page):
    text = Path(page).read_text(encoding="utf-8")
    assert not re.search(r"TIME_|TODO|(?m:^CHECKS$)", text)


def test_the_commands_of_the_readme_run_on_github_after_every_push():
    block = re.search(r"(?s)### A minute or two on a laptop CPU\n\n```\n(.*?)```", README)[1]
    checked = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
    for command in block.splitlines()[1:]:  # the first one installs uv
        assert f"python3 -m {command}\n" in checked
