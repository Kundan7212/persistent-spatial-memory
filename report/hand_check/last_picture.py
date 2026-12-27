"""A second look at the "last seen" answers. Written after the labels were opened (D34).

compare.py asks for the wrong thing there: that the true last picture is the marked one. The sheet
asked whether it is known in which picture A was last seen, and that is usually a later picture.
The viewer named it in the reason, so it can still be compared. Each quote below must stand word
for word in the committed answers, so nothing can be added afterwards.
Usage: python report/hand_check/last_picture.py
"""

import re

from compare import MARKED, SHEETS, answers

from psm.io import read_jsonl, read_room
from psm.store import AsOfStore

QUOTES = {
    "syn_dev_11_q055": "last at the left edge of 18",
    "syn_dev_07_q054": "so 118 is its last sighting",
    "syn_dev_04_q055": "it is last seen in picture 48",
    "syn_dev_08_q059": "visible up to the last picture 74",
    "syn_dev_14_q047": "can be followed by its place to picture 38",
    "syn_dev_05_q049": "still visible in the last picture 104",
    "syn_dev_07_q057": "still visible in the last picture 132",
    "syn_dev_11_q042": "so 96 is its last sighting",
    "syn_dev_08_q042": "(picture 96)",
}


def named() -> dict[str, tuple[str, int]]:
    """Query -> (number on the sheet, last picture named by the viewer)."""
    out = {}
    for number, query_id, choice, reason in answers("synthetic"):
        if choice == MARKED:
            quote = QUOTES[query_id]
            (picture,) = re.findall(r"\d+", quote)
            if quote not in reason:
                raise SystemExit(f"FAILED: {query_id}: the saved reason does not say '{quote}'")
            out[query_id] = number, int(picture)
    return out


def main() -> None:
    data = SHEETS["synthetic"]
    labels = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
    queries = {x["query_id"]: x for x in read_jsonl(data / "queries.jsonl")}
    right = 0
    print("| Question | Marked picture | Last picture, viewer | Last picture, true | Label |")
    print("| --- | --- | --- | --- | --- |")
    for query_id, (number, picture) in named().items():
        query, label = queries[query_id], labels[query_id]
        frames = AsOfStore(read_room(data / "obs" / query["room"])[0]).view(query["t"]).frames
        place = {f.frame_id: i + 1 for i, f in enumerate(frames)}
        true = place[label["truth"]["frame_id"]]
        marked = place[query["box_a"]["frame_id"]]
        right += picture == true
        said = "answerable" if label["supported"] else label["reason"]
        print(f"| {number} | {marked} | {picture} | {true} | {said} |")
    print(f"\nThe viewer named the true last picture in {right} of {len(named())} questions.")


if __name__ == "__main__":
    main()
