"""Box + depth -> a 3D position and simple descriptors. No learned weights, one frame at a time.

Every system uses exactly these detections, so differences between systems come from memory and
reasoning, not from perception.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt

import numpy as np
import numpy.typing as npt

from psm.schema import Array, Box, Frame

HUES, SATS, GREYS = 12, 2, 5
MIN_POINTS = 25
KEEP_POINTS = 80  # surface points kept per box
THIN = 4  # every 4th depth pixel is kept for looking at remembered places


@dataclass(frozen=True, eq=False)
class Detection:
    frame_id: str
    box_id: str
    t: float
    visit: int
    position: Array  # centre of the visible surface, world frame, metres
    sigma: float  # rough 1-sigma position uncertainty, metres
    height: float
    width: float
    color: Array  # histogram, sums to 1
    xyxy: Array = field(default_factory=lambda: np.zeros(4))  # the box, colour-image pixels
    points: Array = field(default_factory=lambda: np.zeros((0, 3)))  # some surface points, world
    name: str = ""  # given by the detector, if any


def color_histogram(rgb: npt.NDArray[np.uint8]) -> Array:
    """Hue-saturation histogram, with grey levels for weakly coloured pixels."""
    x = rgb.astype(float) / 255.0
    high, low = x.max(axis=1), x.min(axis=1)
    span = high - low
    sat = np.where(high > 0, span / np.maximum(high, 1e-9), 0.0)
    r, g, b = x.T
    safe = np.maximum(span, 1e-9)
    hue = np.where(
        high == r, (g - b) / safe, np.where(high == g, 2 + (b - r) / safe, 4 + (r - g) / safe)
    )
    hue = (hue / 6.0) % 1.0
    colored = sat > 0.2
    h = np.minimum((hue * HUES).astype(int), HUES - 1)
    s = (sat > 0.6).astype(int)
    grey = np.minimum((high * GREYS).astype(int), GREYS - 1)
    index = np.where(colored, h * SATS + s, HUES * SATS + grey)
    counts = np.bincount(index, minlength=HUES * SATS + GREYS).astype(float)
    return np.asarray(counts / counts.sum())


def detect_box(
    frame: Frame, box: Box, color: npt.NDArray[np.uint8], depth: npt.NDArray[np.float32]
) -> Detection | None:
    """Return None when the box holds too little depth to place the object."""
    kc, kd = frame.k_color, frame.k_depth
    h, w = depth.shape
    x = (np.array(box.xyxy)[[0, 2]] - kc[0, 2]) / kc[0, 0] * kd[0, 0] + kd[0, 2]
    y = (np.array(box.xyxy)[[1, 3]] - kc[1, 2]) / kc[1, 1] * kd[1, 1] + kd[1, 2]
    x0, x1 = np.clip(np.round(x).astype(int), 0, w)
    y0, y1 = np.clip(np.round(y).astype(int), 0, h)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    v, u = np.mgrid[y0:y1, x0:x1]
    z = depth[y0:y1, x0:x1].astype(float)

    # Foreground: the depth layer that fills the middle of the box; background is trimmed.
    middle = (abs(u - (x0 + x1 - 1) / 2) <= 0.25 * (x1 - x0)) & (
        abs(v - (y0 + y1 - 1) / 2) <= 0.25 * (y1 - y0)
    )
    core = z[middle & (z > 0)]
    if core.size < 5:
        return None
    front = float(np.percentile(core, 30))
    side = max((x1 - x0) / kd[0, 0], (y1 - y0) / kd[1, 1]) * front
    keep = (z > 0) & (abs(z - front) < np.clip(0.6 * side, 0.12, 0.6))
    if keep.sum() < MIN_POINTS:
        return None
    u, v, z = u[keep], v[keep], z[keep]
    camera = np.stack([(u - kd[0, 2]) / kd[0, 0] * z, (v - kd[1, 2]) / kd[1, 1] * z, z], axis=1)
    pose = frame.world_from_camera
    world = camera @ pose[:3, :3].T + pose[:3, 3]
    low, high = np.percentile(world, [5, 95], axis=0)
    size = high - low

    cu = np.round((u - kd[0, 2]) / kd[0, 0] * kc[0, 0] + kc[0, 2]).astype(int)
    cv = np.round((v - kd[1, 2]) / kd[1, 1] * kc[1, 1] + kc[1, 2]).astype(int)
    pixels = color[np.clip(cv, 0, color.shape[0] - 1), np.clip(cu, 0, color.shape[1] - 1)]
    width = float(np.hypot(size[0], size[1]))
    return Detection(
        frame_id=frame.frame_id,
        box_id=box.box_id,
        t=frame.t,
        visit=frame.visit,
        position=(low + high) / 2,
        sigma=0.03 + 0.25 * width,
        height=float(size[2]),
        width=width,
        color=color_histogram(pixels),
        xyxy=np.array(box.xyxy),
        points=world[
            np.linspace(0, len(world) - 1, min(KEEP_POINTS, len(world))).round().astype(int)
        ],
        name=box.name,
    )


@dataclass(frozen=True, eq=False)
class Look:
    """What is kept of a frame besides its boxes: a thinned depth image and the image size."""

    depth: npt.NDArray[np.float32]
    k: Array  # calibration of the thinned depth image
    size: tuple[int, int]  # colour image width and height


class Perceiver:
    """Turns frames into detections once and remembers the result."""

    def __init__(self) -> None:
        self._done: dict[str, tuple[Detection, ...]] = {}
        self._look: dict[str, Look] = {}

    def __call__(self, frame: Frame) -> tuple[Detection, ...]:
        if frame.frame_id not in self._done:
            color, depth = frame.images()
            found = [d for b in frame.boxes if (d := detect_box(frame, b, color, depth))]
            self._done[frame.frame_id] = tuple(found)
            k = frame.k_depth.copy()
            k[:2] /= THIN
            size = (color.shape[1], color.shape[0])
            self._look[frame.frame_id] = Look(depth[::THIN, ::THIN].copy(), k, size)
        return self._done[frame.frame_id]

    def look(self, frame: Frame) -> Look:
        self(frame)
        return self._look[frame.frame_id]


def same_name(a: dict[str, int], b: dict[str, int]) -> float | None:
    """How well the names agree that two objects were given: 0 for none in common, 1 for the same
    ones equally often. None if either has no name."""
    if not a or not b:
        return None
    common = sum(sqrt(n * b[k]) for k, n in a.items() if k in b)
    return common / sqrt(sum(a.values()) * sum(b.values()))


def appearance_distance(a: Detection, b: Detection) -> float:
    """0 for identical looks, 1 for no colour in common and very different size."""
    hellinger = float(np.sqrt(max(0.0, 1.0 - np.sqrt(a.color * b.color).sum())))
    ratio = abs(np.log(max(a.height, 0.05) / max(b.height, 0.05)))
    return 0.75 * hellinger + 0.25 * min(1.0, float(ratio))
