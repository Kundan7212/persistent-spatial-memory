# Assumptions

Of the submitted version (tag `freeze-v3`).

1. **Time order.** Frames arrive in time order. In 3RScan "time" is visit then frame number.
2. **Room frame.** x is fixed by the first visit. Later visits are aligned to it, with a few centimetres of error.
3. **Assumption S.** An object found where one with the same look was left is the same object and stayed there. Two identical objects silently swapped, or one removed while an identical one appears, cannot be detected by anyone; such queries are counted and shown.
4. **A move is weighed, not taken for granted.** An object at a new place is linked to an earlier one only if that explains the sightings better than "a new object", which has a cost in later visits. Looks, size, distance, and whether the old place was seen empty go into the odds (D38). If something else could still be the object, the confidence drops.
5. **Not seen is not gone.** A missing box can mean a missed detection, an obstacle, or looking elsewhere. Only depth reaching clearly past the old surface, in at least two frames, counts as "empty".
6. **Two boxes in one frame are two things.** True for boxes made from labels. A real detector breaks it, because it boxes a thing and its parts (D43).
7. **A visit in 3RScan is still.** Nothing moves during it. The labels use this and our method is told; the other systems are not. Results without this knowledge are reported beside the others (D33, D42).
8. **Boxes are approximate** and carry no identity or class.

## Settings, chosen on development rooms and fixed by the tag `freeze-v3`

| Setting | Value | Where |
|---|---|---|
| Position tolerance for "last seen" | at most 5 cm outside the object's true box, and the right time (D19) | `configs/frozen.yaml` |
| Confidence threshold | one per system and tier; ours 0.7721 on 3RScan and 0.6536 on synthetic rooms (rule: D27). In the first version, tag `freeze-v2`: 0.8283 and 0.4944 | `configs/frozen.yaml` |
| Calibration curves | per system, question type and reason | `configs/decision_*.json` |
| Identity weights | fitted on development rooms, on the choice "which earlier object, or a new one?" (D38) | `configs/identity_*.json` |
| Explanations kept | 100 (`single_hypothesis`: 1) | `configs/*.yaml` |
| Matching gate of the baselines | 0.35 (D18) | `configs/*.yaml` |

The two tiers have different thresholds because confidences mean different things there. The held-out runs use exactly these files; `tests/test_frozen.py` checks that the held-out settings differ from the development ones only in the rooms, and `tests/test_report.py` that the numbers above are the frozen ones.
