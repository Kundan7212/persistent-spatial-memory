# Assumptions

1. **Time order.** Frames arrive in time order. In 3RScan "time" is visit then frame number.
2. **Room frame.** x is fixed by the first visit. Later visits are aligned to it, with a few centimetres of error.
3. **Assumption S.** An object found where one with the same look was left is the same object and stayed there. Two identical objects silently swapped, or one removed while an identical one appears, cannot be detected by anyone; such queries are counted and shown.
4. **A move needs evidence.** An object at a new place is taken to be an earlier one only if its old spot was seen empty and nothing else fits.
5. **Not seen is not gone.** A missing box can mean a missed detection, an obstacle, or looking elsewhere. Only depth reaching clearly past the old surface counts as "empty".
6. **Boxes are approximate** and carry no identity or class.

Settings that are still provisional: position tolerance 0.25 m, confidence threshold 0.5, matching gate 0.35. The first two are chosen on development rooms in Phase 4.
