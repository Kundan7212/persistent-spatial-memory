"""The API must give the same answers as the evaluation and refuse what lies in the future."""

import json
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from psm.io import read_jsonl, read_room
from psm.runner import SYSTEMS, answer_one
from psm.schema import parse_question
from psm.serve import Api, Refused, server
from tests.conftest import SETTINGS


@pytest.fixture(scope="module")
def api(tiny):
    return Api(tiny, SETTINGS)


def test_answers_equal_a_replay_from_nothing_in_any_order(tiny, api):
    questions = read_jsonl(tiny / "queries.jsonl")[::-3]  # time runs back and forth
    assert len({q["type"] for q in questions}) == 3
    for i, q in enumerate(questions):
        name = list(SYSTEMS)[i % len(SYSTEMS)]
        body = {k: q[k] for k in ("room", "type", "t", "box_a", "box_b") if q.get(k)}
        got = api.ask(body | {"system": name})
        log = read_room(tiny / "obs" / q["room"])[0]
        expected = json.loads(answer_one(name, log, parse_question(q), SETTINGS).record())
        assert got.pop("in_words")
        assert got | {"query_id": q["query_id"]} == expected


def test_a_box_from_the_future_is_refused_and_does_no_harm(tiny, api):
    room = sorted(api.rooms)[0]
    frames = json.loads(api.get(f"/rooms/{room}/frames")[1])
    with_box = [f for f in frames if f["boxes"]]
    early, late = with_box[0], with_box[-1]
    ref = {"frame_id": late["frame_id"], "box_id": late["boxes"][0]["box_id"]}
    body = {"room": room, "type": "last_seen", "t": early["t"], "box_a": ref}
    with pytest.raises(Refused) as error:
        api.ask(body)
    assert error.value.status == 409
    assert api.ask(body | {"t": late["t"]})["guess"] is not None
    seen = json.loads(api.get(f"/rooms/{room}/frames?t={early['t']}")[1])
    assert seen and max(f["t"] for f in seen) <= early["t"]


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"room": "../truth"}, 404),
        ({"room": ["x"]}, 404),
        ({"type": "color"}, 400),
        ({"t": "soon"}, 400),
        ({"t": "nan"}, 400),
        ({"box_a": {"frame_id": "x"}}, 400),
        ({"box_a": None}, 400),
        ({"box_b": {"frame_id": "x", "box_id": "y"}}, 400),
        ({"system": "best"}, 400),
        ({"box_a": {"frame_id": "nowhere", "box_id": "y"}}, 409),
    ],
)
def test_bad_requests_get_a_reason(api, change, status):
    q = {"room": sorted(api.rooms)[0], "type": "last_seen", "t": 1e9}
    with pytest.raises(Refused) as error:
        api.ask(q | {"box_a": {"frame_id": "f", "box_id": "b"}} | change)
    assert error.value.status == status and str(error.value)


def test_over_http(tiny):
    with server(tiny, SETTINGS, 0) as http:
        Thread(target=http.serve_forever, daemon=True).start()
        assert http.server_address[0] == "127.0.0.1"
        base = f"http://127.0.0.1:{http.server_port}"
        assert b"Ask the memory" in urlopen(base).read()
        rooms = json.load(urlopen(f"{base}/rooms"))
        frames = json.load(urlopen(f"{base}/rooms/{rooms[0]['room']}/frames"))
        assert len(frames) == rooms[0]["frames"]
        picture = urlopen(f"{base}/rooms/{rooms[0]['room']}/frames/{frames[0]['frame_id']}")
        assert picture.headers["Content-Type"] == "image/jpeg" and picture.read(2) == b"\xff\xd8"
        q = read_jsonl(tiny / "queries.jsonl")[0]
        reply = json.load(urlopen(Request(f"{base}/ask", json.dumps(q).encode())))
        assert {"value", "confidence", "evidence", "in_words"} <= set(reply)
        for path, body, status in (("/x", None, 404), ("/ask", b"{", 400), ("/ask", b"[]", 400)):
            with pytest.raises(HTTPError) as error:
                urlopen(Request(base + path, body))
            assert error.value.code == status and json.load(error.value)["error"]
        http.shutdown()
