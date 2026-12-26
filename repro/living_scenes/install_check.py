"""Phase 0 check: do the released Living Scenes code and weights still run?

This is an install check, not a reproduced result. It uses random shapes, so no
number printed here says anything about accuracy.

What is replaced to make it run is listed in common.py.

Usage: python repro/living_scenes/install_check.py <LivingScenes dir> <weights .pt>
"""

import sys
import time

import numpy as np
import torch
from common import load


def random_shape(rng, n=2000):
    """A union of three random boxes, sampled as points."""
    parts = []
    for _ in range(3):
        size, centre = rng.uniform(0.1, 0.8, 3), rng.uniform(-0.4, 0.4, 3)
        parts.append(rng.uniform(-0.5, 0.5, (n // 3, 3)) * size + centre)
    return np.concatenate(parts)


def random_rotation(rng):
    q, r = np.linalg.qr(rng.normal(size=(3, 3)))
    q = q * np.sign(np.diag(r))
    if np.linalg.det(q) < 0:
        q[:, 0] *= -1
    return q


def main():
    model, sequential_matcher = load(sys.argv[1], sys.argv[2])
    rng = np.random.default_rng(0)
    shapes = [random_shape(rng) for _ in range(6)]
    moved = [s @ random_rotation(rng).T + rng.uniform(-2, 2, 3) for s in shapes]

    def encode(clouds):
        pc = torch.tensor(np.stack(clouds), dtype=torch.float32).transpose(1, 2)
        with torch.no_grad():
            return model.encode_fps(pc, torch.ones(len(clouds), 1, pc.shape[-1]).bool())["z_inv"]

    start = time.time()
    before, after = encode(shapes), encode(moved)
    print(f"encoded {2 * len(shapes)} objects on CPU in {time.time() - start:.1f} s")
    match = sequential_matcher(before, after)["matches0"].tolist()
    print("all objects present, matches:", match, "(correct is [0, 1, 2, 3, 4, 5])")

    # Second visit: objects 0, 1, 2 are gone and three new shapes are there instead.
    # Object counts are equal, so a matcher with no rejection has to invent matches.
    new = [random_shape(rng) for _ in range(3)]
    swapped = torch.cat([after[3:], encode(new)])
    match = sequential_matcher(before, swapped)["matches0"].tolist()
    print("three objects replaced, matches:", match, "(correct is [-1, -1, -1, 0, 1, 2])")
    print("absent objects given a match anyway:", sum(m != -1 for m in match[:3]), "of 3")


if __name__ == "__main__":
    main()
