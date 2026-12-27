"""Does our method slow down as a recording grows? One real room, frame by frame, on one CPU core.

At eight points it reports the time to read a frame (boxes and depth), the time to update the
memory, the time to find the kept explanations for one object (up to 20 objects, evenly picked),
and the size of what is remembered. Images are never kept. Three passes, and the shortest time at
each point, because other programs slow a laptop down. Added after the held-out run (D37).
Usage: python report/scaling.py CONFIG DATA_DIR > FILE       (takes the longest room; about 3 min)
"""

import sys
import time
from pathlib import Path

import numpy as np

from psm.cli import read_config, settings_of
from psm.io import read_room
from psm.memory.identity import hypotheses
from psm.memory.system import Memory
from psm.perception import Perceiver
from psm.store import AsOfStore

POINTS, OBJECTS, PASSES = 8, 20, 3


def one_pass(frames, settings):
    """Per point: read, update, and median and slowest explanation in ms; places; megabytes."""
    perceive = Perceiver()
    memory, step, out = Memory(settings.of("ours"), perceive), len(frames) // POINTS, []
    book, spent = memory.book, np.zeros(2)
    for n, frame in enumerate(frames, 1):
        a = time.perf_counter()
        found, look = perceive(frame), perceive.look(frame)
        b = time.perf_counter()
        book.add(frame, found, look)
        spent += (b - a, time.perf_counter() - b)
        if n % step == 0:
            times = []
            for i in np.unique(np.linspace(0, len(book.stays) - 1, OBJECTS).astype(int)).tolist():
                a = time.perf_counter()
                hypotheses(book.stays, [i], memory.linker)
                times.append(time.perf_counter() - a)
            size = sum(s.points.nbytes + s.hits.nbytes + s.color.nbytes for s in book.stays) / 1e9
            row = [*(spent / step), np.median(times), max(times), len(book.stays) / 1000, size]
            out.append(1000 * np.array(row))
            spent[:] = 0
    return np.array(out)


if __name__ == "__main__":
    settings, data = settings_of(read_config(Path(sys.argv[1]))), Path(sys.argv[2])
    logs = {r.name: read_room(r)[0] for r in sorted((data / "obs").iterdir())}
    room = max(logs, key=lambda r: (len(logs[r]), r))
    frames = AsOfStore(logs[room]).view(float("inf")).frames
    best = np.min([one_pass(frames, settings) for _ in range(PASSES)], axis=0)
    print(f"{room}: {len(frames)} frames, {frames[-1].visit + 1} visits, one CPU core.")
    print(f"Shortest of {PASSES} passes at every point.\n")
    print("| Frames | Remembered places | Read, ms/frame | Update, ms/frame | ", end="")
    print("Explain one object, median ms | Slowest ms | Memory, MB |")
    print("| --- " * 7 + "|")
    for k, (read, update, middle, slowest, places, size) in enumerate(best, 1):
        print(
            f"| {k * (len(frames) // POINTS)} | {places:.0f} | {read:.1f} | {update:.1f} "
            f"| {middle:.0f} | {slowest:.0f} | {size:.2f} |"
        )
