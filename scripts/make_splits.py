"""Write the 3RScan room splits. Rule: docs/EVAL_PROTOCOL.md section 3. Reads metadata only.

Prints counts, never the identity or content of a validation room.
Usage: python scripts/make_splits.py [--check]   (--check fails if the files would change)
"""

import argparse
import hashlib
import json
from pathlib import Path

META = Path("data/3rscan/meta")
OUT = Path("splits")
METADATA_SHA256 = "674a00f50f76b198b9de44efd86c390fea3da37ba8f12cf8ccd00045e265fa64"
QUOTAS = {
    "dev": ("train", "psm-dev-v1", {"S1": 4, "S2": 4, "S3": 2, "S4": 2}),
    "heldout": ("validation", "psm-heldout-v1", {"S1": 4, "S2": 7, "S3": 5, "S4": 4}),
    # For the second method version. All validation rooms are used up, so these come from the
    # training rooms that are not in "dev". Nothing of ours was trained on them.
    "heldout_v3": ("train", "psm-heldout-v3", {"S1": 4, "S2": 7, "S3": 5, "S4": 4}),
}


def visits(room: dict) -> list[str]:
    return [room["reference"], *(s["reference"] for s in room["scans"])]


def eligible(room: dict, partial: set[str]) -> bool:
    ids = visits(room)
    aligned = all(s.get("transform") for s in room["scans"])
    return 3 <= len(ids) <= 6 and not partial.intersection(ids) and aligned


def stratum(room: dict) -> str:
    alike = bool(room["ambiguity"])
    moved = any(s["rigid"] for s in room["scans"])
    removed = any(s["removed"] for s in room["scans"])
    if alike and moved:
        return "S1" if removed else "S2"
    return "S3" if removed and not alike else "S4"


def order(room: dict, salt: str) -> str:
    return hashlib.sha256((salt + room["reference"]).encode()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    raw = (META / "3RScan.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != METADATA_SHA256:
        raise SystemExit("3RScan.json differs from the version the split was made from")
    rooms = json.loads(raw)
    partial = set((META / "partial.txt").read_text().split())

    splits: dict[str, list[dict]] = {}
    used: set[str] = set()
    for name, (kind, salt, quota) in QUOTAS.items():
        pool = [r for r in rooms if r["type"] == kind and eligible(r, partial)]
        pool = [r for r in pool if r["reference"] not in used]
        chosen = []
        for label, count in quota.items():
            group = sorted((r for r in pool if stratum(r) == label), key=lambda r: order(r, salt))
            print(f"{name:8s}{label}: eligible {len(group):3d}, taken {min(count, len(group))}")
            chosen += [(label, r) for r in group[:count]]
        used |= {r["reference"] for _, r in chosen}
        splits[name] = [
            {"room": r["reference"], "stratum": label, "visits": visits(r)} for label, r in chosen
        ]
    taken = {r["room"] for r in splits["heldout"]}
    splits["repro"] = [
        {"room": r["reference"], "visits": visits(r)}
        for r in rooms
        if r["type"] == "validation" and r["reference"] not in taken
    ]

    for name, content in splits.items():
        text = json.dumps(
            {"split": name, "metadata_sha256": METADATA_SHA256, "rooms": content}, indent=1
        )
        data = (text + "\n").encode()
        path = OUT / f"3rscan_{name}.json"
        if check and path.read_bytes().replace(b"\r\n", b"\n") != data:
            raise SystemExit(f"{path} does not match the rule")
        if not check:
            OUT.mkdir(exist_ok=True)
            path.write_bytes(data)
        n = sum(len(r["visits"]) for r in content)
        print(
            f"{name:8s}{len(content)} rooms, {n} visits, "
            f"sha256 {hashlib.sha256(data).hexdigest()[:16]}"
        )


if __name__ == "__main__":
    main()
