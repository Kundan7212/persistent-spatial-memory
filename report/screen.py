"""Pictures of the pages: report/ask.py after a question was asked, and the replays in showcase/.

    python report/screen.py DATA QUERY_ID OUT.jpg
    python report/screen.py replays                  showcase/*replay*.html, each as .jpg beside it

The pages are the real ones, opened in Chrome without a window. To ask, a script takes the place of
the mouse: it goes to the moment of the question, picks its boxes and asks. The answer comes from
the server, computed from the frames up to that moment.
"""

import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PIL import Image

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent / "robot")]
import ask  # noqa: E402
import video  # noqa: E402

from psm import serve  # noqa: E402
from psm.cli import read_config, settings_of  # noqa: E402
from psm.io import read_jsonl  # noqa: E402

WIDE, HIGH = 1220, 800
HAND = """<script>
(async () => {
  const q = QUESTION, list = $("room");
  while (!frames.length || room !== q.room) {
    if (list.options.length && list.value !== q.room) { list.value = q.room; enter(); }
    await new Promise(done => setTimeout(done, 50));
  }
  at = frames.findLastIndex(f => f.t <= q.t);
  picked = q.box_b ? { A: q.box_a, B: q.box_b } : { A: q.box_a };
  show();
  await ask(q.type);
})();
</script>"""


def shot(address, out, wide=WIDE, high=HIGH, scale=2):
    """What the browser shows at this address."""
    browser = next(p for p in video.CHROME if Path(p).exists())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        file = Path(folder) / "shot.png"
        flags = ["--headless", "--disable-gpu", "--hide-scrollbars"]
        flags += [f"--force-device-scale-factor={scale}", f"--window-size={wide},{high}"]
        flags += [f"--user-data-dir={folder}/own", "--virtual-time-budget=60000"]
        command = [browser, *flags, f"--screenshot={file}", address]
        subprocess.run(command, check=True, capture_output=True, timeout=300)
        Image.open(file).convert("RGB").save(out, quality=88)
    print(f"{out}: {out.stat().st_size / 1e6:.1f} MB")


def screen(data, name, out):
    question = next(q for q in read_jsonl(data / "queries.jsonl") if q["query_id"] == name)
    settings = settings_of(read_config(data / "config.yaml"))
    hand = HAND.replace("QUESTION", json.dumps(question))
    serve.PAGE = ask.Shown(ask.page(data, settings) + hand)
    server = serve.server(data, settings, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    shot(f"http://127.0.0.1:{server.server_port}/", out)
    server.shutdown()


def main(*asked):
    if asked == ("replays",):
        for page in sorted(Path("showcase").glob("*replay*.html")):
            shot(page.resolve().as_uri(), page.with_suffix(".jpg"), 1280, 800, 1.25)
    else:
        data, name, out = asked
        screen(Path(data), name, Path(out))


if __name__ == "__main__":
    main(*sys.argv[1:])
