"""One DINOv2 vector per box of the real development rooms (docs/DECISIONS.md D47).

An extra test, not part of the method. Runs in its own environment with torch and transformers,
because the project itself needs no learned weights. Reads the pictures and boxes that every system
gets, one frame at a time: no label, no question. report/features.py uses the vectors.
Usage: PYTHONPATH=src PYTHON report/box_features.py MODEL_DIR [ROOM ...]
Without names: the 12 development rooms of 3RScan. robot_kitchen and robot_living are those of D52.
Rooms that are done already are skipped, so it can be stopped, and split over two processes.
"""

import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

from psm.io import read_room
from psm.store import AsOfStore

OBSERVATIONS, FEATURES = Path("data/3rscan/dev/obs"), Path("data/features/dinov2_small")
ROBOT = Path("data/robot/rooms/obs")
SIDE, WIDER = 224, 0.1  # pixels the model sees; share of the box added on every side
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
SPREAD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
BATCH, THREADS = 32, 4


def cut_out(picture, box, lying=True):
    """The box, a little wider, upright, on a grey square, as the model expects it."""
    x0, y0, x1, y1 = box
    w, h = WIDER * (x1 - x0), WIDER * (y1 - y0)
    low = np.floor(np.maximum([x0 - w, y0 - h], 0)).astype(int)
    high = np.ceil(np.minimum([x1 + w, y1 + h], [picture.shape[1], picture.shape[0]])).astype(int)
    piece = Image.fromarray(picture[low[1] : high[1], low[0] : high[0]])
    if lying:  # as 3RScan's pictures do
        piece = piece.transpose(Image.Transpose.ROTATE_270)
    square = Image.new("RGB", (max(piece.size),) * 2, tuple(int(255 * m) for m in MEAN))
    square.paste(piece, tuple((square.width - s) // 2 for s in piece.size))
    small = square.resize((SIDE, SIDE), Image.Resampling.BICUBIC)
    return ((np.asarray(small, dtype=np.float32) / 255 - MEAN) / SPREAD).transpose(2, 0, 1)


def main(model_dir, rooms):
    import torch
    from transformers import Dinov2Model

    torch.set_num_threads(THREADS)
    model = Dinov2Model.from_pretrained(model_dir).eval()

    def vectors_of(pieces):
        with torch.inference_mode():
            found = model(pixel_values=torch.from_numpy(np.stack(pieces)))
        return found.last_hidden_state[:, 0].numpy()

    FEATURES.mkdir(parents=True, exist_ok=True)
    for room in rooms or sorted(f.name for f in OBSERVATIONS.iterdir()):
        out, start, robot = FEATURES / f"{room}.npz", time.time(), room.startswith("robot_")
        if out.exists():
            continue
        names, pieces, vectors = [], [], []
        folder = (ROBOT if robot else OBSERVATIONS) / room
        for frame in AsOfStore(read_room(folder)[0]).view(float("inf")).frames:
            picture = frame.images()[0]
            for box in frame.boxes:
                names.append(f"{frame.frame_id}|{box.box_id}")
                pieces.append(cut_out(picture, box.xyxy, lying=not robot))
                if len(pieces) == BATCH:
                    vectors.append(vectors_of(pieces))
                    pieces = []
        if pieces:
            vectors.append(vectors_of(pieces))
        found = np.concatenate(vectors)
        found /= np.linalg.norm(found, axis=1, keepdims=True)
        np.savez(out, names=np.array(names), vectors=found.astype(np.float32))
        each = 1000 * (time.time() - start) / len(names)
        print(f"{room}: {len(names)} boxes, {each:.0f} ms each", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
