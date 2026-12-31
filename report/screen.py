"""A picture of the page of `psm serve` as one sees it after asking a question.

    python report/screen.py CONFIG DATA QUERY_ID OUT.jpg

The page is the real one, opened in Chrome without a window. A script takes the place of the mouse:
it goes to the moment of the question, picks its boxes and asks. The answer comes from the server,
computed from the frames up to that moment.
"""

import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PIL import Image

sys.path[:0] = [str(Path(__file__).parent.parent / "robot")]
import video  # noqa: E402

from psm import serve  # noqa: E402
from psm.cli import read_config, settings_of  # noqa: E402
from psm.io import read_jsonl  # noqa: E402

WIDE, HIGH = 1180, 710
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


def screen(config, data, name, out):
    question = next(q for q in read_jsonl(data / "queries.jsonl") if q["query_id"] == name)
    page = serve.PAGE.read_text(encoding="utf-8")
    page = page.replace("@media (prefers-color-scheme: dark)", "@media not all")  # the light look
    server = serve.server(data, settings_of(config), 0)
    browser = next(p for p in video.CHROME if Path(p).exists())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        serve.PAGE, shot = Path(folder) / "page.html", Path(folder) / "shot.png"
        hand = HAND.replace("QUESTION", json.dumps(question))
        serve.PAGE.write_text(page + hand, encoding="utf-8")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        flags = [
            "--headless",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
        ]
        flags += [f"--user-data-dir={folder}/own", f"--window-size={WIDE},{HIGH}"]
        flags += ["--virtual-time-budget=60000", f"--screenshot={shot}"]
        address = f"http://127.0.0.1:{server.server_port}/"
        subprocess.run([browser, *flags, address], check=True, capture_output=True, timeout=300)
        server.shutdown()
        Image.open(shot).convert("RGB").save(out, quality=88)
    print(f"{out}: {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    screen(read_config(Path(sys.argv[1])), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]))
