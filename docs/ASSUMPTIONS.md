# Assumptions

1. **Time order.** Frames arrive in time order. In 3RScan "time" is visit then frame number.
2. **Room frame.** x is fixed by the first visit. Later visits are aligned to it, with a few centimetres of error.
3. **Assumption S.** An object found where one with the same look was left is the same object and stayed there. Two identical objects silently swapped, or one removed while an identical one appears, cannot be detected by anyone; such queries are counted and shown.
4. **A move needs evidence.** An object at a new place is taken to be an earlier one only if its old spot was seen empty and nothing else fits.
5. **Not seen is not gone.** A missing box can mean a missed detection, an obstacle, or looking elsewhere. Only depth reaching clearly past the old surface counts as "empty".
6. **Boxes are approximate** and carry no identity or class.

## Settings, chosen on development rooms and fixed by the tag `freeze-v1`, unchanged in `freeze-v2`

| Setting | Value | Where |
|---|---|---|
| Position tolerance for "last seen" | at most 5 cm outside the object's true box, and the right time (D19) | `configs/frozen.yaml` |
| Confidence threshold | one per system and tier; ours 0.8283 on 3RScan and 0.4944 on synthetic rooms (D27) | `configs/frozen.yaml` |
| Calibration curves | per system, question type and reason | `configs/decision_*.json` |
| Identity weights | fitted on development rooms (D24) | `configs/identity_*.json` |
| Matching gate of the baselines | 0.35 (D18) | `configs/*.yaml` |

The two tiers have different thresholds because confidences mean different things there. The held-out runs use exactly these files; `tests/test_frozen.py` checks that the held-out settings differ from the development ones only in the rooms.
