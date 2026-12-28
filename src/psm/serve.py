"""`psm serve`: a small HTTP API over the same code as the evaluation, and a page to click on.

  GET  /                        the page
  GET  /rooms                   rooms with their number of frames and time span
  GET  /rooms/ROOM/frames?t=T   frames seen by time T (default: all), with their boxes
  GET  /rooms/ROOM/frames/ID    the picture of one frame
  POST /ask                     {"room", "type", "t", "box_a": {"frame_id", "box_id"}, "box_b"}
                                gives the answer record, as in a predictions file, and a sentence

A question about a frame later than its own time is refused with status 409: what lies after `t` is
not only left out of the answer, it cannot be asked. Standard library only. Listens on this
computer only, has no login, and serves one data folder read at the start.
"""

from __future__ import annotations

import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from PIL import Image

from psm.explain import in_words
from psm.io import read_room
from psm.perception import Perceiver
from psm.runner import SYSTEMS
from psm.schema import QUESTION_TYPES, BoxRef, Question
from psm.store import AsOfStore, FutureReadError
from psm.systems import Settings, System

PAGE = Path(__file__).with_name("serve.html")
MOST = 10_000  # bytes accepted in a request


class Refused(Exception):
    def __init__(self, status: int, why: str) -> None:
        super().__init__(why)
        self.status = status


class Room:
    """One recording. Keeps a system between questions as long as time does not run backwards."""

    def __init__(self, folder: Path, settings: Settings) -> None:
        self.store, self.settings = AsOfStore(read_room(folder)[0]), settings
        self.perceive, self.lock = Perceiver(), Lock()
        self.running: dict[str, tuple[float, System]] = {}
        self.all = self.store.view(float("inf"))

    def ask(self, name: str, question: Question) -> dict[str, Any]:
        with self.lock:
            asked, system = self.running.get(name, (float("inf"), None))
            if system is None or question.t < asked:
                system = SYSTEMS[name](self.settings.of(name), self.perceive)
            self.running.pop(name, None)  # not kept if the question turns out to be refused
            answer = system.answer(self.store.view(question.t), question)
            self.running[name] = (question.t, system)
        return {**json.loads(answer.record()), "in_words": in_words(answer)}


class Api:
    """Every request as a plain function, so that tests need no network."""

    def __init__(self, data: Path, settings: Settings) -> None:
        folders = sorted(p for p in (data / "obs").iterdir() if p.is_dir())
        self.rooms = {p.name: Room(p, settings) for p in folders}

    def room(self, name: Any) -> Room:
        if not isinstance(name, str) or name not in self.rooms:
            raise Refused(404, f"no room {name!r}")
        return self.rooms[name]

    def get(self, target: str) -> tuple[str, bytes]:
        """Content type and body."""
        url = urlsplit(target)
        parts = [unquote(p) for p in url.path.split("/") if p]
        if not parts:
            return "text/html; charset=utf-8", PAGE.read_bytes()
        if parts == ["rooms"]:
            return as_json([self._about(n, r) for n, r in self.rooms.items()])
        if parts[0] == "rooms" and len(parts) in (3, 4) and parts[2] == "frames":
            room = self.room(parts[1])
            if len(parts) == 3:
                t = number(parse_qs(url.query).get("t", ["inf"])[0], "t")
                return as_json([frame_record(f) for f in room.store.view(t).frames])
            try:
                frame = room.all.frame(parts[3])
            except FutureReadError:
                raise Refused(404, f"no frame {parts[3]!r}") from None
            file = io.BytesIO()
            Image.fromarray(frame.images()[0]).save(file, "JPEG", quality=85)
            return "image/jpeg", file.getvalue()
        raise Refused(404, "unknown address")

    def _about(self, name: str, room: Room) -> dict[str, Any]:
        frames = room.all.frames
        return {"room": name, "frames": len(frames), "first_t": frames[0].t, "last_t": frames[-1].t}

    def ask(self, body: Any) -> dict[str, Any]:
        if not isinstance(body, dict):
            raise Refused(400, "send a JSON object")
        room, kind, system = self.room(body.get("room")), body.get("type"), body.get("system")
        if kind not in QUESTION_TYPES:
            raise Refused(400, f"type must be one of {', '.join(QUESTION_TYPES)}")
        if system is not None and system not in SYSTEMS:
            raise Refused(400, f"system must be one of {', '.join(SYSTEMS)}")
        a, b = reference(body, "box_a"), reference(body, "box_b") if body.get("box_b") else None
        if (b is None) != (kind == "last_seen"):
            raise Refused(400, "last_seen takes one box, the other questions take two")
        question = Question("asked", str(body["room"]), number(body.get("t"), "t"), kind, a, b)
        try:
            return room.ask(system or "ours", question)
        except FutureReadError as error:
            raise Refused(409, str(error)) from None
        except KeyError as error:
            raise Refused(404, str(error.args[0])) from None


def reference(body: dict[str, Any], key: str) -> BoxRef:
    value = body.get(key)
    if not isinstance(value, dict) or not {"frame_id", "box_id"} <= set(value):
        raise Refused(400, f"{key} must hold a frame_id and a box_id")
    return BoxRef(str(value["frame_id"]), str(value["box_id"]))


def number(value: Any, name: str) -> float:
    try:
        found = float(value)
    except (TypeError, ValueError):
        raise Refused(400, f"{name} must be a number") from None
    if found != found:
        raise Refused(400, f"{name} must be a number")
    return found


def frame_record(frame: Any) -> dict[str, Any]:
    boxes = [
        {"box_id": b.box_id, "xyxy": [round(float(v), 1) for v in b.xyxy]} for b in frame.boxes
    ]
    return {"frame_id": frame.frame_id, "t": frame.t, "visit": frame.visit, "boxes": boxes}


def as_json(value: Any) -> tuple[str, bytes]:
    return "application/json", json.dumps(value).encode()


def server(data: Path, settings: Settings, port: int) -> ThreadingHTTPServer:
    api = Api(data, settings)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, kind: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _refuse(self, error: Refused) -> None:
            self._send(error.status, *as_json({"error": str(error)}))

        def do_GET(self) -> None:
            try:
                self._send(200, *api.get(self.path))
            except Refused as error:
                self._refuse(error)

        def do_POST(self) -> None:
            try:
                if self.path != "/ask":
                    raise Refused(404, "unknown address")
                size = self.headers.get("Content-Length", "")
                if not size.isdigit() or int(size) > MOST:
                    raise Refused(400, f"send at most {MOST} bytes, with their length")
                try:
                    body = json.loads(self.rfile.read(int(size)))
                except ValueError:
                    raise Refused(400, "not valid JSON") from None
                self._send(200, *as_json(api.ask(body)))
            except Refused as error:
                self._refuse(error)

        def log_message(self, *args: Any) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
