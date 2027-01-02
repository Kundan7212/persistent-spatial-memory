"""The designed page to ask on must be the page of `psm serve`, with the same answers."""

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
import ask

from psm import serve
from psm.cli import read_config, settings_of
from psm.io import read_jsonl
from psm.schema import QUESTION_TYPES

ROBOT, SMALL = Path("data_robot"), Path("data_small")


def settings(data):
    return settings_of(read_config(data / "config.yaml"))


@pytest.mark.parametrize("data", [ROBOT, SMALL])
def test_only_the_look_and_the_buttons_are_new(data):
    text = ask.page(data, settings(data))
    own = Path(serve.__file__).with_name("serve.html").read_text(encoding="utf-8")
    bare = [re.sub(r"(?s)<style>.*?</style>", "", t) for t in (own, text)]
    assert "/*EXAMPLES*/" not in text and "/*LIMITS*/" not in text
    assert bare[1].startswith(bare[0][: bare[0].rindex("</html>")])
    assert not re.search(r"https?:|//[a-z]+\.", text)  # nothing comes from the network


@pytest.mark.parametrize("data", [ROBOT, SMALL])
def test_the_examples_get_the_saved_answers(data):
    saved = {a["query_id"]: a for a in read_jsonl(data / "expected" / "predictions_ours.jsonl")}
    found = ask.examples(data)
    assert [(q["type"], q["said"]) for q in found] == [
        (kind, said) for kind in QUESTION_TYPES for said in ("answered", "unknown")
    ]
    api = serve.Api(data, settings(data))
    for q in found:
        keys = ("room", "type", "t", "box_a", "box_b")
        got = api.ask({k: q[k] for k in keys if q[k]} | {"system": "ours"})
        want = saved[q["query_id"]]
        assert (got["value"] == "unknown") == (q["said"] == "unknown")
        assert {k: v for k, v in got.items() if k != "in_words"} | {
            "query_id": q["query_id"]
        } == want


def test_its_server_listens_on_this_computer_only(monkeypatch):
    monkeypatch.setattr(serve, "PAGE", ask.Shown("x"))
    with serve.server(SMALL, settings(SMALL), 0) as http:
        assert http.server_address[0] == "127.0.0.1"
