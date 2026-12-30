"""The robot recordings with the boxes of a detector instead of label boxes (D52, rule 16).

    python robot/detected.py frames FRAMES.txt SCENE_FOLDER [...]     which pictures it must read
    PYTHON report/detector_boxes.py MODEL_DIR FRAMES.txt OUT.jsonl    reads them (torch, OWLv2)
    python robot/detected.py build data/robot/rooms DETECTED.jsonl data/robot/detector

Same words, same limits and same scoring as in the test on 3RScan (report/detector.py): an asked box
is given, a detector box shows an object if it overlaps the true box by half, and "can the frames
settle it?" is worked out again for what was boxed. Every picture is used.
"""

import json
import sys
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "report"))
import detector
import labels as finer

from psm.io import read_jsonl, write_jsonl


def frames(out: Path, scenes: list[Path]) -> None:
    files = [f for scene in scenes for f in sorted((scene / "color").glob("*.jpg"))]
    lines = [f"{f.as_posix()}\t\t{f.as_posix()}\t640\t480\n" for f in files]
    out.write_text("".join(lines), newline="\n")
    print(f"{len(lines)} pictures")


def build(data: Path, detected: Path, out: Path) -> dict[str, dict[str, int]]:
    """Every room of `data` once more in `out`, with the detector's boxes, surest first."""
    read = {
        x["frame_id"]: [b[:4] for b in sorted(x["boxes"], key=lambda b: -b[4])]
        for x in read_jsonl(detected)
    }
    detector.DATA, detector.MADE, detector.EVERY = data, {"detector": out}, 1
    questions, labels, facts = read_jsonl(data / "queries.jsonl"), [], {}
    what = ("frames", "boxes", "on_a_labelled_thing", "visible_labelled_things", "asked_boxes")
    what += ("inside_another", "labelled_inside_another")
    for file in sorted((data / "exact").glob("*.json")):
        exact, own = json.loads(file.read_text()), [q for q in questions if q["room"] == file.stem]
        found = {frame: read[e["picture"]] for frame, e in exact.items()}
        true = {frame: list(e["boxes"].items()) for frame, e in exact.items()}
        detector.RoomEvidence = partial(finer.evidence_of, exact=exact)  # rule 18
        lines, count = detector.build_room((file.stem, found, true, own))
        labels += [x for _, x in lines]
        facts[file.stem] = dict(zip(what, count["detector"].tolist(), strict=True))
    write_jsonl(out / "queries.jsonl", questions)
    write_jsonl(out / "truth" / "labels.jsonl", labels)
    (out / "boxes.json").write_text(json.dumps(facts, indent=1) + "\n", newline="\n")
    return facts


if __name__ == "__main__":
    if sys.argv[1] == "frames":
        frames(Path(sys.argv[2]), [Path(a) for a in sys.argv[3:]])
    else:
        print(json.dumps(build(*map(Path, sys.argv[2:5])), indent=1))
