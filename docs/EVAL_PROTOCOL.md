# Evaluation protocol (DRAFT, not yet approved)

Written 2026-12-26, before any method code exists. It becomes binding when approved. Any later change is logged in `docs/DECISIONS.md` with its reason, and every system is rerun.

Numbers marked **[proposed]** are design choices made now. Nothing in this file is a result.

## 1. What we are testing

Given a query time `t` and one or two boxes seen by then, does the system answer correctly, and does it say "unknown" when the frames up to `t` cannot settle the question?

Two different things are scored, and never mixed:

| | Meaning | Used for |
|---|---|---|
| **World truth** | What was really true at time `t` | Is an answer right or wrong? |
| **Support** | Whether the frames up to `t` are enough to know it | Should the system have answered at all? |

A lucky guess is correct against world truth but unsupported. We report it as exactly that.

## 2. Data tiers

Reported separately. Never pooled into one headline number.

| Tier | Data | Role | Can we redistribute it? |
|---|---|---|---|
| A1 | 3RScan | Main real evidence, **only if access arrives by the cut-off in `PLAN.md`** | No |
| A2 | ObChange (TU Wien): real robot RGB-D, repeated visits to 5 rooms | Real evidence that needs no approval; source of the real CPU replay clip | Yes, CC-BY-4.0 with credit |
| B | Own captures | Only if a real depth device is borrowed | Yes |
| C | Synthetic generator | Controlled experiments, bonus B1, CPU replay. **Not evidence about real rooms** | Yes |

Boxes are made by projecting labelled 3D objects into each frame, then degrading them. **[proposed]** defaults: a box needs at least 400 visible pixels and at least 30% of the object unoccluded; each edge gets Gaussian jitter of 5% of the box side; 10% of boxes are dropped, half of them in short bursts. Box IDs are random per frame. The system never sees an instance ID, a class label from ground truth, or a visibility value.

## 3. Splits and the held-out rule (needs approval)

**3RScan.** Metadata totals (computed from the public `3RScan.json`, no scan opened): 47 validation rooms. 27 have 3-6 scans, no scan on the official "partial" list, and an alignment for every rescan. Of those 27, 11 have annotated look-alikes and moves, 9 have removals, and only 4 have all three.

Rule **[proposed]**, run by a script nobody edits afterwards:
1. Eligible: validation rooms meeting the three conditions above.
2. Strata: (S1) look-alike + moved + removed; (S2) look-alike + moved; (S3) removed, no look-alike; (S4) the rest.
3. Inside each stratum, sort by `SHA-256("psm-heldout-v1" + reference_scan_id)`.
4. Take the first 4, 4, 2, 2. That gives **12 held-out rooms**.
5. Development: the same rule on the train split, salt `psm-dev-v1`, 12 rooms.
6. Reproduction rooms: validation rooms that are not held out.

Consequence to state in the report: this over-represents hard rooms on purpose, so results are not an estimate of average performance over 3RScan.

**ObChange.** Kitchen for development; Office and LivingArea held out. With two held-out rooms we give per-room numbers and no room-level interval.

**Synthetic.** Held-out layouts use a separate room-shape family. Held-out appearances use separate colour, texture and shape families. A test asserts both are disjoint from development.

Split files and their hashes are committed before method development starts. Held-out data is touched only by automated integrity checks (file present, readable, pose valid) until tag `freeze-v1`.

## 4. Queries

One JSON line each: `query_id, tier, room, t, type, box_a {frame_id, box_id}, box_b, case_tags`. Both boxes have timestamp <= `t`. Truth and support labels are stored in a separate file that only the scorer opens.

Case tags, one or more per query: `camera_motion, missed_detection, look_alike, moved, appeared, removed`. Queries are drawn at random with a fixed seed inside each (type x case) cell, at most 20 per type per room **[proposed]**. A counts table is printed with every results table. Empty or thin cells are shown, not hidden.

## 5. What counts as correct (world truth)

| Question | Correct when |
|---|---|
| Q1 same object? | Answer equals whether the two boxes come from the same physical object |
| Q2 left or right now? | Sign of `x_A(t) - x_B(t)` is right. If A or B is no longer in the room at `t`, no answer is correct |
| Q3 where and when last seen? | Both parts right: the cited last-sighting frame is within 1 s of the true last box of A at or before `t`, **and** the position is within the tolerance of A's true position at that moment |

- `x` is the x-axis of the room frame, fixed by the first visit.
- Q3 also reports the two parts separately, and the position error in full (median, 90th, 95th percentile).
- To stop the tolerance hiding anything, Q3 is always also reported at fixed 0.10, 0.25 and 0.50 m.

## 6. What counts as supported (answerability)

Labels are computed by script from true identities plus camera geometry. **Guiding rule: if two different worlds would produce the same frames up to `t`, they must get the same label.**

**Identity link between two boxes** is supported if any of these holds:

| Code | Rule |
|---|---|
| I1 | Unbroken chain: consecutive sightings of the object are never more than 1 s apart **[proposed]** |
| I2 | Seen together: both objects appear as separate boxes in one frame, each joined to its query box by I1 (supports "different") |
| I3 | Distinctive: no look-alike of this object has been seen in the room by `t` |
| I4 | Place-consistent: every seen member of the look-alike group is found again where it was. This holds only under the **stated assumption that identical objects were not silently swapped** |

**Location "now"** is supported if the object was seen in the current visit and its spot has not been seen empty since.

Otherwise the query is unanswerable, with a reason code:
`identity_ambiguous`, `stale_not_rechecked` (seen only in an earlier visit), `seen_empty`, `too_close` (true x-distance below 0.10 m, a fixed constant and not the tuned tolerance).

Q3 is about the last sighting, so staleness does not make it unanswerable. Identity ambiguity does.

**Points a reviewer could dispute, and what we do about them:**
- I4 and `stale_not_rechecked` are judgement calls. Both are reported as separate rows, and a sensitivity table flips each one.
- Synthetic silent swaps cannot be detected by any system. They are counted and shown.
- The 3RScan `removed` field says an object is gone, **not** that the camera saw the empty spot. We therefore compute "seen empty" from depth and pose and never from that field.
- Hand check: 30 random queries reviewed by you with the frames, before the labels are used. Agreement is reported.

## 7. Metrics

For every system, by question type, by tier, and split into ambiguous and not ambiguous:

| Metric | Definition |
|---|---|
| Coverage | answered / all queries |
| Selective accuracy | correct / answered. **Never printed without coverage** |
| Correct abstention rate | "unknown" on unsupported / all unsupported |
| Unsupported-answer rate | answered unsupported / all unsupported, split into lucky and wrong |
| Missed-answer rate | "unknown" on supported / all supported |
| Risk-coverage curve, AURC | from confidences on all queries |
| ECE (10 equal-count bins), Brier | confidence against correctness |
| Position error | median, 90th, 95th percentile |
| Stale-location rate | position presented as current when the object had moved or gone |
| Identity-swap rate | see section 9 |
| Cost | time per query, ingest time per frame, peak RAM, peak GPU memory (0 if unused) |

**80% coverage.** Each system must also give its best guess and a confidence for every query it can form a guess for. Queries are ranked by confidence and the top 80% are scored. Ties at the cut are averaged, not broken by file order. If a system cannot reach 80%, the table says "not attainable (max = x%)" and compares at the highest coverage both systems reach.

**Arithmetic to state openly.** If a share `u` of queries is unanswerable and `u` > 20%, then at 80% coverage at least `(u - 0.20) / 0.80` of the answers are unsupported, whatever the method. At `u` = 30% that is 12.5%. We report `u`, the 80% point, the chosen operating point and the full curve.

**Intervals.** 95% bootstrap over rooms, 10,000 resamples, paired by room when comparing systems. With 12 rooms these will be wide, and we will say so. Fewer than 6 rooms: per-room values only.

## 8. Systems compared

All receive the same frames, boxes, descriptors, seed and confidence-calibration procedure. A hash of the inputs is stored with each run and must match.

| System | Behaviour |
|---|---|
| `latest_view` | Uses only the newest frame at or before `t`. If the object is not matched there, "unknown" |
| `last_sighting` | Matches each new box to the nearest stored object, keeps the last position for ever, never notices an empty spot |
| `ours` | Multiple hypotheses, visibility reasoning, answerability test, calibrated confidence |
| `single_hypothesis` | Ours with one hypothesis only; same gates and costs. This is the "plausible alternative" |

**Disagreement case (R16).** Chosen by rule: among queries where `ours` and `single_hypothesis` give different answers, sorted by query ID, take the first where ours is right **and** the first where ours is wrong. If either does not exist, say so.

**Four failures (R17).** Listed by script from held-out errors, highest confidence first, one per type where present: identity swap, stale location, wrong answer on an unsupported query, needless "unknown".

**Ablations** (development rooms, one change each): no visibility evidence; no answerability test; no calibration; no position uncertainty; single hypothesis. Reported even if they show no gain.

**Robustness** (synthetic): miss rate, box jitter, pose noise, depth noise, gap length.

## 9. Bonus definitions

**B1, identity exchange.** Two bins from one look-alike family are both boxed before a gap, both unseen during it, and both boxed after it. A **swap** is when the system answers, and links each bin to the other. A **half swap** (one wrong link) is counted separately.
- Short gap: 2-10 s within one visit. Long gap: a new visit. **[proposed]**
- At least 200 pairs per gap length in synthetic data. At a true rate near 10% that gives roughly +/- 4 points.
- Same coverage: rank by confidence within each gap length and compare both at 80%, or at the highest coverage both reach.
- Real look-alike pairs are reported separately, with counts.

**B2, overturned match.** One scripted replay prints: the first match and its frames; the new frame and what it shows; the revised match; and the answer to the old query at its old time, byte-identical to before.

## 10. Choosing the two settings (development only)

- **Position tolerance.** Run localisation with *true* identities on development rooms, so only geometry matters. Tolerance = 90th percentile of position error, rounded up to the next 0.05 m. It depends on sensor and box noise, not on how well our matching scores.
- **Confidence threshold.** The lowest threshold whose leave-one-room-out selective accuracy is at least 90% **[proposed]**. If no threshold reaches that, report it and use the one with the best (correct minus 2 x wrong) per query.
- Baselines get their own threshold by the same rule.
- Both values go into `configs/frozen.yaml` before tag `freeze-v1`.

## 11. Causality checks

1. For sampled queries, change, shuffle and delete all frames after `t`. The full answer record must be byte-identical.
2. Every cited frame ID must have timestamp <= `t`. Checked on every record in every run.
3. `AsOfStore` raises on any read past `t`.
4. A test fails if anything outside `eval/` opens ground truth.

**These tests cannot catch leakage already inside the data.** The RIO paper says 3RScan poses were bundle-adjusted offline with loop closure over the whole sequence, and visits are aligned using complete scans. So 3RScan inputs already contain some future information. We disclose this, and measure sensitivity by adding pose and alignment noise. It is recorded in `docs/LEAKAGE.md` in Phase 1.

**Visit order.** `3RScan.json` contains no dates. The reference scan is "usually the most complete or the first" (official FAQ). We assume reference first, then the listed order, and call it an assumed order.

## 12. Held-out run

One run after `freeze-v1`, all systems together. Outputs are saved per query and every table is generated from them. Any rerun is logged with its reason and both results are kept.
