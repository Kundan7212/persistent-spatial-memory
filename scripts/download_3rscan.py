"""Download 3RScan visits for one split: resumable, size-checked, archive-checked, logged.

You must have accepted the 3RScan terms of use first. Held-out rooms are refused unless
--heldout-archives is given; even then, archives are only checked for integrity, never read.
Usage: python scripts/download_3rscan.py dev
"""

import argparse
import concurrent.futures as cf
import csv
import hashlib
import json
import shutil
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://campar.in.tum.de/public_datasets/3RScan/Dataset"
FILES = ["semseg.v2.json", "labels.instances.annotated.v2.ply", "sequence.zip"]
CHUNK = 1 << 19
LOG = Path("runs/download_log.csv")
MIN_FREE_GB = 5.0


def fetch(url: str, first: int, last: int) -> tuple[bytes, int]:
    error: Exception | None = None
    for attempt in range(8):
        try:
            request = urllib.request.Request(url, headers={"Range": f"bytes={first}-{last}"})
            with urllib.request.urlopen(request, timeout=60) as reply:
                total = int(reply.headers["Content-Range"].split("/")[1])
                data = reply.read()
            if len(data) != min(last, total - 1) - first + 1:
                raise OSError("short read")
            return data, total
        except Exception as exc:  # network errors vary by platform; retried, then raised
            error = exc
            time.sleep(min(60, 2**attempt))
    raise RuntimeError(f"gave up on {url}") from error


def download(url: str, out: Path, pool: cf.ThreadPoolExecutor) -> str:
    """Fetch in pieces into out.part, remembering finished pieces so a restart continues."""
    part, journal = Path(f"{out}.part"), Path(f"{out}.done")
    _, size = fetch(url, 0, 0)
    done = (
        {int(x) for x in journal.read_text().split()}
        if journal.exists() and part.exists()
        else set()
    )
    if not done:
        with open(part, "wb") as f:
            f.truncate(size)
    lock = threading.Lock()

    def piece(i: int) -> None:
        data, _ = fetch(url, i * CHUNK, min(size, (i + 1) * CHUNK) - 1)
        with lock, open(part, "r+b") as f, open(journal, "a") as j:
            f.seek(i * CHUNK)
            f.write(data)
            f.flush()
            j.write(f"{i}\n")

    list(pool.map(piece, [i for i in range((size + CHUNK - 1) // CHUNK) if i not in done]))
    if out.suffix == ".zip":
        with zipfile.ZipFile(part) as z:
            if z.testzip() is not None:
                part.unlink()
                journal.unlink()
                raise RuntimeError(f"corrupt archive {out}")
    digest = hashlib.sha256(part.read_bytes()).hexdigest()
    part.replace(out)
    journal.unlink()
    return digest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["dev", "repro", "heldout", "heldout_v3"])
    parser.add_argument("--heldout-archives", action="store_true")
    parser.add_argument("--connections", type=int, default=12)
    args = parser.parse_args()
    if args.split.startswith("heldout") and not args.heldout_archives:
        raise SystemExit("held-out rooms are not downloaded before Phase 4 (docs/PLAN.md)")
    rooms = json.loads(Path(f"splits/3rscan_{args.split}.json").read_text())["rooms"]
    visits = [v for r in rooms for v in r["visits"]]
    root = Path("data/3rscan/raw") / args.split
    LOG.parent.mkdir(exist_ok=True)
    if not LOG.exists():
        LOG.write_text("finished,split,visit,file,bytes,seconds,sha256\n")
    with cf.ThreadPoolExecutor(args.connections) as pool:
        for n, visit in enumerate(visits, 1):
            (root / visit).mkdir(parents=True, exist_ok=True)
            for name in FILES:
                out = root / visit / name
                if out.exists():
                    continue
                if shutil.disk_usage(root).free < MIN_FREE_GB * 1e9:
                    raise SystemExit("stopping: less than 5 GB free")
                start = time.time()
                digest = download(f"{BASE}/{visit}/{name}", out, pool)
                stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
                row = [
                    stamp,
                    args.split,
                    visit,
                    name,
                    out.stat().st_size,
                    round(time.time() - start),
                    digest,
                ]
                with open(LOG, "a", newline="") as f:
                    csv.writer(f, lineterminator="\n").writerow(row)
            print(f"{n}/{len(visits)} visits", flush=True)
    print("complete")


if __name__ == "__main__":
    main()
