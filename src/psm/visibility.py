"""Did a frame look through the place where something stood? Geometry only, no identities."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from psm.schema import Array

PAST_MARGIN = 0.10  # depth must be this far behind the old surface to count as empty
EMPTY_FRAMES = 2  # frames needed before a spot counts as seen empty


def seen_past(
    pose: Array, k: Array, depth: npt.NDArray[np.float32], clouds: list[Array]
) -> npt.NDArray[np.bool_]:
    """For each set of surface points: does this depth image look through where they were?

    False covers three cases that must not be confused with "still there": hidden, out of view,
    and no depth reading.
    """
    points, sizes = np.concatenate(clouds), np.array([len(c) for c in clouds])
    owner = np.repeat(np.arange(len(clouds)), sizes)
    c = (points - pose[:3, 3]) @ pose[:3, :3]
    ok = c[:, 2] > 0.2
    z = np.where(ok, c[:, 2], 1.0)
    u = np.round(k[0, 0] * c[:, 0] / z + k[0, 2]).astype(int)
    v = np.round(k[1, 1] * c[:, 1] / z + k[1, 2]).astype(int)
    h, w = depth.shape
    ok &= (u >= 0) & (u < w) & (v >= 0) & (v < h)
    measured = np.zeros(len(z))
    measured[ok] = depth[v[ok], u[ok]]
    valid = measured > 0
    past = valid & (measured - z > PAST_MARGIN)
    inside, readings, beyond = (
        np.bincount(owner, weights=x, minlength=len(clouds)) for x in (ok, valid, past)
    )
    enough = (inside >= 0.6 * sizes) & (inside > 0) & (readings >= 0.5 * inside)
    return np.asarray(enough & (beyond > 0.8 * readings))
