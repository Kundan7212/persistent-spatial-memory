"""Ask the memory yourself: `psm serve` with a designed page and example questions to click on.

    python report/ask.py [DATA] [PORT]      DATA: data_robot (default), data_small, or any other
                                            folder with a config.yaml and queries.jsonl

The server and its answers are those of `psm serve`, which stays as it was in the final test. This
file gives its page another look (ask.css) and a few buttons (ask.js). Nothing is loaded from the
network, and only this computer can reach it.
"""

import json
import re
import sys
from pathlib import Path

from psm import serve
from psm.cli import read_config, settings_of
from psm.io import read_jsonl
from psm.runner import SYSTEMS
from psm.schema import QUESTION_TYPES

HERE = Path(__file__).parent
FIELDS = ("query_id", "room", "type", "t", "box_a", "box_b")


def examples(data):
    """For every type the first question that is answered and the first that is not, going by the
    saved answers; without those that are settled by one place alone."""
    saved = {a["query_id"]: a for a in read_jsonl(data / "expected" / "predictions_ours.jsonl")}
    out = []
    for kind in QUESTION_TYPES:
        mine = [q for q in read_jsonl(data / "queries.jsonl") if q["type"] == kind]
        mine = [q for q in mine if saved[q["query_id"]]["reason"] != "same_stay"]
        for said, unknown in (("answered", False), ("unknown", True)):
            fits = (q for q in mine if (saved[q["query_id"]]["value"] == "unknown") == unknown)
            if found := next(fits, None):
                out.append({k: found.get(k) for k in FIELDS} | {"said": said})
    return out


def page(data, settings):
    """The page of `psm serve` with our style sheet in place of its own, and our buttons."""
    text = (Path(serve.__file__).parent / "serve.html").read_text(encoding="utf-8")
    look, more = ((HERE / name).read_text(encoding="utf-8") for name in ("ask.css", "ask.js"))
    text, n = re.subn(r"(?s)<style>.*?</style>", lambda _: f"<style>\n{look}</style>", text)
    saved = (data / "expected" / "predictions_ours.jsonl").exists()
    for key, value in (
        ("/*EXAMPLES*/[]", examples(data) if saved else []),
        ("/*LIMITS*/{}", {name: settings.of(name).threshold for name in SYSTEMS}),
    ):
        more = more.replace(key, json.dumps(value).replace("</", "<\\/"))
    end = text.rindex("</html>")
    if n != 1:
        raise SystemExit("serve.html has no single style sheet")
    return f"{text[:end]}<script>\n{more}</script>\n</html>\n"


class Shown:
    """Stands where serve.py expects the file of its page."""

    def __init__(self, text):
        self.text = text

    def read_bytes(self):
        return self.text.encode()


def main(data="data_robot", port="8000"):
    data = Path(data)
    settings = settings_of(read_config(data / "config.yaml"))
    serve.PAGE = Shown(page(data, settings))
    with serve.server(data, settings, int(port)) as http:
        print(f"open http://127.0.0.1:{http.server_port}/  (Ctrl+C stops it)", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main(*sys.argv[1:])
