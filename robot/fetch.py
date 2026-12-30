"""Fetch single moments of the robot recordings, not the whole files.

    python robot/fetch.py kitchen scene2 scene3 --rate 3
    python robot/fetch.py kitchen scene2 scene3 --labels

The recordings (ObChange, TU Wien, CC BY 4.0) have 30 pictures per second and 1.1 to 2.3 GB each.
Every block of a recording holds one depth picture, one colour picture and a few robot poses. This
script reads the list of blocks at the end of the file, then only the blocks it wants
(robot/midstream.py). It keeps the pictures, all robot poses it came across, and the list of blocks,
so that more moments can be fetched later. One request at a time; it goes on where it stopped.
With --labels it fetches the labelled surfaces of the objects instead.
"""

from __future__ import annotations

import argparse
import http.client
import io
import json
import re
import struct
import time
import urllib.parse
import urllib.request
import zipfile
import zlib
from pathlib import Path

import bag
import midstream
import numpy as np
from PIL import Image

RECORD = "https://researchdata.tuwien.ac.at/records/y3ggy-hxp10/files/{}.zip?download=1"
ROOMS = {"kitchen": ("Kitchen", "GH30_kitchen"), "living": ("LivingArea", "GH30_living")}
RAW, LABELS = Path("data/robot/raw"), Path("data/robot/labels")
TRAFFIC = Path("data/robot/traffic.txt")
LIMIT = 4.8e9  # bytes in all; 5 GB were allowed
LEAD = 170_000  # compressed bytes before a block, until nothing depends on the unknown any more
MORE = 200_000
BLOCK = 2_000_000  # no block is larger before compression
CHAIN = (
    "odom",
    "base_footprint",
    "base_link",
    "torso_lift_link",
    "head_pan_link",
    "head_tilt_link",
)
STILL = re.compile(r"head_rgbd|head_l_stereo|base_link")


PACE = 1.05  # seconds from one request to the next: the server allows 60 a minute, 1000 an hour


class TrafficLimit(Exception):
    pass


class Remote(io.RawIOBase):
    """A file on the server, read in parts. Every byte is counted."""

    def __init__(self, url: str) -> None:
        ask = urllib.request.Request(url, headers={"Range": "bytes=0-0", "User-Agent": "python"})
        for _ in range(8):
            time.sleep(PACE)
            try:
                with urllib.request.urlopen(ask, timeout=60) as r:
                    self.size, self.url = int(r.headers["Content-Range"].split("/")[1]), r.url
                break
            except urllib.error.HTTPError as e:
                if e.code != 429:
                    raise
                wait = int(e.headers.get("Retry-After") or 60)
                print(f"   answer 429, waiting {wait} s", flush=True)
                time.sleep(min(wait, 3700))
        else:
            raise SystemExit("the server does not answer")
        self.at, self.line, self.last = 0, None, 0.0
        TRAFFIC.parent.mkdir(parents=True, exist_ok=True)
        lines = TRAFFIC.read_text().split() if TRAFFIC.exists() else []
        self.total = sum(map(int, lines))

    def part(self, at: int, count: int) -> bytes:
        if self.total + count > LIMIT:
            raise TrafficLimit(f"{self.total / 1e9:.2f} GB read so far")
        count = min(count, self.size - at)
        where = urllib.parse.urlsplit(self.url)
        wanted = {"Range": f"bytes={at}-{at + count - 1}", "User-Agent": "python"}
        for attempt in range(8):
            time.sleep(max(0.0, self.last + PACE - time.time()))
            self.last = time.time()
            try:
                if self.line is None:
                    self.line = http.client.HTTPSConnection(where.netloc, timeout=90)
                self.line.request("GET", f"{where.path}?{where.query}", headers=wanted)
                answer = self.line.getresponse()
                data = answer.read()
                if answer.status == 206 and len(data) == count:
                    self.total += count
                    with TRAFFIC.open("a") as f:
                        f.write(f"{count}\n")
                    if answer.headers.get("X-Ratelimit-Remaining") == "0":  # 1000 an hour
                        self.last = float(answer.headers.get("X-Ratelimit-Reset") or self.last) + 2
                    return data
                wait = int(answer.headers.get("Retry-After") or 0) or 10 * (attempt + 1)
                print(f"   answer {answer.status}, waiting {wait} s", flush=True)
            except (OSError, http.client.HTTPException) as e:
                wait = 10 * (attempt + 1)
                print(f"   {type(e).__name__}, waiting {wait} s", flush=True)
            self.line = None
            time.sleep(min(wait, 3700))
        raise SystemExit("the server does not answer")

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.at

    def seek(self, to: int, whence: int = 0) -> int:
        self.at = [0, self.at, self.size][whence] + to
        return self.at

    def readinto(self, buffer: memoryview) -> int:
        if self.at >= self.size:
            return 0
        data = self.part(self.at, len(buffer))
        buffer[: len(data)] = data
        self.at += len(data)
        return len(data)


class Recording:
    """One ROS bag inside a zip on the server."""

    def __init__(self, remote: Remote, member: zipfile.ZipInfo) -> None:
        self.remote = remote
        local = remote.part(member.header_offset, 30)
        self.begin = member.header_offset + 30 + sum(struct.unpack("<HH", local[26:30]))
        self.packed, self.size = member.compress_size, member.file_size

    def part(self, at: int, count: int) -> bytes:
        at = max(0, at)
        return self.remote.part(self.begin + at, min(count, self.packed - at))

    def open(self) -> dict[str, object]:
        """Topics, camera, fixed transforms and the list of blocks."""
        front = zlib.decompressobj(-15).decompress(self.part(0, 900_000))
        kind, h, _, first = next(bag.records(front, 13, len(front)))
        assert front.startswith(b"#ROSBAG V2.0\n") and kind == bag.BAG
        end = int.from_bytes(h["index_pos"], "little")
        fixed, lens = [], None
        for message in messages(front, first, len(front)):
            topic, data = message
            if topic == "/tf_static":
                fixed += [t for t in bag.transforms(data)]
            elif topic.endswith("camera_info") and lens is None:
                lens = bag.camera(data)
        size = 700_000
        while True:
            back = self.part(self.packed - size, size)
            out, known, _ = midstream.decode(back, midstream.find(back))
            at = len(out) - (self.size - end)
            if at >= 0 and known[at:].all():
                break
            size += 500_000
        topics, chunks = bag.contents(out[at:].tobytes())
        assert len(chunks) == int.from_bytes(h["chunk_count"], "little")
        return {
            "packed": self.packed,
            "size": self.size,
            "end": end,
            "camera": lens,
            "fixed": fixed,
            "topics": topics,
            "chunks": chunks,
        }


def messages(data: bytes, at: int, end: int, topics: dict[int, str] | None = None):
    """(topic, content) of the whole messages in a row of records that starts at `at`."""
    topics = {} if topics is None else topics
    for kind, h, a, b in bag.records(data, at, end):
        if kind == bag.CHUNK:
            yield from messages(data, a, b, topics)
        elif kind == bag.CONNECTION:
            topics[int.from_bytes(h["conn"], "little")] = h["topic"].decode()
        elif kind == bag.MESSAGE:
            yield topics[int.from_bytes(h["conn"], "little")], data[a:b]
    # a block that is cut off at the end is not a whole record: look into it all the same
    last = data.rfind(b"compression=none", at, end) - 8
    if last >= at and end == len(data):
        size = struct.unpack_from("<I", data, last)[0]
        begin = last + 8 + size
        if begin < end and begin + struct.unpack_from("<I", data, begin - 4)[0] > end:
            yield from messages(data, begin, end - 1, topics)


class Reader:
    """Reads chosen blocks of a recording, and learns on the way where they lie."""

    def __init__(self, recording: Recording, about: dict[str, object]) -> None:
        self.r, self.about = recording, about
        self.chunks = [
            bag.Chunk(place, begin, end, {int(c): n for c, n in counts.items()})
            for place, begin, end, counts in about["chunks"]
        ]
        self.places = np.array([c.place for c in self.chunks] + [about["end"]])
        self.starts = np.array([c.begin for c in self.chunks])
        self.topics = {int(k): v for k, v in about["topics"].items()}
        self.anchors = {0: 0, about["size"]: about["packed"]}  # place in the bag: place in the zip

    def guess(self, place: int) -> int:
        """Where a place of the bag lies in the compressed data, from the known ones around it."""
        r, c = np.array(sorted(self.anchors.items()), float).T
        i = int(np.clip(np.searchsorted(r, place), 1, len(r) - 1))
        j = i - 1
        if 1 < i == len(r) - 1:  # nothing behind it has been read: go on as in the last few blocks
            i, j = i - 1, int(np.searchsorted(r, r[i - 1] - 5 * BLOCK))
            j = min(j, i - 1)
        ratio = (c[i] - c[j]) / (r[i] - r[j])
        return int(c[i] + (place - r[i]) * ratio)

    def locate(self, out: bytes, known: np.ndarray) -> int | None:
        """The place in the bag of out[0], from the head of any block inside."""
        at = out.find(b"compression=none")
        while at >= 0:
            if at >= 8 and at + 200 < len(out) and known[at - 8 : at + 200].all():
                begin = at - 8 + 8 + struct.unpack_from("<I", out, at - 8)[0]
                for kind, h, _, _ in bag.records(out, begin, len(out)):
                    if kind == bag.MESSAGE:
                        t = bag.seconds(h["time"])
                        k = int(np.searchsorted(self.starts, t + 1e-6)) - 1
                        if 0 <= k and t <= self.chunks[k].end + 1e-6:
                            return self.chunks[k].place - (at - 8)
                        break
            at = out.find(b"compression=none", at + 1)
        return None

    def block(self, k: int) -> tuple[bytes, int, int]:
        """(decoded bytes, begin and end of block k in them)"""
        place, after = int(self.places[k]), int(self.places[k + 1])
        a, upto, data = self.guess(place) - LEAD, self.guess(after) + 40_000, b""
        for _ in range(10):
            if not data:
                a = max(0, a)
                data = self.r.part(a, upto - a)
            bit = midstream.find(data)
            origin = None
            if bit is not None:
                out, known, places = midstream.decode(data, bit)
                text = out.tobytes()
                origin = self.locate(text, known)
            if origin is None:
                data, a = self.r.part(a - MORE, min(MORE, a)) + data, max(0, a - MORE)
                continue
            for p in self.places[(self.places > origin) & (self.places < origin + len(out))]:
                self.anchors[int(p)] = int(a + np.interp(p - origin, places[:, 1], places[:, 0]))
            begin, end = place - origin, after - origin
            if begin < -BLOCK or begin > len(text):
                each = len(data) / len(text)  # far off: aim again from here
                a, upto, data = int(a + begin * each) - LEAD, int(a + end * each) + 40_000, b""
            elif begin < 0 or not known[begin : min(end, len(known))].all():
                more = min(a, MORE + (int(-0.6 * begin) if begin < 0 else 0))
                data, a = self.r.part(a - more, more) + data, a - more
            elif end > len(text):
                data += self.r.part(a + len(data), int(0.6 * (end - len(text))) + 40_000)
            else:
                return text, begin, end
        raise SystemExit(f"block {k} cannot be read")

    def packed(self, k: int) -> list[int]:
        """Where block k lies in the compressed data, for the next start."""
        return [self.anchors[int(p)] for p in self.places[k : k + 2]]


def wanted(chunks: list[bag.Chunk], topics: dict[int, str], rate: float) -> list[int]:
    """The blocks nearest to `rate` moments per second that hold both pictures."""
    pictures = [c for c, name in topics.items() if name.endswith("image_raw")]
    full = [k for k, c in enumerate(chunks) if all(c.counts.get(p, 0) for p in pictures)]
    times = np.array([chunks[k].end for k in full])
    goals = np.arange(times[0], times[-1] + 1e-3, 1 / rate)
    return sorted({full[int(np.abs(times - g).argmin())] for g in goals})


def save(reader: Reader, k: int, folder: Path) -> dict[str, object]:
    out, begin, _ = reader.block(k)
    row: dict[str, object] = {"block": k, "packed": reader.packed(k)}
    poses = []
    for topic, data in messages(out, begin, len(out), dict(reader.topics)):
        if topic == "/tf":
            poses += [t for t in bag.transforms(data) if t[2] in CHAIN]
        elif topic.endswith("image_raw"):
            kind = "depth" if "depth" in topic else "color"
            if kind not in row:
                t, picture = bag.image(data)
                name = f"{kind}/{k:05d}." + ("png" if kind == "depth" else "jpg")
                (folder / kind).mkdir(parents=True, exist_ok=True)
                how = {} if kind == "depth" else {"quality": 95, "subsampling": 0}
                Image.fromarray(np.ascontiguousarray(picture)).save(folder / name, **how)
                row |= {kind: name, f"t_{kind}": t}
    return row | {"poses": poses}


def labels(remote: Remote, listing: zipfile.ZipFile, room: str, scenes: list[str]) -> None:
    """The surfaces with labelled objects: points, and the points of each object by name."""
    for info in listing.infolist():
        found = re.fullmatch(rf"{room}/(scene\d+)/planes/(\d+)/(\w+)_GT\.anno", info.filename)
        if not found or found[1] not in scenes:
            continue
        for end, name in (
            (".pcd", "surface.pcd"),
            ("_GT.anno", "objects.txt"),
            (".anno", "poses.txt"),
        ):
            item = listing.getinfo(info.filename.replace("_GT.anno", end))
            place = LABELS / room / found[1] / found[2] / name
            if place.exists():
                continue
            data = remote.part(
                item.header_offset, item.compress_size + 30 + 4 * len(item.filename) + 200
            )
            begin = 30 + sum(struct.unpack("<HH", data[26:30]))
            data = data[begin : begin + item.compress_size]
            data = zlib.decompress(data, -15) if item.compress_type else data
            if zlib.crc32(data) != item.CRC:
                raise SystemExit(f"{item.filename} arrived damaged")
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_bytes(data)
        print(f"{info.filename.split('/planes')[0]}, surface {found[2]}", flush=True)


def main() -> None:
    ask = argparse.ArgumentParser(description=__doc__)
    ask.add_argument("room", choices=ROOMS)
    ask.add_argument("scenes", nargs="+")
    ask.add_argument("--rate", type=float, default=3.0)
    ask.add_argument("--labels", action="store_true")
    ask.add_argument("--most", type=int, default=10**9, help="stop after so many moments")
    a = ask.parse_args()
    archive, inside = ROOMS[a.room]
    remote = Remote(RECORD.format("ObChange" if a.labels else archive))
    listing = zipfile.ZipFile(io.BufferedReader(remote, 1 << 16))
    if a.labels:
        return labels(remote, listing, archive, a.scenes)
    for scene in a.scenes:
        folder = RAW / a.room / scene
        folder.mkdir(parents=True, exist_ok=True)
        recording = Recording(remote, listing.getinfo(f"{inside}/{scene}.bag"))
        about = folder / "recording.json"
        if not about.exists():
            about.write_text(json.dumps(recording.open()))
        reader = Reader(recording, json.loads(about.read_text()))
        rows = folder / "frames.jsonl"
        done = [json.loads(x) for x in rows.read_text().splitlines()] if rows.exists() else []
        for row in done:
            if "packed" in row:
                ends = reader.places[row["block"] : row["block"] + 2]
                reader.anchors |= dict(zip(map(int, ends), row["packed"], strict=True))
        have = {row["block"] for row in done}
        todo = [k for k in wanted(reader.chunks, reader.topics, a.rate) if k not in have][: a.most]
        print(f"{a.room} {scene}: {len(todo)} moments to fetch", flush=True)
        began, before = time.time(), remote.total
        for n, k in enumerate(todo, 1):
            row = save(reader, k, folder)
            with rows.open("a") as f:
                f.write(json.dumps(row) + "\n")
            if n % 20 == 0 or n == len(todo):
                used = (remote.total - before) / 1e6
                print(
                    f"   {n} of {len(todo)}, {used:.0f} MB, {used / n:.2f} MB each, "
                    f"{time.time() - began:.0f} s; {remote.total / 1e9:.2f} GB in all",
                    flush=True,
                )


if __name__ == "__main__":
    main()
