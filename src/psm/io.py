"""Read and write rooms on disk: manifest.json, frames.jsonl, color/, depth/ (16-bit mm PNG).

Calibration may be given once in the manifest or per frame, since visits can use other cameras.
"""

from __future__ import annotations

import hashlib
import json
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from PIL import Image

from psm.schema import Box, Frame, FrameError, Images
from psm.store import ObservationLog


def _load(color: Path, depth: Path) -> Images:
    for path in (color, depth):
        if not path.exists():
            raise FrameError(f"missing image {path.name}")
    with Image.open(color) as c, Image.open(depth) as d:
        rgb = np.asarray(c.convert("RGB"), dtype=np.uint8)
        return rgb, np.asarray(d, dtype=np.float32) / 1000.0


def read_room(folder: Path) -> tuple[ObservationLog, dict[str, Any]]:
    """Load one room. Raises FrameError, naming the frame, if anything is unusable."""
    manifest = json.loads((folder / "manifest.json").read_text())
    log = ObservationLog()
    for line in (folder / "frames.jsonl").read_text().splitlines():
        r = json.loads(line)
        name = r["frame_id"]
        color = folder / "color" / f"{name}.{manifest['color_format']}"
        log.append(
            Frame(
                frame_id=name,
                t=float(r["t"]),
                visit=int(r["visit"]),
                k_color=np.array(r.get("k_color", manifest.get("k_color")), dtype=float),
                k_depth=np.array(r.get("k_depth", manifest.get("k_depth")), dtype=float),
                world_from_camera=np.array(r["world_from_camera"], dtype=float),
                boxes=tuple(
                    Box(b["box_id"], tuple(b["xyxy"]), b.get("name", "")) for b in r["boxes"]
                ),
                load=partial(_load, color, folder / "depth" / f"{name}.png"),
            )
        )
    return log, manifest


def write_images(
    folder: Path, name: str, color: npt.NDArray[np.uint8], depth: npt.NDArray[np.float32]
) -> None:
    for sub in ("color", "depth"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    Image.fromarray(color).save(folder / "color" / f"{name}.jpg", quality=90)
    millimetres = np.clip(np.round(depth * 1000), 0, 65535).astype(np.uint16)
    Image.fromarray(millimetres).save(folder / "depth" / f"{name}.png")


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, separators=(",", ":")) + "\n" for r in records]
    path.write_text("".join(lines), newline="\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def folder_hash(folder: Path) -> str:
    """Hash of names and contents, so two runs can prove they used the same inputs."""
    digest = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        data = path.read_bytes()
        if path.suffix in {".json", ".jsonl"}:
            data = data.replace(b"\r\n", b"\n")
        digest.update(path.relative_to(folder).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(data).digest())
    return digest.hexdigest()
