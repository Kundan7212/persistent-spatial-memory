"""Make a clip from pictures: an animated WebP, or an MP4 without a video program. For the MP4
Chrome encodes, and this file packs.

Chrome, which also prints the report, opens a page from this computer without a window, encodes
every picture as H.264 and hands the pieces back. They are then written as an ordinary MP4 file.
"""

import io
import json
import struct
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

CHROME = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
)
PAGE = """<!doctype html><meta charset="utf-8"><title>clip</title><script type="module">
const ask = async (to, options) => {  // a request may fail when the network changes: try again
  for (let n = 0; ; n++) {
    try { return await fetch(to, options); } catch (e) { if (n === 6) throw `${e} at ${to}`; }
    await new Promise(r => setTimeout(r, 200 * (n + 1)));
  }
};
const send = (to, body) => ask(to, {method: "POST", body});
try {
  const {count, width, height, fps, bitrate} = await (await ask("/info")).json();
  const pieces = [];
  let about = null, wrong = null;
  const encoder = new VideoEncoder({
    output: (piece, meta) => {
      if (meta?.decoderConfig?.description) about = new Uint8Array(meta.decoderConfig.description);
      const data = new Uint8Array(piece.byteLength);
      piece.copyTo(data);
      pieces.push({key: piece.type === "key", at: piece.timestamp, data});
    },
    error: e => { wrong = e; },
  });
  const settings = {codec: "avc1.640028", width, height, bitrate, framerate: fps,
                    latencyMode: "quality", avc: {format: "avc"}};
  if (!(await VideoEncoder.isConfigSupported(settings)).supported) throw "H.264 is not offered";
  encoder.configure(settings);
  for (let i = 0; i < count && !wrong; i++) {
    const picture = await createImageBitmap(await (await ask("/picture/" + i)).blob());
    const frame = new VideoFrame(picture, {timestamp: Math.round(i * 1e6 / fps)});
    encoder.encode(frame, {keyFrame: i % (2 * fps) === 0});
    frame.close();
    picture.close();
    while (encoder.encodeQueueSize > 4) await new Promise(r => setTimeout(r, 5));
  }
  await encoder.flush();
  if (wrong) throw wrong;
  await send("/about", about);
  for (const p of pieces) await send(`/piece/${p.key ? 1 : 0}/${p.at}`, p.data);
  await send("/done", "");
} catch (e) { await send("/failed", String(e)); }
</script>"""


class Stored:
    """Pictures on disk, opened one at a time, so that a long clip needs little memory."""

    def __init__(self, files: list[Path]) -> None:
        self.files = files

    def __len__(self) -> int:
        return len(self.files)

    def __getitem__(self, i: int) -> Image.Image:
        with Image.open(self.files[i]) as picture:
            return picture.convert("RGB")


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        """Closing the browser breaks its open connections; anything else is told."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def atom(name: bytes, *parts: bytes) -> bytes:
    body = b"".join(parts)
    return struct.pack(">I", 8 + len(body)) + name + body


def pack(pieces: list[tuple[bool, bytes]], about: bytes, size: tuple[int, int], fps: int) -> bytes:
    """The encoded pictures as one MP4 file: first the description, then the data in one block."""
    wide, high = size
    n, each = len(pieces), 1000
    scale = fps * each
    turn = struct.pack(">9I", 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
    picture = struct.pack(">6xH16xHHII4xH32sHh", 1, wide, high, 0x480000, 0x480000, 1, b"", 24, -1)
    keys = [i + 1 for i, (key, _) in enumerate(pieces) if key]

    def describe(start: int) -> bytes:
        table = atom(
            b"stbl",
            atom(b"stsd", struct.pack(">II", 0, 1), atom(b"avc1", picture, atom(b"avcC", about))),
            atom(b"stts", struct.pack(">4I", 0, 1, n, each)),
            atom(b"stss", struct.pack(f">{2 + len(keys)}I", 0, len(keys), *keys)),
            atom(b"stsc", struct.pack(">5I", 0, 1, 1, n, 1)),
            atom(b"stsz", struct.pack(f">{3 + n}I", 0, 0, n, *(len(d) for _, d in pieces))),
            atom(b"stco", struct.pack(">3I", 0, 1, start)),
        )
        media = atom(
            b"mdia",
            atom(b"mdhd", struct.pack(">5IHH", 0, 0, 0, scale, n * each, 0x55C4, 0)),
            atom(b"hdlr", struct.pack(">II4s12x", 0, 0, b"vide"), b"pictures\0"),
            atom(
                b"minf",
                atom(b"vmhd", struct.pack(">I8x", 1)),
                atom(b"dinf", atom(b"dref", struct.pack(">II", 0, 1), atom(b"url ", b"\0\0\0\1"))),
                table,
            ),
        )
        head = struct.pack(">6I8xHHHH", 3, 0, 0, 1, 0, n * each, 0, 0, 0, 0)
        return atom(
            b"moov",
            atom(
                b"mvhd",
                struct.pack(">5IIH10x", 0, 0, 0, scale, n * each, 0x10000, 0x100),
                turn + bytes(24) + struct.pack(">I", 2),
            ),
            atom(
                b"trak",
                atom(b"tkhd", head, turn, struct.pack(">II", wide << 16, high << 16)),
                media,
            ),
        )

    kind = atom(b"ftyp", b"isom", struct.pack(">I", 512), b"isomiso2avc1mp41")
    start = len(kind) + len(describe(0)) + 8
    return kind + describe(start) + atom(b"mdat", *(d for _, d in pieces))


def webp(pictures: list[Image.Image], wait: list[int], out: Path, quality: int) -> None:
    """The pictures as an animated WebP, which GitHub plays inside a page (it plays no MP4).
    `wait`: for how many milliseconds each is shown."""
    first, *rest = pictures
    first.save(
        out, save_all=True, append_images=rest, duration=wait, loop=0, quality=quality, method=4
    )
    size, long = out.stat().st_size / 1e6, sum(wait) / 1000
    print(f"{out}: {len(pictures)} pictures, {size:.1f} MB, {long:.0f} s")


def write(pictures, out: Path, fps: int, bitrate: int = 4_000_000, wait: float = 300) -> int:
    """Encode the PIL pictures, all of one size with even sides. Returns the size of the file."""
    size, got = pictures[0].size, {"pieces": {}}
    if any(p.size != size for p in pictures) or size[0] % 2 or size[1] % 2:
        raise ValueError("a clip needs pictures of one size with even sides")
    info = {
        "count": len(pictures),
        "width": size[0],
        "height": size[1],
        "fps": fps,
        "bitrate": bitrate,
    }
    ended = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # the connection stays open

        def log_message(self, *_):
            pass

        def reply(self, kind, body):
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/info":
                self.reply("application/json", json.dumps(info).encode())
            elif self.path.startswith("/picture/"):
                file = io.BytesIO()
                pictures[int(self.path.split("/")[2])].convert("RGB").save(
                    file, "PNG", compress_level=1
                )
                self.reply("image/png", file.getvalue())
            else:
                self.reply("text/html", PAGE.encode())

        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            step = self.path.split("/")
            if step[1] == "about":
                got["about"] = body
            elif step[1] == "piece":
                got["pieces"][int(step[3])] = step[2] == "1", body
            elif step[1] == "failed":
                got["failed"] = body.decode()
            self.reply("text/plain", b"")
            if step[1] in ("done", "failed"):
                ended.set()

    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    program = next((c for c in CHROME if Path(c).exists()), None)
    if program is None:
        raise SystemExit("no Chrome or Edge found")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as own:
        page = f"http://127.0.0.1:{server.server_port}/"
        flags = [
            "--headless=new",
            f"--user-data-dir={own}",
            "--no-first-run",
            "--disable-extensions",
        ]
        browser = subprocess.Popen([program, *flags, page], stderr=subprocess.DEVNULL)
        try:
            in_time = ended.wait(wait)
        finally:
            browser.terminate()
            browser.wait()
            server.shutdown()
    if not in_time or "failed" in got:
        raise SystemExit(f"no clip: {got.get('failed', 'the browser did not finish in time')}")
    times = list(got["pieces"])
    if len(times) != len(pictures) or times != sorted(times):
        raise SystemExit(
            f"no clip: {len(times)} of {len(pictures)} pictures came back, or not in order"
        )
    data = pack(list(got["pieces"].values()), got["about"], size, fps)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return len(data)
