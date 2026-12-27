"""Compare the blind answers in this folder with the labels.

Written and committed before any label was opened, so what counts as agreement was fixed first.
support: the label says "answerable" exactly when the viewer did not choose "cannot tell". This is
         the rule of scripts/hand_check.py --compare.
value:   where both say "answerable", the viewer's value must also be the true one. For last_seen
         the true last picture must be the marked one.
Usage: python report/hand_check/compare.py
"""

import json
from collections import Counter
from pathlib import Path

from psm.io import read_jsonl

HERE = Path(__file__).parent
SHEETS = {"synthetic": Path("data/synthetic/dev"), "real": Path("data/3rscan/dev")}
UNSURE, MARKED = "cannot tell", "last seen in the marked frame"
CHOICES = {
    "same_object": {"same", "different", UNSURE},
    "left_right": {"left", "right", UNSURE},
    "last_seen": {MARKED, UNSURE},
}


def answers(name: str) -> list[list[str]]:
    lines = (HERE / f"answers_{name}.tsv").read_text(encoding="utf8").splitlines()
    return [line.split("\t") for line in lines[1:]]


def judge(choice: str, query: dict, label: dict) -> tuple[bool, bool | None]:
    """(support agrees, value agrees). The value is None unless both sides say answerable."""
    sure = choice != UNSURE
    if not (sure and label["supported"]):
        return sure == label["supported"], None
    if query["type"] == "last_seen":
        return True, label["truth"]["frame_id"] == query["box_a"]["frame_id"]
    return True, choice == label["truth"]


def main() -> None:
    for name, data in SHEETS.items():
        labels = {x["query_id"]: x for x in read_jsonl(data / "truth" / "labels.jsonl")}
        queries = {x["query_id"]: x for x in read_jsonl(data / "queries.jsonl")}
        rows, table, values, odd = answers(name), Counter(), Counter(), []
        for number, query_id, choice, reason in rows:
            query, label = queries[query_id], labels[query_id]
            support, value = judge(choice, query, label)
            table[query["type"], choice != UNSURE, label["supported"]] += 1
            values[value] += 1
            if not support or value is False:
                shown = {k: label[k] for k in ("truth", "supported", "reason")}
                odd.append(f"  {number} {query_id} ({query['type']}): viewer said '{choice}'")
                odd.append(f"     because {reason}\n     label {json.dumps(shown)}")
        agree = sum(n for (_, sure, supported), n in table.items() if sure == supported)
        print(f"== {name}: {len(rows)} questions, answerable or not: {agree} agree")
        for kind in CHOICES:
            cells = [
                table[kind, *c]
                for c in ((True, True), (False, False), (True, False), (False, True))
            ]
            print(
                f"  {kind:12s} both sure {cells[0]}, both unsure {cells[1]}, "
                f"only viewer sure {cells[2]}, only label sure {cells[3]}"
            )
        print(f"  value, where both are sure: {values[True]} right, {values[False]} wrong")
        print("\n".join(odd) or "  no disagreement")


if __name__ == "__main__":
    main()
