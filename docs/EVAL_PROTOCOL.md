# Evaluation protocol (approved at Gate 0, 2026-12-26; scoring of positions changed at Gate 2, D19)

Written 2026-12-26, before any method code exists. Revised the same day after checking real 3RScan files (`runs/2026-12-26_3rscan_probe/`); changes are in `docs/DECISIONS.md` D7 to D11. It has been binding since its approval. Any later change is logged in `docs/DECISIONS.md` with its reason, and every system is rerun.

Numbers marked **[our choice]** are not given by the assignment; they are design choices of this project. Nothing in this file is a result.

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
| A1 | 3RScan | Main real evidence. Still frames with poses, **no timestamps, not video** | No |
| A2 | ObChange (TU Wien), kitchen and living area: real robot RGB-D with a clock | Dropped at Gate 2 (D20), taken up again on 31 December as one test of the frozen method on another camera and as a clip that may be shown (D52). No headline number | Yes, CC-BY-4.0 with credit |
| B | Own captures | Only if a real depth device is borrowed | Yes |
| C | Synthetic generator | Controlled experiments, bonus B1, CPU replay. **Not evidence about real rooms** | Yes |

Boxes are made by projecting labelled 3D objects into each frame, then degrading them. **[our choice]** defaults: a box needs at least 400 visible pixels (3RScan: 250 on its smaller depth image, D17) and at least 30% of the object unoccluded; each edge gets Gaussian jitter of 5% of the box side; 10% of boxes are dropped, half of them in short bursts. Box IDs are random per frame. The system never sees an instance ID, a class label from ground truth, or a visibility value.

**Time.** Synthetic and ObChange frames have timestamps in seconds. 3RScan has only a frame number within each visit, so there "time" is the pair (visit, frame number), and every rule below that uses seconds has a frame version. Median camera motion was about 10 cm and 10 degrees per frame in the two visits checked.

## 3. Splits and the held-out rule

**3RScan.** Metadata totals (computed from the public `3RScan.json`, no scan opened): 47 validation rooms. 27 have 3-6 scans, no scan on the official "partial" list, and an alignment for every rescan. Of those 27, 11 have annotated look-alikes and moves, 9 have removals, and only 4 have all three.

Rule **[our choice]**, run by a script nobody edits afterwards:
1. Eligible: validation rooms meeting the three conditions above.
2. Strata: (S1) look-alike + moved + removed; (S2) look-alike + moved; (S3) removed, no look-alike; (S4) the rest.
3. Inside each stratum, sort by `SHA-256("psm-heldout-v1" + reference_scan_id)`.
4. Take every room in S1, S2 and S3 (4, 7 and 5) and the first 4 in S4. That gives **20 held-out rooms**: 74 visits, 228 annotated moves, 65 removals, 4.3 GB zipped.
5. Development: the same eligibility, strata and sorting on the train split, salt `psm-dev-v1`, taking 4, 4, 2, 2: 12 rooms, 40 visits, 2.5 GB.
6. Reproduction rooms: the 27 validation rooms that are not held out.

Why 20 and not 12: the first draft took 12 because time and download were short. If rooms vary equally, 20 rooms give intervals about 23% narrower (square root of 12/20). Why not all 27: the last 7 have no look-alike with a move and no removal, so they add little to the questions being tested, and the reproduction needs rooms too.

Consequence to state in the report: this over-represents hard rooms on purpose, so results are not an estimate of average performance over 3RScan.

**Second version (D38, D40).** The rooms above were used once, for `freeze-v2`. The second version is tested on 20 other rooms: the same eligibility, strata and counts on the **train** split without the 12 development rooms, salt `psm-heldout-v3`. 72 visits, 2.7 GB zipped. Chosen from metadata only, before the tag `freeze-v3`.

**ObChange.** Kitchen and living area, five visits each, by the rules of D52. The kitchen serves to build the conversion. Nothing from it is called held-out.

**Synthetic.** Held-out layouts use a separate room-shape family. Held-out appearances use separate colour, texture and shape families. A test asserts both are disjoint from development. The second version uses a third family that is disjoint from both.

Split files and their hashes are committed before method development starts. Held-out archives are downloaded in Phase 4 and touched only by an automated check of size and archive integrity, which prints no content, until the freeze tag (`freeze-v1`, replaced by `freeze-v2` before any of them was opened, D35).

## 4. Queries

One JSON line each: `query_id, tier, room, t, type, box_a {frame_id, box_id}, box_b, case_tags`. Both boxes have timestamp <= `t`. Truth and support labels are stored in a separate file that only the scorer opens.

Case tags, one or more per query: `camera_motion, missed_detection, look_alike, moved, appeared, removed`. Queries are drawn with a fixed seed, at most 20 per type per room **[our choice]**, each pick serving the case picked least so far. "Same object?" pairs are drawn as 30% same object after a move, 30% look-alikes, 25% same object unmoved, 15% different looks, and mostly across a gap. The mix is chosen to be hard; it is not an estimate of how often each situation occurs. A counts table is printed with every results table. Empty or thin cells are shown, not hidden.

## 5. What counts as correct (world truth)

| Question | Correct when |
|---|---|
| Q1 same object? | Answer equals whether the two boxes come from the same physical object |
| Q2 left or right now? | Sign of `x_A(t) - x_B(t)` is right. If A or B is no longer in the room at `t`, no answer is correct |
| Q3 where and when last seen? | Both parts right: the cited last-sighting frame is within 1 s (3RScan: same visit and within 3 frames **[our choice]**) of the true last box of A at or before `t`, **and** the position is inside A's true box at that moment or at most 5 cm outside it (D19). The old rule, 0.25 m from the centre, is reported beside it |

- `x` is the x-axis of the room frame, fixed by the first visit.
- Q3 also reports the two parts separately, and the position error in full (median, 90th, 95th percentile).
- 3RScan does not record what happened to many objects that a later scan misses. No Q2 question is asked about an object while its whereabouts are unrecorded (D15).
- To stop the tolerance hiding anything, Q3 is always also reported at fixed distances of 0.10, 0.25 and 0.50 m from the centre, and for objects under 1 m on their own.

## 6. What counts as supported (answerability)

Labels are computed by script from true identities plus camera geometry. **Guiding rule: if two different worlds would produce the same frames up to `t`, they must get the same label.**

**How identity is judged (changed in Phase 1, see D12, approved at Gate 1).** Each run of sightings is reduced to an *anchor*: one look, staying at one place. Only things visible in the frames are used.

| Code | Rule |
|---|---|
| I1 Chain | Sightings of an object at most 1 s apart (3RScan: 3 frames **[our choice]**) are one unbroken chain |
| I2 Together | Two boxes in one frame are different objects |
| I3 Looks | Objects with clearly different looks are different objects |
| I4 Stay | An object found where one with the same look was left is the same object, and it stayed there in between, unless the spot was seen empty meanwhile. This is **assumption S**: identical objects are not silently swapped |
| I5 Still visit | 3RScan only: nothing moves during a visit, because each visit has a single labelled model |
| I6 Elimination | An object at a new place is the same as an earlier one only if that is the sole candidate, its old spot has since been seen empty (2 frames), and no other new object competes for it |

If the rules prove neither "same" nor "different", the query is `identity_ambiguous`. In the assignment's own example, a blue bin is lost and a similar bin is found elsewhere: ambiguous until the first spot is looked at again. If that spot still holds a bin, there are two bins. If it is empty, the bin moved.

**Location "now"** is supported if the object was seen in the current visit and its spot has not been seen empty since.

**Look-alike** means: listed together in the `ambiguity` field, **or** same class and similar size (each sorted box side within a factor of 1.5; first written as 20%, see D16). The field alone is not enough: in the room we checked it lists the two beanbags and one other pair, but none of the three cushions. (Whether those cushions look identical has not been checked; the rule is deliberately cautious.) Classes come from the dataset's own 27-class map, which merges names such as "cushion" and "pillow"; the same object carried both names in different visits.

**Seen empty** needs depth readings clearly beyond the old surface. Three outcomes are allowed: seen empty, still occupied, cannot tell. Thin objects resting on furniture often fall in "cannot tell", because the furniture behind them is within the depth margin. (In the robot recordings all things are small and stand on furniture. There the labels count a place as empty if it is in view, nothing hides it, and the thing is not there: D52, rule 18.) An old spot taken by a *different* look-alike is also possible, and we saw one: a cushion now lies where another cushion was.

Otherwise the query is unanswerable, with a reason code:
`identity_ambiguous`, `stale_not_rechecked` (seen only in an earlier visit), `seen_empty`, `too_close` (less than 0.10 m apart in x, between the places where A and B were last seen; a fixed constant and not the tuned tolerance). Until `freeze-v2` this used the true places at `t`, which broke the guiding rule above when something changed unseen (D35). `tests/test_labels.py` now tests the guiding rule itself.

Q3 is about the last sighting, so staleness does not make it unanswerable. Identity ambiguity does.

**Points a reviewer could dispute, and what we do about them:**
- I4, I6 and `stale_not_rechecked` are judgement calls. A sensitivity table flips each one. For I6 the flip is: accept an object with no look-alike in the room as the same one without rechecking its old spot.
- Synthetic silent swaps cannot be detected by any system. They are counted and shown.
- The 3RScan `removed` field says an object is gone, **not** that the camera saw the empty spot. We therefore compute "seen empty" from depth and pose and never from that field.
- Check of the labels: 29 synthetic and 10 real questions, drawn at random, were answered from the frames by Claude, blind to the labels and not by a person. Agreement and every disagreement: D34, `report/hand_check/`.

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

**Intervals.** 95% bootstrap over rooms, 10,000 resamples, paired by room when comparing systems. With 20 rooms these will still be fairly wide, and we will say so. Fewer than 6 rooms: per-room values only.

## 8. Systems compared

All receive the same frames, boxes, descriptors, seed and confidence-calibration procedure. A hash of the inputs is stored with each run and must match.

| System | Behaviour |
|---|---|
| `latest_view` | Uses only the newest frame at or before `t`. If the object is not matched there, "unknown" |
| `last_sighting` | Matches each new box to the nearest stored object, keeps the last position for ever, never notices an empty spot |
| `ours` | Multiple hypotheses, visibility reasoning, answerability test, calibrated confidence |
| `single_hypothesis` | Ours with one hypothesis only; same gates and costs. This is the "plausible alternative" |

**Disagreement case (R16).** Chosen by rule: among queries where `ours` and `single_hypothesis` give different answers, sorted by query ID, take the first where ours is right **and** the first where ours is wrong. If either does not exist, say so. "Right" means a correct answer, or "unknown" to a question the frames cannot settle (D29).

**Four failures (R17).** Listed by script from held-out errors, highest confidence first, one per type where present: identity swap, stale location, wrong answer on an unsupported query, needless "unknown".

**Extra comparison methods** (D26, added after Gate 3 was first shown): `greedy_map` and `persistence_map`. They are run and reported everywhere the baselines are, including held-out rooms.

**Ablations** (development rooms, one change each): no visibility evidence; no answerability test; no calibration; no position uncertainty; single hypothesis. Reported even if they show no gain. For the second version also: weights fitted on single pairs, search over direct matches only, sizes taken as measured, no placing by outline.

**Robustness** (synthetic): miss rate, box jitter, pose noise, depth noise; on real rooms, pose error added per frame and per visit. Settings stay fixed. Gap length is read from the saved answers of both tiers.

## 9. Bonus definitions

**B1, identity exchange.** Two bins from one look-alike family are both boxed before a gap, both unseen during it, and both boxed after it. A **swap** is when the system answers, and links each bin to the other. A **half swap** (one wrong link) is counted separately.
- Short gap: 2-10 s within one visit. Long gap: a new visit. **[our choice]** The short-gap test is synthetic only, since 3RScan has no clock.
- At least 200 pairs per gap length in synthetic data. At a true rate near 10% that gives roughly +/- 4 points.
- Same coverage: rank by confidence within each gap length and compare both at 80%, or at the highest coverage both reach.
- Real look-alike pairs are reported separately, with counts.

**B2, overturned match.** One scripted replay prints: the first match and its frames; the new frame and what it shows; the revised match; and the answer to the old query at its old time, byte-identical to before.

## 10. Choosing the two settings (development only)

- **Position tolerance.** 5 cm outside the true box, chosen in D19 on development rooms with *true* identities, so it does not depend on how well our matching scores. The first version of this rule (90th percentile of the distance to the centre) was dropped: on real rooms it would have accepted almost any position.
- **Confidence threshold.** The lowest threshold whose leave-one-room-out selective accuracy is at least 90%. If no threshold reaches that, report it and use the one with the best (correct minus 2 x wrong) per query.
- Baselines get their own threshold by the same rule.
- Confidences are calibrated first, per system and question type, by the same procedure for all (D27). Tables on development rooms always use curves and thresholds fitted on the other rooms. So do the matching weights of our method. In the tables made before `freeze-v3` that failed for three of the 28 rooms; found and repaired after both tests (D48).
- Both values go into `configs/frozen.yaml` before the freeze tag. The tolerance is the same in all versions. The thresholds of the two maps and the baselines are the same in `freeze-v2` and `freeze-v3`, those of our two versions are fitted again by the same rule.

## 11. Causality checks

1. For sampled queries, change, shuffle and delete all frames after `t`. The full answer record must be byte-identical.
2. Every cited frame ID must have timestamp <= `t`. Checked on every record in every run.
3. `AsOfStore` raises on any read past `t`.
4. A test fails if anything outside `eval/` opens ground truth.

**These tests cannot catch leakage already inside the data.** The RIO paper says 3RScan poses were bundle-adjusted offline with loop closure over the whole sequence, and visits are aligned using complete scans. So 3RScan inputs already contain some future information. We disclose this, and measure sensitivity by adding pose and alignment noise. It is recorded in `docs/LEAKAGE.md` in Phase 1.

**Alignment between visits.** `3RScan.json` transforms are column-major and in **metres**; the official FAQ says millimetres. Checked on geometry: 42 mm between unchanged surfaces when read as metres, 285 mm when read as millimetres. A test will guard this.

**Visit order.** `3RScan.json` contains no dates. The reference scan is "usually the most complete or the first" (official FAQ). File dates inside the eight archives we listed are from July and December 2019 and look like processing dates, so we do not use them. We assume reference first, then the listed order, and call it an assumed order.

## 12. Held-out runs

One run per version, on rooms no version has used before: `freeze-v2` on its 20 real and 16 synthetic rooms, `freeze-v3` on 20 and 16 others. A version is never run on the rooms of the other. Both results are reported, and they are not subtracted from each other.

**Written down before the second run.** Main comparison: accuracy at 80% coverage on real rooms, ours against `persistence_map`, `greedy_map` and `last_sighting`, with 95% intervals over rooms. (1) A lead over `persistence_map` as a method is claimed only if the interval is above zero also for ours **without** the knowledge that a visit is still. (2) The weakness on moved synthetic objects counts as repaired only if ours is not below `persistence_map` there. (3) Whatever comes out is reported, also if it is worse than on the first rooms.

One run after the freeze, all systems together, by `scripts/heldout_run.sh`. It was written before the freeze and refuses a second run or changed code. Outputs are saved per query and every table is generated from them. Any rerun is logged with its reason and both results are kept.

**Made again on 2 January 2027** (`report/again.py`), to check that the tests of `freeze-v3` can be reproduced. Both were made from nothing, with the frozen settings: rooms, pictures, questions, answers, tables. Every part came out equal, file for file (`runs/made_again.txt`), so there is no second result to report. Nothing was chosen or changed after it.

After it, `report/heldout_extra.sh` adds the tables declared in D33 (by case, baselines as built, wider stale count, ours without the still-visit knowledge). They were added after the freeze and before any held-out room was opened, and change no answer.
