"""Boxes from a real open-vocabulary detector (OWLv2) for the real development rooms.

An extra test, not part of the method (docs/DECISIONS.md D43). Runs in its own environment with
torch, transformers and pillow, because the project itself needs no learned weights. Reads only
colour images: no label, no room name, no question. The settings below were fixed before the first
run and not changed after it. 3RScan's pictures lie on their side, because the phone was held
upright. They are turned before the detector sees them, and its boxes are turned back.
Usage: PYTHON report/detector_boxes.py MODEL_DIR FRAMES.txt OUT.jsonl
       FRAMES.txt comes from `report/detector.py frames`. Continues where it stopped.
       A line without an archive names an upright picture file (robot/detected.py).
"""

import io
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import AutoTokenizer, Owlv2ForObjectDetection

THINGS = """chair, armchair, office chair, stool, bench, couch, table, coffee table, desk, bed,
pillow, blanket, cushion, cabinet, kitchen cabinet, wardrobe, drawer, nightstand, shelf, bookshelf,
lamp, light, picture, picture frame, mirror, clock, plant, vase, curtain, rug, radiator,
air conditioner, fan, television, monitor, laptop, computer, keyboard, telephone, printer, book,
pile of books, folder, paper, box, basket, bag, backpack, suitcase, trash can, bucket, clothes,
towel, shoes, sink, toilet, toilet brush, bathtub, shower, refrigerator, oven, stove, microwave,
washing machine, extractor hood, kettle, toaster, coffee machine, bottle, bowl, dish, cup, pot,
cutting board, candle, ball, toy, ladder, whiteboard, umbrella"""
VOCABULARY = [" ".join(x.split()) for x in THINGS.split(",")]
SURE = 0.2  # score a box needs
SAME = 0.6  # of two boxes that overlap more, the surer one stays, whatever their names
SIDE = 960
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
SPREAD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)


def overlap(box, others):
    x0, y0 = np.maximum(box[:2], others[:, :2]).T
    x1, y1 = np.minimum(box[2:], others[:, 2:]).T
    both = np.clip(x1 - x0, 0, None) * np.clip(y1 - y0, 0, None)
    area = (others[:, 2] - others[:, 0]) * (others[:, 3] - others[:, 1])
    return both / ((box[2] - box[0]) * (box[3] - box[1]) + area - both + 1e-9)


def prepared(image):
    """The model's own preparation: grey below and right up to a square, 960 pixels, normalised."""
    side = max(image.size)
    square = Image.new("RGB", (side, side), (128, 128, 128))
    square.paste(image)
    small = np.asarray(square.resize((SIDE, SIDE), Image.Resampling.BILINEAR), dtype=np.float32)
    return torch.from_numpy(((small / 255 - MEAN) / SPREAD).transpose(2, 0, 1))[None], side


def turned_back(boxes, height):
    """Boxes in a picture turned a quarter clockwise, as boxes in the picture as recorded."""
    x0, y0, x1, y1 = boxes.T
    return np.stack([y0, height - x1, y1, height - x0], 1)


def main(model_dir, frames, out):
    model = Owlv2ForObjectDetection.from_pretrained(model_dir).eval()
    once, encode = [], model.owlv2.text_model.forward

    def encode_once(*a, **k):  # the words are the same for every frame
        if not once:
            once.append(encode(*a, **k))
        return once[0]

    model.owlv2.text_model.forward = encode_once
    words = AutoTokenizer.from_pretrained(model_dir)(
        [f"a photo of a {x}" for x in VOCABULARY],
        padding="max_length",
        max_length=16,
        truncation=True,
        return_tensors="pt",
    )
    done = set()
    if out.exists():
        done = {json.loads(x)["frame_id"] for x in out.read_text().splitlines()}
    todo = [x.split("\t") for x in frames.read_text().splitlines()]
    todo, start = [x for x in todo if x[0] not in done], time.time()
    print(f"{len(done)} done, {len(todo)} to do", flush=True)
    with torch.inference_mode(), out.open("a", newline="\n") as file:
        for n, (name, archive, member, width, height) in enumerate(todo, 1):
            if archive:
                with zipfile.ZipFile(archive) as z:
                    image = Image.open(io.BytesIO(z.read(member))).convert("RGB")
                upright = image.transpose(Image.Transpose.ROTATE_270)
            else:
                image = upright = Image.open(member).convert("RGB")
            pixels, side = prepared(upright)
            found = model(pixel_values=pixels, **words)
            scores, kinds = found.logits[0].sigmoid().max(-1)
            keep = scores > SURE
            cx, cy, w, h = (found.pred_boxes[0][keep] * side).numpy().T
            boxes = np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 1)
            boxes = np.clip(boxes, 0, [upright.width, upright.height] * 2)
            if archive:
                boxes = turned_back(boxes, image.height)
            scores, kinds = scores[keep].numpy(), kinds[keep].numpy()
            left, record = np.argsort(-scores), []
            while len(left):
                i, left = left[0], left[1:]
                left = left[overlap(boxes[i], boxes[left]) <= SAME]
                xyxy = boxes[i] * ([int(width) / image.width, int(height) / image.height] * 2)
                record.append([*np.round(xyxy, 2).tolist(), float(scores[i]), int(kinds[i])])
            file.write(json.dumps({"frame_id": name, "boxes": record}) + "\n")
            file.flush()
            if n in (3, 20) or n % 200 == 0:
                each = (time.time() - start) / n
                print(
                    f"{n}: {each:.2f} s each, {each * (len(todo) - n) / 60:.0f} min left",
                    flush=True,
                )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
