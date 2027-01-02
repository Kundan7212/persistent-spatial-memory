"""The pages in showcase/ must find their files, count as the runs do, and show our answers."""

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
import viewer

from psm.cli import OVERTURNED, SMALL, read_config

SHOWCASE = Path("showcase")
GALLERY = (SHOWCASE / "index.html").read_text(encoding="utf-8")
REPLAYS = {
    "replay_seen_empty": (SMALL, "syn_dev_00_q015"),
    "replay_overturned": (OVERTURNED, "overturned"),
    "robot_replay": (Path("data_robot"), "robot_kitchen_q094"),
}


def test_every_link_of_the_gallery_leads_somewhere():
    links = re.findall(r'(?:src|href|poster)="([^"]+)"', GALLERY)
    parts = {name[1:] for name in links if name.startswith("#")}
    files = {name for name in links if not name.startswith("#")}
    assert parts and parts <= set(re.findall(r'id="([^"]+)"', GALLERY))
    assert len(files) > 15 and all((SHOWCASE / name).is_file() for name in files)
    assert not re.search(r"https?:", GALLERY)  # it works without a network


def test_the_gallery_counts_the_answers_as_they_were():
    counts = re.findall(
        r"<b>(\d+)</b> right</span>.*?<b>(\d+)</b> wrong</span>.*?<b>(\d+)</b> “unknown”", GALLERY
    )
    bars = re.findall(r"flex:(\d+);.*?flex:(\d+);.*?flex:(\d+);", GALLERY)
    clips = Path("runs/robot_facts/clips.txt").read_text(encoding="utf-8").splitlines()
    told = {line.split(":")[0]: tuple(re.findall(r"(\d+) [rw“]", line)) for line in clips}
    names = ("robot_mug", "robot_can", "robot_can_refit", "robot_mug_refit")
    assert counts == bars == [told[name] for name in names]
    told_of = ["The mug in the kitchen", "The chips can in the", "<h3>The chips can</h3>"]
    places = [GALLERY.index(words) for words in [*told_of, "<h3>The mug</h3>"]]
    assert places == sorted(places)  # in this order on the page


@pytest.mark.parametrize("name", REPLAYS)
def test_the_replays_show_what_the_method_answers_now(name):
    """All of it but the pictures themselves, whose bytes may differ between computers."""
    page = (SHOWCASE / f"{name}.html").read_text(encoding="utf-8")
    data, query_id = REPLAYS[name]
    now = viewer.collect(read_config(data / "config.yaml"), data, query_id)
    shown = json.loads(re.search(r"(?m)^const D = (.*?);$", page)[1].replace("<\\/", "</"))
    now = json.loads(json.dumps(now))
    for found in (shown, now):
        for picture in found["pictures"].values():
            del picture["image"]
    assert shown == now
    blank = viewer.PAGE.read_text(encoding="utf-8").split("/*DATA*/null")
    assert page.startswith(blank[0]) and page.endswith(blank[1])
