# Decision log

Newest last. D3 to D11 were approved at Gate 0, and D12 at Gate 1, both on 2026-12-26. "The brief" is the outline this project started from; it is not part of this repository.

## D1. Plan for 16 days, not 28 (2026-12-26, **replaced by D7**)
- **Why:** the deadline is 2027-01-10. The brief's phases need 28 days.
- **Options:** compress every phase; or cut extras and keep the evaluation intact.
- **Choice:** cut extras. The cut list is in `docs/PLAN.md` section 7.
- **Consequence:** no viewer, HTTP API, scaling benchmark or detector test unless we finish early.

## D2. Nothing on the critical path depends on 3RScan (2026-12-26, **replaced by D8**)
- **Why:** access needs an advisor's details and manual approval over a holiday; a public issue reports a token that never arrived.
- **Choice:** synthetic first, ObChange (CC-BY-4.0, no approval) as the real-data route, 3RScan if the token arrives by 3 January.
- **Consequence:** if 3RScan misses the cut-off, real evidence rests on few rooms and has no room-level interval.

## D3. The Poco M2 is not used as a depth device (2026-12-26, approved at Gate 0)
- **Evidence:** not on the ARCore list; no gyroscope or time-of-flight sensor in published specs.
- **Rejected:** predicting depth from its RGB video. That is not sensor depth.
- **Consequence:** Tier B is dropped unless a device with LiDAR or structured-light depth is borrowed.

## D4. Change the reproduction diagnostic (2026-12-26, approved at Gate 0)
- **Brief's version:** of the instances left unmatched, how many were never observed?
- **Problem:** the released matcher has no rejection threshold, so "unmatched" only reflects different object counts. Seen in `lib_more/matcher_new.py`, and confirmed by running it: `runs/2026-12-26_ls_install_check/output.txt`.
- **New version:** how often is an absent object matched to something else anyway, and was its old spot actually seen empty?
- **Expected use:** decides whether we need an explicit "no match" option and a visibility check.

## D5. Reproduce on FlyingShapes first (2026-12-26, approved at Gate 0)
- **Why:** 100 MB, no approval, and it is the authors' own Table 2 test set.
- **Consequence:** the reproduced number is on synthetic objects. The report must say so.

## D6. Score world truth and evidence support separately (2026-12-26, approved at Gate 0)
- **Why:** a lucky guess is right but unsupported. One combined score would hide that.
- **Consequence:** main accuracy uses world truth, which no labelling rule of ours can influence. Support labels feed the abstention metrics only.

## D7. Plan for 36 days (2026-12-26, approved at Gate 0)
- **Why:** the deadline moved from 2027-01-10 to 2027-01-30.
- **Choice:** the brief's five phases at close to full length, target submission 28 January, two spare days.
- **Consequence:** nothing required is cut. Extras still wait for Gate 4.

## D8. 3RScan is the main real dataset; ObChange shrinks to one clip (2026-12-26, approved at Gate 0)
- **Evidence:** the access form was completed and the official script received; no separate approval email has been seen. The script was read before any of it was used, and two train visits were fetched directly with a hash-logging downloader. The script asks for no token.
- **Choice:** 3RScan carries the real-data claim. ObChange is used only for a clip that reviewers may legally replay.
- **Rejected:** ObChange as a second held-out benchmark: 11 to 13 GB for two rooms.
- **Consequence:** 3RScan data, including images, still stays out of the repository.

## D9. 20 held-out rooms instead of 12 (2026-12-26, approved at Gate 0)
- **Why:** the first number was set by time and download. Decided before any method exists and without opening any held-out file; only metadata totals and file sizes were used.
- **Choice:** every eligible room with a look-alike and a move, or with a removal (16), plus 4 ordinary rooms by hash order.
- **Consequence:** narrower intervals, 1 GB more to download. The set over-represents hard rooms on purpose.

## D10. 3RScan time is (visit, frame number), not seconds (2026-12-26, approved at Gate 0)
- **Evidence:** no timestamps in the files, paper or FAQ. Median camera motion of about 10 cm and 10 degrees per frame in two visits (`runs/2026-12-26_3rscan_probe/output.txt`).
- **Choice:** frame-count versions of the time rules; the short-gap test for bonus B1 uses synthetic data only.
- **Consequence:** we cannot claim anything about seconds or real-time video on 3RScan.

## D11. Look-alikes and "seen empty" need our own definitions (2026-12-26, approved at Gate 0)
- **Evidence:** in the room checked, the official list has the two beanbags and one other pair, but none of the three cushions; one object is called "cushion" in one visit and "pillow" in another; one cushion now lies exactly where another used to be; thin objects cannot be shown to be gone when furniture is right behind them (`output_followup.txt`).
- **Choice:** look-alike = official list, or same label group and similar size. "Seen empty" has a third outcome, "cannot tell".
- **Consequence:** more queries become unanswerable. The sensitivity table shows results with the official list alone.

## D12. Identity labels use only what the frames show (2026-12-26, approved at Gate 1)
- **Problem found while building:** the approved rule I3 said an object is "distinctive" if no look-alike *has been seen by t*. One bin that moved from P to Q, and two bins at P and Q of which only one was ever in view at a time, give the same pictures. The old rule labelled the first "answerable" and the second "unanswerable". That breaks our own guiding rule.
- **Choice:** a move is accepted only by elimination: one candidate, and its old spot seen empty since. The old I4, which required every member of the group to be found again, becomes a simpler "stay" rule. Tested in `tests/test_evidence.py`, including the two-worlds case.
- **Consequence:** more queries are unanswerable, also for objects without a look-alike. This was decided before our method exists, but after the two baselines ran once. The sensitivity table will show the more lenient reading.

## D13. A move during a visit is possible in synthetic data (2026-12-26)
- **Why:** if nothing ever moved during a visit, "different place in the same visit" would always mean "different object", and the short-gap bin question would be trivial.
- **Choice:** in about a third of visits one object moves while both spots are out of view.

## D14. Baselines get a graded confidence (2026-12-26)
- **Problem found:** `last_sighting` gave confidence 1.00 to every "different" whose colours did not match, even when another object partly covered the box. All those ties would have made its 80% coverage result arbitrary.
- **Choice:** confidence grows smoothly with the difference in looks and place. Calibration by the same procedure for every system comes in Phase 4.

## D15. What counts as true in 3RScan (2026-12-26, before any 3RScan result existed; in force since Gate 2)
- **Evidence, 12 development rooms** (`runs/phase2_3rscan_facts/`): annotated motions are accurate (28 mm median, 84 mm worst). But 122 objects of a first visit are missing from a later scan with no annotation, against 7 that are missing and listed as removed. And some objects moved without any annotation; one backpack is 5 m away.
- **Choice:** an object in the later scan is where its annotated motion puts it, or, without an annotation, where the scan shows it if that is over 15 cm off. Missing and listed: gone. Missing and not listed: **nobody knows**, so no "left or right now?" question is asked about it.
- **"Appeared"** needs its spot seen empty in the first visit. Being absent from the first scan is not enough.
- **Rejected:** treating every missing object as removed. It is the very mistake we criticise in others.

## D16. Look-alike size rule loosened from 20% to a factor of 1.5 (2026-12-26, before any 3RScan result existed; in force since Gate 2)
- **Evidence:** of the 20 pairs that 3RScan itself lists as interchangeable in the development rooms, 7 differ by more than 20% on some side, because scans are incomplete. One differs by more than a factor of 1.5 (1.70); listed pairs are always grouped, so it is still covered.
- **Why it matters:** too tight a rule calls identical chairs "different looks" and so labels an unanswerable question answerable.
- **Choice:** same class and every sorted side within a factor of 1.5, or listed by 3RScan. Broader names are grouped by the dataset's 27-class map instead of a list written by us.
- **Consequence:** more questions become unanswerable. The sensitivity table still shows the official list alone.

## D17. Box size limit for 3RScan is 250 depth pixels (2026-12-26, before any 3RScan result existed; in force since Gate 2)
- **Why:** the protocol said 400 visible pixels without naming an image. 400 pixels of a synthetic image cover the same viewing angle as 250 pixels of the 224x172 depth image.
- Walls, floors, ceilings, doors, windows and curtains get no boxes.

## D18. Matching settings are tuned per tier on development rooms (rule fixed 2026-12-26, before the sweep was run)
- **Evidence:** the first 3RScan run used the settings chosen on synthetic rooms. The gate on looks (0.35) rejects 60% of consecutive sightings of the same real object, against 9% on synthetic rooms (`runs/phase2_3rscan_dev/perception_check.txt`). The baseline then splits one object into many tracks and calls nearly everything "different". Comparing our system against that would be unfair to the baseline.
- **Rule:** choose the settings with the lowest AURC of `last_sighting` over all development queries. AURC does not depend on the confidence threshold. First the gate from 0.35, 0.5, 0.65, 0.8, 1.0; then the distance scale from 0.5, 1, 2 m at that gate.
- **Fairness:** our own system gets the same tuning rule and no larger budget. Synthetic settings stay as they were. The first run is kept in the record as the untuned result.
- **Result:** the original settings (gate 0.35, scale 1 m) have the lowest AURC, 0.515; the other six lie between 0.516 and 0.544 (`runs/phase2_3rscan_facts/matching_sweep.txt`). **So the explanation above was wrong:** loosening the gate does not help. The first run stands as the tuned baseline. A likely reason is that colour is a weak cue here: across visits only 18% of same-object pairs pass the gate, and 13% of different objects pass it too.

## D19. "Last seen" is judged against the object's true box (2026-12-26, approved at Gate 2)
- **Evidence:** give a system perfect identity, and its position is still within 0.25 m of the object's centre for only 37% of 3RScan queries (68% synthetic). For objects over 2 m across it is 5% (`runs/phase2_3rscan_facts/ceiling_3rscan.txt`). The camera sees the front of a bed; the truth is its middle. The protocol's own rule (90th percentile of this error) would give a tolerance so wide that it says nothing.
- **Proposal:** count the position as right when it is inside the object's true box or within **5 cm** of it. Keep the distance to the centre as a second, reported number. All systems are rerun and both versions shown.
- **Why 5 cm** (`runs/phase2_3rscan_facts/position_rules_3rscan.txt`), given perfect identity:

  | Rule | Right object accepted | A different object in the same frame accepted |
  |---|---|---|
  | within 0.25 m of the centre (now) | 37% | 3% |
  | within 5 cm of the true box | 73% | 11% |
  | within 0.25 m of the true box (my first idea) | 80% | 27% |

- **Cost:** things lying on or against a large object can pass for it: 21% for objects over 2 m. Objects under 1 m are therefore also reported on their own.
- **Applied 2026-12-26.** The answers of both baselines are byte-identical to before; only the judging changed. Every results table shows the old score beside the new one, and objects under 1 m on their own.

## D20. No ObChange clip (2026-12-26, approved at Gate 2)
- **Evidence** (`runs/phase2_obchange_check/labels.txt`, label files only): the kitchen, the only room within the disk budget, has no repeated object in any recording, so it cannot show look-alikes. Labels sit on separately reconstructed table tops, not on images. Two recordings are 2.2 GB, as ROS bags.
- **Not checked:** pose quality. The points above already decide it.
- **Choice:** the replay clip stays synthetic, and the report says so. This is the fallback already in the plan.

## D21. Design decision from the Living Scenes study (2026-12-26, approved at Gate 2)
- **What the paper does:** "We treat unmatched instances as removed or added." Its recall counts only objects present in both visits, so matching an absent object to something else never lowers it.
- **Measured** on the 27 validation rooms that are not held out (`runs/repro_3rscan/output.txt`; 19 rooms and 44 visit pairs have usable objects), with their weights and matcher:
  - Recall 72.55% (148 of 204). A subset, prepared by our own script: **not** comparable with Table 3.
  - **Forced matches:** 143 objects were not offered by the later visit. 38 of them (27%; 95% interval over rooms 19 to 45%) were matched to something else.
  - **False "removed":** 137 objects were left unmatched. 53 (39%) were still in the later scan (32 with enough points, 21 with fewer than the 1024 the method needs). Another 61 (45%) were not in it, and the camera never had a proper view of their old place (fewer than two frames with 60% of it in the picture and depth there). For 9 (7%) the dataset itself lists a removal. Only 3 (2%) had no listing and an old place seen empty.
  - **Similarity alone cannot fix it:** a threshold that keeps 80% of the true matches still lets 42% of the forced ones through (AUROC 0.80).
- **Decision:** (1) every match competes with an explicit "none of these", judged on similarity, position and what was visible, not on similarity alone; (2) an unmatched object is *not seen again*, nothing more; (3) we say it left its old place only if later frames looked through that place. Otherwise the answer is "unknown".
- **What to expect:** on real rooms the third rule will rarely fire, because later visits often do not look at the old place. The gain should come from fewer wrong answers, not from more answers.
- **Test:** each part is switched off in the Phase 4 ablation. If a part does not help, the report says so.
- **Not counted above:** 5 first-visit objects in two visit pairs where the later visit had no usable object. The authors' code skips such pairs too.

## D22. What the FlyingShapes reproduction showed (2026-12-26)
- **Result** (`runs/repro_flyingshapes/`, 100 scenes, 400 scan pairs, 47 minutes on CPU): the released weights and matcher give 88.75% instance recall, and 97.50 / 78.00 / 72.00% of pairs with recall of at least 50 / 75 / 100%. All four equal Table 2 of the paper.
- **The published number is the greedy matcher's.** The paper describes Hungarian matching; the released evaluation is greedy, and greedy is what reproduces the table. Real Hungarian matching gives 90.58%. Counted by object ID the gain is 2.1 points (95% interval 0.6 to 3.6).
- **Twins are scored as errors.** 16 of 400 pairs contain the same shape twice. The evaluation counts a swap of the two as wrong, though nothing in the shape can tell them apart. By object ID, greedy gets 89.33%.
- **For our design:** use one-to-one Hungarian matching, and never ask a system to separate identical objects without other evidence.
- **The Hungarian gain does not clearly carry over to real rooms.** On the validation rooms it finds 151 of 204 against 148 for greedy; on the development rooms 102 of 132 against 105. We use Hungarian because one-to-one matching with a "none" option needs it, not because it was shown to be better there.
- **Limit:** every object is present in every scan here, so this data cannot show forced matches. See D21 for those.

## D23. Boxes are first grouped into "stays" (2026-12-27)
- **What:** a stay is one object at one place during one visit. A box joins a stay when its surface points land on the stay's surface and the stay, projected into the frame, fills the same box. One-to-one per frame.
- **Why not colour or centre distance:** on real rooms the visible centre shifts with the viewing side, and colour hardly separates objects.
- **Checked** (`runs/phase3_facts/memory_3rscan.txt`): 95.9% of real boxes are in a stay of the right object (synthetic 99.8%). An object falls into 1.43 stays per visit on average, so pieces must be joined later.
- **"Seen empty" is believed only for stays with 3 or more boxes.** Frames that call a place empty are wrong 327 times against 352 right for stays known from one or two boxes, and 108 against 474 for the others. This costs some true findings.
- **Boxes without usable depth** (2,314 of 30,306) can still join a stay by outline alone: 959 did, 94% correctly. They tell who and when, never where.

## D24. Identity: three small models and several kept explanations (2026-12-27)
- **What:** each pair of stays gets log-odds of being one object, from one of three logistic models with 5 inputs each: two pieces in one visit, the same place in another visit, or moved. Weights are fitted on development rooms and stored in `configs/identity_*.json`. The best 30 groupings are kept, always with "a new object" as an option.
- **How good, on rooms left out of the fit** (`runs/phase3_facts/fit_3rscan.txt`): same place 0.92, pieces 0.89, moved 0.84 (AUC). The moved model looks fine but only 295 of 47,830 such pairs are the same object, so it can rarely prove a move.
- **Sensitivity on real rooms** (`runs/phase3_facts/sweep_3rscan.txt`): keeping 100 explanations instead of 30 changes nothing that matters (74.0% against 73.8% at 80% coverage); keeping only one gives 69.3%. On synthetic rooms keeping one is no worse (76.6% against 75.5%).
- **Revision:** the explanations are rebuilt from what was seen by time t, so later evidence can overturn a match without changing earlier answers.
- **3RScan setting:** nothing moves within a visit, because each visit has one labelled model. The baselines are not told this.

## D25. One rule for "unknown" (2026-12-27)
- **Rule:** if something seen later could be the same object, and nothing proves otherwise, the answer is "unknown". Proof is: boxed in the same frame, two places in one still visit, or clearly different looks.
- **Evidence:** when such a later look-alike exists, the "last seen" time is right for 25% of real queries, against 82% when there is none (synthetic 48% and 96%).
- **Without the rule** (`ALIKE: 99` in `runs/phase3_facts/sweep_*.txt`), accuracy of answers falls from 85.9% to 70.0% on real rooms and from 94.0% to 80.1% on synthetic ones, while more questions are answered (68.6% against 52.4%, and 70.6% against 48.9%).
- **Set by hand on development rooms:** the looks limit (-2.5), and how much confidence is kept for a place not rechecked (0.4), seen empty (0.1) or with a look-alike (0.45). Phase 4 replaces these with fitted calibration or justifies them.

## D26. Two stronger comparison methods (2026-12-27, asked for by the user before Phase 4)
- **Why:** beating last-sighting alone says little. These two cover the main published approaches: a map that assumes things stay (`greedy_map`, matching rule of ConceptGraphs) and one that tracks belief using visibility (`persistence_map`, rules of HiPer). Both papers were read at source for the rules used.
- **What they are not:** the original systems. Colour histograms replace CLIP and DINOv2, HiPer's learned survival prior is one fixed number, and confidence and "unknown" are added by us. Never write "we beat ConceptGraphs" or "we beat HiPer".
- **Made as strong as is fair:** same boxes and colours; settings searched on the same development rooms, beyond the papers' values and past the edge of the first grid (`runs/phase3_rivals/tune_*.txt`), while our own weights are fitted without the room being answered. `persistence_map` also gets our box grouping and visibility test, so it differs only in linking and reasoning.
- **Result on real rooms** (`runs/phase3_rivals/compare_3rscan.txt`): accuracy at 80% coverage 74.0% against 68.4% (`persistence_map`, difference 5.6 points, 95% interval 1.6 to 9.4) and 64.9% (`greedy_map`, 9.0 points, 4.5 to 13.5).
- **Result on synthetic rooms:** no clear winner. `persistence_map` has 78.3% against our 75.7% (difference -2.6 points, interval -6.6 to 0.8). AURC favours ours, 0.122 against 0.144, but that interval also includes zero.
- The intervals resample rooms. They do not cover the choices made by hand on these rooms.
- Found on the way: the interval table compared with whichever system came first in the alphabet. It is now always last-sighting; the earlier tables were right, because it did come first.

## D27. Calibration and thresholds (2026-12-27; Gate 3 taken as approved by the instruction to do Phase 4)
- **What:** for each system and question type, one small curve turns the system's own confidence into the chance of being right: a slope, a base level and one offset per stated reason. Same procedure for all six systems (`scripts/fit_decision.py`). It replaces the hand-set confidence factors of D25.
- **How it is judged:** each room uses curves and a threshold fitted on the other rooms. The final values, fitted on all development rooms, are in `configs/decision_*.json`.
- **Offsets per reason stay:** on real rooms AURC 0.136 against 0.157 without them; at 80% coverage 81.4% against 80.6%.
- **Turned guesses:** a "same" or "different" guess that calibration finds more likely wrong than right is turned around. It is then only a best guess for the comparison at 80% coverage, never an answer. Reason: on synthetic rooms our best guesses on unanswerable questions were right 27% of the time against 80% for `persistence_map`, purely because of which way each defaults. The rule applies to every system.
- **Threshold:** the lowest with at least 90% accuracy of answers on left-out rooms, as written in the protocol. On real rooms no threshold reaches this for `greedy_map` and `latest_view`; they get the fallback rule.
- **Effect on ours, real rooms:** 35.4% answered at 89.8% accuracy (before: 52.6% at 85.8%); at 80% coverage 81.4% (before: 74.0%). Fewer answers, better ordered.
- **Against the others on real rooms, 80% coverage** (`runs/phase4_facts/compare_3rscan.txt`): 6.9 points above `persistence_map` (3.8 to 10.6), 13.5 above `greedy_map` (9.7 to 17.2), 28.0 above `last_sighting` (22.6 to 32.8). On synthetic rooms -1.6 against `persistence_map` (-6.8 to 3.5): no clear difference, though our AURC is lower (0.104 against 0.139).
- **Not perfect:** curves learn the mix of questions, so a different mix needs new curves. The identity weights of other rooms were fitted with the left-out room included, a small leak. `last_sighting` lands on a very high threshold on real rooms and answers only 1.9%; its accuracy there rests on 14 answers.

## D28. What the ablations show (2026-12-27)
Real rooms, accuracy at 80% coverage, ours minus the version without the part (`runs/phase4_facts/ablation_3rscan.txt`):

| Part taken out | Difference, points | Reading |
|---|---|---|
| Calibration | +7.5 (+5.0 to +10.2) | helps, but only by ordering questions of different types (D33) |
| Answerability rule (D25) | +4.2 (+1.6 to +6.8) | clearly helps |
| Several explanations | +0.9 (-0.5 to +2.4) | **not shown to help** |
| Position spread | 0.0 | no effect here; AURC slightly better with it (0.010) |
| Visibility ("seen empty") | 0.0 | **not shown to help** on real rooms |

- **Synthetic rooms:** calibration, answerability and visibility improve AURC; at 80% coverage no single part makes a clear difference.
- **Correction to Phase 3:** the 4.7-point gain from keeping several explanations was measured before calibration. Most of it was the single-explanation version being overconfident, which calibration repairs. We no longer claim that several explanations give better accuracy at equal coverage.
- **The parts stay** although two show no gain at 80% on real rooms. Removing them now because of development numbers would be tuning, and the replay in D30 needs the revision that comes from rebuilding explanations. The report says plainly what was not shown.

## D29. What "right" means in the disagreement case (2026-12-27)
- Written before looking at any case: a system is right if it gives a correct answer, or says "unknown" to a question the frames cannot settle.
- **What we found:** on real rooms `ours` and `single_hypothesis` differ on 109 of 720 questions, but in 96 of them the best guess is the same and only one of them dares to give it. Ours is right in 87, wrong in 22. This says more about confidence than about matching.

## D30. Bonus results (2026-12-27)
**B1, identity exchange** (`runs/phase4_facts/exchange_*.txt`). Synthetic rooms made for this test: 202 pairs after a gap of 2 to 10 s, 270 after a new visit. The first 80 rooms gave too few pairs (109 and 133), so 80 more were filmed to reach the 200 the protocol asks for; the rule and settings did not change in between.

| Same coverage for all | Swapped: ours | `persistence_map` | `greedy_map` | `last_sighting` | Half swapped, same order |
|---|---|---|---|---|---|
| Short gap, 80% | 0.0% | 0.0% | 0.0% | 2.5% | 0.4 / 0.0 / 3.5 / 14.6% |
| New visit, 72% | 2.6% (0.5 to 5.2) | 10.8% (6.3 to 15.1) | 3.1% | 13.4% | 17.0 / 2.1 / 49.0 / 36.1% |

- **Fair reading:** after a new visit ours exchanges both bins less often than `persistence_map`, but links one of the two wrongly far more often. Counting any mistake, ours is worse: 19.6% of pairs against 12.9%.
- **Where the method speaks up:** at its own threshold ours gives both links for only 18.5% of the pairs after a new visit, without any swap; `persistence_map` does so for 70.0% and swaps 10.6% of those.
- The rooms are new, but use the development shapes and colours. This is not a held-out result.
- When neither bin moved, nobody but `last_sighting` swaps. All the difficulty is in bins moved while unseen.
- 72% is the highest coverage every system reaches. `single_hypothesis` is level with ours (1.5%).
- **Real rooms:** 322 look-alike pairs in the 12 development rooms, new visits only. These used values fitted on the same rooms, so they are flattering; the held-out run will give the usable number.

**B2, overturned match** (`psm overturn`, `data_small/overturned/README.md`). A real mistake of our method, found by a search over all synthetic rooms. The same search (`runs/phase4_facts/overturned_synthetic.txt`) finds 6 wrong matches dropped and 8 right ones. So the replay shows that a match can be revised for good reasons, **not** that revising helps on balance.

**Evidence frames, fixed on the way:** when two objects are proven different through other sightings of them, the answer now also cites the frames that link the asked boxes to those sightings. Only cited frames changed; all scores are identical.

## D31. Robustness, gap length and disputed labels (2026-12-27)
Settings fixed at the values in `configs/`; the same rooms were used to fit them, so compare rows with each other, not with other tables.

- **Synthetic noise** (`runs/phase4_facts/robustness_synthetic.txt`): up to 40% missed boxes, box edges off by up to 20%, six times the pose noise or depth noise. Accuracy of ours at 80% coverage stays between 75.7% and 79.0%. With missed boxes or shaken box edges the questions are drawn again, so differences of a point or two mean nothing.
- **Extra pose error on real rooms** (`robustness_3rscan.txt`): with 3 cm and 1 degree per frame, or 6 cm and 1 degree per visit, ours goes from 81.6% to 80.7% and 80.4%. `persistence_map` stays between 74.7% and 75.7%. The sizes are typical ones (root mean square), with one random draw per level. So the results do not hang on 3RScan's poses being perfect. This does not prove that the poses carry no information from the future.
- **Gap length, real rooms** (`gap_3rscan.txt`), ours at 80% coverage: 90.2% within a visit, 79.1% one visit later, 67.8% two or more visits later. In the last group only 32% of the questions can be answered at all. On synthetic rooms: 96.5%, 97.4%, 74.9%, 49.9%.
- **Disputed labels** (`labels_*.txt`): reversing one of the three judgement calls changes 42 to 97 of 720 real labels. Correct "unknown" of ours moves from 85.7% to between 82.3% and 86.4%, and unsupported wrong answers from 4.1% to between 3.3% and 5.1%. On synthetic rooms the "it stayed there" rule matters more: 210 of 960 labels change and correct "unknown" falls from 83.1% to 61.2% (figures after D35), because our method makes the same assumption.
## D32. Work after the freeze, before the held-out run (2026-12-27)
- **Disk:** the user approved the 4.3 GB held-out download without deleting anything, so the project may exceed 10 GB. The archives are only checked for integrity.
- **The held-out run waits for the hand check** of 30 labels (synthetic questions). The run happens once. A labelling error found after it could not be repaired without seeing held-out results first.
- **Query records:** the main development questions and per-question judgements were missing from the repository. They are now beside each run (`queries.jsonl`, `judged.jsonl`), and `report/records.py check` recomputes every results table from them without 3RScan. They hold frame and box names, right or wrong, and position errors, but no image, position or label from 3RScan.
- **If the held-out run stops halfway** through a crash or power cut, before any results table is written: rename the unfinished folder, keep it, write down the reason here, and start again with the same tagged code. If a table was written, nothing is restarted.
- **Where new code goes:** `report/`, because the held-out script refuses to run if `src`, `configs`, `scripts` or `splits` differ from the tag.

## D33. Independent review after the freeze: what it found and what we do (2026-12-27)
An AI reviewer without our context tried to break the work. It found no leak, no scoring error that favours our method, and nothing that needs a new tag. I checked its findings with separate code before accepting them. **No setting, answer or label was changed.** Everything below was written before any held-out room was opened.

1. **Unequal knowledge.** On real rooms only our method (both versions) knows that nothing moves during a visit. Without it, ours has 76.7% at 80% coverage instead of 81.4%, and leads `persistence_map` by 2.3 points (-1.4 to 5.6) instead of 6.9 (`runs/phase5_facts/not_told_3rscan.txt`). So most of that lead comes from this knowledge. The lead over `last_sighting` is 23.3 points (18.4 to 27.6) without it. It was disclosed in LIMITATIONS but not next to the results. The reviewer also gave `persistence_map` a simple form of the rule and saw no gain; I did not repeat that trial.
2. **Moved objects on synthetic rooms:** ours 63.4% at 80% coverage, `persistence_map` 76.5%, difference -13.2 points (-20.3 to -5.4). Not reported before. When objects were removed, ours is 7.0 points better (2.1 to 12.1). On real rooms ours is 8.4 points better on moved objects (2.0 to 14.0) (`runs/phase5_facts/extra_*.txt`).
3. **Calibration (correction to D28).** The gain of 7.5 points comes from leaving out the hard "last seen" questions first. Within each question type accuracy at 80% coverage changes by about one point up or down, and AURC gets worse for left/right (0.114 to 0.148) and last seen (0.264 to 0.296).
4. **Required baselines.** With the frozen thresholds `last_sighting` answers none of the 720 real questions (1.9% in the left-out tables). They are now also reported as built, without calibration or fitted threshold.
5. **Stale location** was counted only if the frames had shown the place empty, narrower than the protocol's definition. The wider count (any left/right answer although A or B had moved or left since it was last boxed) is 4 of 71 for ours on real rooms and 7 of 78 on synthetic ones. The frozen count stays in the tables, the wider one is added.
6. **Disagreement case.** In 107 of 109 real disagreements both versions have the same best guess (96 where only ours answers, 11 where only the other does). The report also shows the first case, by query ID, where the best guesses themselves differ.
7. **Records check** covered only the main numbers. It now writes `table.md` and `metrics.json` again in full, and tests show that it notices a changed table, interval or judgement.
8. **Small points, disclosed:** intervals of the exchange test leave out resamples in which a system cannot reach the common coverage. The left-out threshold of a room uses confidences whose curves had seen that room; fitted without this, the reviewer got 34.9% answered and 91.2% right for ours, so it does not flatter us.

**Declared before the held-out run:** besides the tables of `scripts/heldout_run.sh`, `report/heldout_extra.sh` adds accuracy by case, the baselines as built, the wider stale count, the best-guess disagreements, and on real rooms ours without the still-visit knowledge, with curves fitted on development rooms (`runs/phase5_not_told_3rscan/decision.json`). All are reported whatever they show. The headline comparison stays the one in the protocol, always next to the version without that knowledge.

## D34. Blind check of the labels, done by Claude and not by a person (2026-12-27)
- **Who:** the brief asks for a check of the labels together with Kundan. At Kundan's request Claude answered the two sheets instead: 29 synthetic and 10 real questions, from the pictures alone. **No person has checked a label.** Claude also wrote the label code, so the check is blind but not independent.
- **Order:** the answers, the reasons and the comparison code were committed (`12942fd`) before any label was opened. No answer was changed afterwards. Everything is in `report/hand_check/`.
- **Can the pictures settle the question?** Viewer and label agree on 26 of 29 synthetic and 10 of 10 real questions.
- **Where both say yes,** they give the same answer to 11 of 12 synthetic and 6 of 6 real questions.
- **A mistake in the comparison:** for "last seen" `compare.py` asks for the wrong thing, namely that the true last picture is the marked one. It took the words stored by the sheet's “yes, I know for sure” button literally. Its first output (`result.txt`, kept as it came) therefore shows 8 false disagreements. `last_picture.py` compares the last picture that the viewer had named in the reason: right in 9 of 9. This correction was made after the labels were open.
- **Three disagreements are about how strict to be.** The label is stricter in question 2 (the old place is half hidden behind a red box, so it does not count as seen empty) and in question 14 (an object without a known twin has moved, but its old place was never seen empty). The viewer is stricter in question 19 (a second identical object could have stood where no picture had looked). In all three the label follows the written rules.
- **The fourth is a wrong label,** see D35.

## D35. A label rule used what no picture showed: corrected, new tag `freeze-v2` (2026-12-27)
- **The fault:** left or right does not count as answerable when A and B are less than 10 cm apart. This was measured between their true places at the time of the question. If something changed unseen after the last picture, the label used a place nobody saw. That breaks our own rule that two worlds with the same pictures get the same label. Question 27 of the check led to it. The review in D33 had missed it.
- **How many:** 7 of 960 synthetic development questions, in two rooms. In 3 an object moved out of view. In 4 an object was taken away and an identical one appeared elsewhere, so the pictures show a single object. The 720 real questions keep exactly the labels they had.
- **Decision:** Kundan left it to Claude, to be decided by common practice in the field. A known fault in the evaluation is corrected before the test rooms are opened, for all systems, under a new version, also when it costs us. Keeping it and printing a second set of figures would have left wrong numbers in the main tables.
- **Correction:** the gap is measured between the places where A and B were last seen. Unseen changes that alter the true answer are now counted as undetectable (12 synthetic questions instead of 9).
- **Test:** `tests/test_labels.py` changes everything that was not seen and requires the same label, on random small stories and on all 1,680 development questions. It fails on the old rule. This covers every label, where the check in D34 covered 39.
- **What changed:** the main development tables of both tiers were made again for all systems (`scripts/development_tables.sh`). The synthetic noise test was repeated too: only its column of correct "unknown" changes, by at most 0.7 points. The real noise test was not repeated, because no real label changed, and the exchange test asks only "same object?". Questions, answers, curves, thresholds, accuracy, AURC and calibration error are identical. On synthetic rooms five figures about answering or not change by less than 1 point. Our unsupported wrong answers go from 7.6% to 8.3% and those of `persistence_map` from 8.5% to 8.3% (`report/label_change.py`, `runs/phase5_facts/label_change.txt`). On real rooms no figure of a results table changes. Only in the table of reversed rules one more label changes when a place from an earlier visit counts as known (42 instead of 41). Tables of Phases 1 to 3 keep the old labels.
- **Tag:** `freeze-v2` replaces `freeze-v1`, which stays in the history. Between them only the label rule, one sentence of the tables and the name of the tag differ in `src`, `configs` and `scripts`. The archives of the real held-out rooms were being downloaded at the time. No held-out room had been opened or generated.
- **Rehearsal:** the complete held-out scripts were run once in a separate copy, on development rooms, before the tag. They finished, refused a changed file, and refused a second run.

## D36. The held-out run, once per tier, and how we read it (2026-12-27)
- **Run:** `scripts/heldout_run.sh` once on 16 synthetic and once on 20 real rooms, with code equal to `freeze-v2`. Both finished on the first try. Nothing was tuned, refitted or rerun afterwards. The raw outputs were committed before anything was explained. Then `report/heldout_extra.sh` made the tables declared in D33.
- **Real rooms, 80% coverage:** ours 79.1%, `persistence_map` 76.0% (+3.0, 0.5 to 5.7), `greedy_map` 71.2% (+7.8, 4.3 to 11.7), `last_sighting` 53.1% (+25.9, 21.3 to 30.8). At its own threshold ours answers 37.4% with 89.5% right.
- **Without knowing that a visit is still:** 76.6%, and only 0.5 points above `persistence_map` (-2.8 to 3.7). **So we claim no gain over the HiPer-style map as a method,** only over the required baselines and the ConceptGraphs-style map. The lead of 3.0 is always shown next to this one.
- **Synthetic rooms:** ours and `persistence_map` both 74.6%, 12.5 points above `last_sighting`. The threshold gives 86.3% right answers instead of 90%; all systems are too confident on the new shapes, colours and textures.
- **Not confirmed:** being better on moved real objects (development +8.4; held-out +1.7, -2.5 to 6.0) and on removed synthetic ones (+7.0; +2.9, -1.2 to 6.4). **Confirmed:** being worse on moved synthetic objects (-13.2; -7.9, -16.4 to -0.9).
- **Looked up afterwards, to explain cases** (`report/notes.py`, `report/box_check.py`): three of the six real cases shown share one weakness, another object at the old place is taken for the old one. One error comes from our data: boxes are drawn from the scanned model without comparing with the measured depth, so an object hidden by something the scan does not contain still gets a box. 2.9% of held-out real boxes show something over 0.5 m from their object, and 31 of 1,200 questions use one. All systems get the same boxes. We leave it: changing the data after the run would mean a second look at the test rooms.
- **Labels:** the test of D35 also passes on all 2,160 held-out questions.
- **What the four failures show:** real ones are described without pictures until the 3RScan terms are settled. The four with frames are synthetic: the three most confident of their kind, and the first outdated place in the list.

## D37. Four additions after the held-out run, none of which changes a result (2026-12-27)
Going through the assignment once more showed that some work was not visible. Method, settings, labels and held-out answers are as before (`git diff freeze-v2 -- src configs scripts splits uv.lock` is empty).
- **What a state is worth** (`report/places.py`, both held-out sets). The assignment asks that a remembered place be told from a current one, and the report only described this. "Seen empty" is right in 14 of 17 recorded real cases and 48 of 48 synthetic ones, and ours then never answers left or right. On real rooms "in view now" is hardly better than "remembered" (73.9% against 69.1% really there).
- **Corrected before use:** the first version of this table asked whether an object had moved since its last true picture. By that, "seen empty" looked wrong for 27 of 40 real places. The question was wrong: the state speaks about the place the method remembers, and most of these objects had already left it. The table now uses the reported place and the scorer's own 5 cm rule, on "last seen" questions, whose saved answers contain that place.
- **What better looks could add at most** (`report/feature_ceiling.py`, development rooms, reads the truth on purpose). Knowing the true class of everything gives +1.2 points at 80% coverage (-2.4 to 5.4), and the exact look +0.7 (-3.5 to 5.2). "Last seen" gains about 10 points. **Choice:** no learned features. They would need weights, a new freeze and new test rooms, for a gain that may be zero in this design.
- **Growth** (`report/scaling.py`): finding explanations grows with the number of remembered places, from under 1 ms at 18 places to a median of 12 to 24 ms at 85 to 93, slowest 283 ms. The laptop's speed varied almost threefold, so these are rough.
- **A page per question** (`report/viewer.py`): no server, no library, observations only. Pages of 3RScan rooms contain its images and stay in `runs/explain/`, which git ignores.
- **Rejected:** an HTTP API. The assignment does not ask for one, and `psm explain` and `answer_one` already answer a single question.

## D38. A second version of the method, for objects that were moved (2026-12-28)
- **Why now:** the held-out run (D36) confirmed that ours is worse on moved synthetic objects than the HiPer-style map, and the report could only guess the reason. Kundan asked for the known weaknesses to be fixed.
- **How we keep it honest:** work on the branch `v3`, on development rooms only. The held-out rooms of `freeze-v2` are used up: they were not looked at for this, and the new version is not run on them. It gets its own tag `freeze-v3` and its own unseen rooms (D40). The report shows both held-out results, the first one unchanged.
- **Gate, set before the work:** go on only if the development rooms improve and the real ones do not get worse.
- **Cause, measured:** the matching weights were fitted on single pairs of sightings. Nearly all pairs are different objects, so 50 of 58 truly moved synthetic places (63 of 72 real) scored below "a new object", which cost nothing. In 47 of 108 synthetic "last seen" questions about moved objects this gave the old place, although our own memory had seen that place empty in 21 of them.
- **Changes:**
  1. The weights are fitted on the choice that is really made: which earlier object is this, or is it a new one? A new object in a later visit has a cost, fitted with the rest (`scripts/fit_identity.py`).
  2. The search also asks what a possible match could be instead (`hops: 2`, stronger links only) and keeps 100 explanations. Before, a laptop could be taken for the bottle at the old place, because the bottle's own better match was not considered.
  3. An object whose boxes always touch the picture's edge was never seen whole. Its size is then a lower limit and not held against a match. The distance moved is a new input.
  4. An asked box without usable depth is placed by the outline of the known places of that visit, at the time of the question. This never enters the memory.
  5. "They are two, because sightings linked to them were boxed together" has its own reason, and so its own calibration, apart from a direct sighting side by side. On real rooms it was right in 34 of 51 cases, the direct one in 33 of 40.
- **What it costs:** the rule for the threshold is unchanged (90% right on left-out rooms). The better method reaches this with more answers, so it says "unknown" less often, also where the label says that the pictures cannot settle it. At an equal number of answers the two versions are about level in this; the tables show both. **Corrected 2026-12-29: true for synthetic rooms only.** Held to as many answers as the first version gives, the second declines 76.5% of the unanswerable real questions, the first 85.7% (-9.2 points, -15.1 to -2.3); on synthetic rooms 80.1% against 83.1% (-3.0, -10.7 to 4.7) (`report/per_type.py`; with the tables from before D48 the same picture). I had written the sentence without measuring it on real rooms.
- **A bug found on the way, by reading and then by a test:** what was worked out with an asked box of change 4 could be reused for a later question. A replay would then have given another confidence. Fixed before any table was made (`tests/test_memory.py`).
- **Two contradictions found with the viewer, and removed:** (a) the last places of A and B were chosen one by one, so both could be put at one spot. Now the likeliest *pair* of places is used, from explanations that keep A and B apart. (b) The check for a later look-alike took the object's sightings from an explanation in which the object had already moved on. Neither changes accuracy at 80% coverage by more than 0.1 points on development rooms. Adding up the sides over all explanations instead of using the likeliest pair was also tried: more confident, but worse ordered on real rooms (AURC 0.138 against 0.119), so rejected.
- **The same rules for all:** rivals, baselines, labels, scoring and tolerance are untouched.

## D39. Tried for the second version and rejected (2026-12-28, development rooms)
- **A learned confidence** from named facts (visits passed, number of sightings, runner-up): the order of the answers got worse on synthetic rooms (AURC 0.107 to 0.117 against 0.076) and not better on real ones.
- **More hand-made looks** (colours corrected for the light, colour ratios, gradient histograms): no consistent gain.
- **Never answering when an unsettled reason is given:** more correct "unknown" (71.3% instead of 65.5% synthetic), but more than twice the needless ones. The common rule was kept.
- **A lower overlap for joining boxes without depth to the memory** (0.35 instead of 0.5): +0.5 points on real rooms in one trial. Too small to act on.
- **Learned image features:** not added. Measured after the freeze: knowing the true class of every object would add 3.3 points at 80% coverage on real development rooms (0.2 to 5.9), and knowing which objects look alike 3.6 (1.0 to 5.9). In the first version the class added only 1.2 (-2.4 to 5.4). So better looks have become worth trying, but that would be a third version and need new test rooms (`runs/v3_facts/feature_ceiling.txt`).
- These numbers are from trials outside the repository, except the last.

## D40. New unseen rooms for the second version (2026-12-28)
- **Synthetic:** a third family of rooms, shapes, colours and textures (`heldout_v3` in `src/psm/synthetic/world.py`). It shares nothing with the other two; a test checks this.
- **Real:** all 47 validation rooms are used up. The new 20 come from the 3RScan training rooms that are not in our development set, by the same rule, sizes and strata as before, with a new salt, from metadata only (`scripts/make_splits.py`). Nothing of ours was trained on them. 72 visits.
- **Consequence:** the two held-out results come from different rooms, so they may not be subtracted from each other. How much the second version adds is read from the development rooms, where both answered the same questions.

## D41. An HTTP API after all (2026-12-28, replaces the last point of D37)
- **Why:** Kundan asked for the extras. `psm serve` answers over HTTP and shows a page on which one can choose a moment, click two boxes and ask.
- **Kept small:** the standard library only, one file and one page. It calls the same code as the evaluation; a test compares its answers with a replay from nothing, in any order of time. A box from later than the question is refused with status 409.
- **Limits:** no login, listens only on the own computer, reads its data once at the start. Not meant to be put on a network.

## D42. Tables of the second held-out run, declared before it (2026-12-28)
- **Main run:** the same tables as for `freeze-v2` (`scripts/heldout_run.sh`). The comparisons are those of EVAL_PROTOCOL section 10.
- **Extra tables:** those of D33 (`report/heldout_extra.sh`), and one new: right answers, correct and needless "unknown" when every system answers the same share of the questions (40 to 80%). It is there because the second version says "unknown" less often (D38), and a reader should see whether that is a worse method or only another threshold.
- **Without the knowledge that a visit is still:** ours also runs without it, with curves and threshold fitted that way on the development rooms (`runs/v3_not_told_3rscan/decision.json`). The lead over the HiPer-style map is never quoted without this second number.
- **Not repeated:** the version of `freeze-v2` is not run on the new rooms by default. If it were, that would be a third use of held-out rooms for one comparison that the development rooms already answer.

## D43. A test with boxes from a real detector, fixed before it is run (2026-12-28)
- **Question:** all our real boxes come from 3RScan's labels, with noise. What remains if they come from an open-vocabulary detector?
- **Design:** OWLv2 (base, patch 16, ensemble) with one fixed list of household words, score above 0.2, of two boxes overlapping by more than 0.6 the surer one. The 12 real development rooms, every fourth frame and those the questions need. Each question keeps its asked boxes, because the assignment gives them. All systems, frozen settings, nothing fitted again. Compared with the usual boxes on the same frames.
- **Scoring:** a detector box counts as a sighting of an object if it overlaps the object's true box by half. Whether the frames can settle a question is worked out again for what was boxed.
- **Why development rooms:** it is a test of robustness, and held-out rooms are for the main result only. No setting will change because of it.
- **Changed after looking at six frames, before the run and before any score:** the pictures are turned upright for the detector, and its boxes turned back. 3RScan's phone was held upright, so its pictures lie on their side: by the poses, "up" points to the left in 98.5% of the development frames. Any real system would turn them. Also the picture is now resized as in the model's own configuration.
- **State:** Kundan allowed the download on 2026-12-28. Weights from Hugging Face, `google/owlv2-base-patch16-ensemble`, commit `cfd3195b`, SHA-256 checked. The run took about 7.5 s per frame on the CPU for 4,484 frames.
- **Result (2026-12-29):** at 80% coverage ours falls from 82.1% to 64.2%, the HiPer-style map from 72.6% to 60.4%, last sighting from 54.3% to 50.0%. The lead over the HiPer-style map is 3.8 points (-1.4 to 8.3): **not clear**. With the frozen threshold 74.7% of our answers are right instead of 89.8%, so the confidence cannot be trusted with these boxes. No labelled truth changed for "same object?" or "left or right?", so the fall is in the answers.
- **Cause:** 67.3% of the detector's boxes lie to 80% or more inside another box of the same frame; of the true boxes of tracked objects, 15.2%. (An earlier version of this line said 68.5% and 16.3%; that count left out frames with a single box.) It boxes a desk twice, a cabinet and its drawers, a bed and its pillows. Our rule "two boxes in one frame are two things" then separates sightings of one thing: wrong "different" answers rise from 30 to 76 of 240, 69 of them given with that reason.
- **Added after this result, written down before it was run:** the same test with one box per thing. Rule and limit stay as in `report/detector_boxes.py` (of two boxes that share more than 0.6, the surer one stays), but the share is taken of the smaller box and not of both together, and asked boxes count as the surest. One try, no other limit. All systems get these boxes, the frozen method is not touched. Whatever comes out, both results are reported, and the first one stays the main one, because it was fixed in advance.
- **Result of the follow-up (2026-12-29):** ours 71.7% at 80% coverage, HiPer-style map 66.5%, last sighting 53.0%; difference to the HiPer-style map 5.2 points (1.2 to 9.9). About 40% of the loss comes back. The cost: only 41.5% of the visible objects are still boxed, instead of 69.0%. Of our answers 76.3% are right, so the confidence is still too high. One object called two: 50 of 240.
- **What it means:** the method is not ready for a detector that boxes parts. The clean repair belongs in the method: two boxes of which one lies inside the other prove nothing. That would be a third version, needing new held-out rooms, so it is not done.
- **Cost:** 6.8 s per question with the detector's boxes, 1.2 s with one per thing, 0.5 s with the usual ones, because many more places are remembered.

## D44. Second held-out run, synthetic rooms (2026-12-28)
- **Run:** `scripts/heldout_run.sh synthetic`, once, code equal to `freeze-v3`, 16 rooms of the third family. Extra tables of D42 after it.
- **At 80% coverage:** ours 81.8%, HiPer-style map 74.9% (difference 6.9 points, 1.3 to 11.6), ConceptGraphs-style map 75.4% (6.4, 1.6 to 10.9), last sighting 65.9% (15.9, 9.6 to 21.2).
- **Moved objects:** 72.5% against 65.3% for the HiPer-style map (difference 7.2, -1.2 to 15.7). By the rule of EVAL_PROTOCOL section 12 the weakness counts as repaired. We do not claim to be better there.
- **Not good:** the threshold was chosen for 90% right answers and gives 85.2%. "Left or right" answers are right in 72.4%. Ours answers more questions about places that are out of date: 38 of its 156 left/right answers, 30 of them wrong.
- **Reason for the last point:** the 90% is asked for over all question types together. "Same object?" answers are right in 96%, which leaves room for weaker "left or right" ones. A target per type is an idea for later. It is not changed now, because these rooms have been seen.
- **At an equal share of answers** (40 to 80%) ours has more correct "unknown" than the HiPer-style map at every level.

## D45. Second held-out run, real rooms (2026-12-29)
- **Run:** `scripts/heldout_run.sh 3rscan`, once, code equal to `freeze-v3`, 20 rooms, 72 visits, 1,200 questions. The first download had stopped at 21 visits while its job reported success; all 216 files were checked against their logged checksums before the run. Extra tables of D42 after it.
- **At 80% coverage:** ours 81.1%, HiPer-style map 77.7% (difference 3.4 points, 1.2 to 5.9), ConceptGraphs-style map 68.1% (13.0, 8.2 to 17.7), last sighting 53.0% (28.1, 23.0 to 33.4).
- **Without the knowledge that a visit is still:** the lead over the HiPer-style map is 3.1 points (1.0 to 5.6). By the rule of EVAL_PROTOCOL section 12 it may be claimed as a lead of the method. In the first test this interval included zero (D36).
- **Threshold:** 89.2% of the given answers are right (90% intended), 54.8% of the questions are answered, the HiPer-style map 26.2%.
- **Moved objects:** 83.8% against 78.0% (5.8 points, 2.5 to 10.1).
- **Not good:** questions about removed objects, 40.7% against 44.8% (-4.1, -14.8 to 4.7). At 80% of all questions answered, ours has fewer correct "unknown" than the HiPer-style map (22.4% against 26.3%); at 50%, more (69.2% against 54.2%). 34.4% of the answerable questions stay unanswered. All 17 left/right answers from outdated places are wrong.
- **Typical mistake:** a thing of another kind near the old place is taken for the object, or two touching things are grouped as one (`runs/heldout_v3_3rscan_extra/notes.txt`).
- **Added after the run:** `report/pair_mistakes.py` adds up "both swapped" and "one wrong" for look-alike pairs and gives an interval. It reads saved answers only. Nothing was changed or run again. After a new visit on the held-out real rooms, any mistake: ours 1.4% of the surest 53% of pairs, HiPer-style map 24.6%. Whether this comes from the still-visit knowledge was checked on development rooms: 0.6% with it, 2.4% without, HiPer-style map 19.4% (`runs/v3_not_told_3rscan/exchange.txt`).

## D46. A third version: boxes of a real detector, and "can this be answered?" (2026-12-29)
- **Why:** two weaknesses of the second version. (1) With the boxes of a real detector it falls from 82.1% to 64.2% at 80% coverage (D43). (2) It says "unknown" to only 65.8% of the unanswerable held-out real questions; the first version, on its own rooms, to 85.2%. Kundan asked for both.
- **How we keep it honest:** branch `v4`, development rooms only. All held-out rooms are used up and are not touched. `main` stays on the second version. If the gate below is passed, the third version gets its own tag and one test on new rooms. The results of the second version stay in the report.
- **Seen before writing this:** on development rooms, a second limit on "can the frames settle it?" raised correct "unknown" from 63% to 79% (real) and 64% to 82% (synthetic) at the same 90% rule, for fewer answers. Three strictness settings were looked at.
- **Rule for the second limit, for all systems alike:** every system gets a second small curve, from its type, reason and confidence to the chance that the frames can settle the question. Two targets instead of one: at least 90% of the given answers right (as before) and at least 80% of the unanswerable questions declined. Among the limits that reach both, those that answer the most answerable questions. Always fitted without the room they are used on. Confidence and accuracy at 80% coverage do not change through this.
- **A detector's boxes:** a detector may box one thing twice, labels never do. That is a fact about where the boxes come from, given in the settings, like the still visits of 3RScan. For a detector, weights, curves and limits are fitted on its own boxes on development rooms, for all systems alike.
- **Gate, set before the work.** Go on only if, with left-out rooms: (a) usual boxes: accuracy at 80% coverage not lower than the second version by more than 0.5 points on either tier; at least 88% of the answers right; correct "unknown" at least 75% on both; (b) detector's boxes: accuracy at 80% coverage at least 72%, and the interval of the lead over the HiPer-style map, treated alike, above zero; at least 88% of the answers right. If not, the second version is submitted and this is reported as tried.

**What came out (29 Dec 2026, development rooms, left-out rooms throughout).**
- **Part (b), a detector's boxes: not reached.** Best result 72.0% at 80% coverage with 84.9% of the answers right; 88% was asked. Tried, in this order (`runs/v4_facts/trials.txt`, answers in `runs/v4_trials`, code at the tag `v4-detector-trial`):
  1. Curves and limits fitted on the detector's boxes: 64.1%, as before. It does make the answers more honest: 83.3% right instead of 74.7%, for fewer answers. With both systems treated so, the lead over the HiPer-style map is 7.8 points (3.3 to 12.5).
  2. A box inside another no longer proves two things, weights fitted again: 64.1%.
  3. One box per thing (the filter of D43), weights fitted on those boxes: 72.0%. The filter alone had given 71.7%, so fitting adds nothing.
  4. The detector's names as evidence, for the map systems too: 69.6%. Names group the boxes of a visit better (share of same-object pairs kept together 64.6% to 72.1%, purity 79.7% to 85.6%), but of 720 questions 49 became right and 59 wrong.
  5. A fitted rule for which stay a box joins, instead of votes plus outline: at equal purity (92.5%) it keeps 63.2% of the pairs together, the present rule 72.9%. Not used.
- **Where the loss comes from:** with the boxes of one visit grouped by the truth, ours would reach 81.1% on the detector's boxes and 90.6% on the labelled ones (80.2% now, same frames). So the weak part is grouping boxes within a visit, not matching between visits. Boxes are too coarse for it; outlines of the objects (masks) would be the next thing to try. That needs another model and is not done.
- **No further tries.** Five were made on the same twelve rooms. Going on until one passes would be fitting to these rooms.
- **Part (a), "can this be answered?": its numbers are reached.** Real / synthetic: accuracy at 80% coverage 82.1% / 86.7% (unchanged by construction), 90.6% / 91.1% of the answers right, correct "unknown" 63.1% to 78.2% / 64.4% to 79.0%, answered 51.8% to 42.6% / 71.4% to 62.3% (`runs/v4_facts/limits_*.txt`).
- **Not all of that gain is the new check.** The second version, only made so strict that it answers as many questions, would decline 72.4% / 74.9%. The check itself adds 5.8 points (0.4 to 12.1) on real rooms; on synthetic ones 4.1 (-2.3 to 10.7), which may be nothing.
- **What the gate says:** it asked for (a) and (b) together, so by the rule as written the second version is submitted and this is reported as tried. Part (a) does not depend on part (b). Whether it gets a test of its own is Kundan's decision; if it does, the report must say that the rule was split after the results were known.
- **Decision (29 Dec 2026):** no test of its own. The rule asked for both parts and one failed. Most of the gain in part (a) is only a stricter setting, and accuracy at 80% coverage does not change. The second version stays, and the report says what the third one tried. Code: branch `v4`; the detector trials: tag `v4-detector-trial`. Here only the tables: `runs/v4_facts/`.
- **Added after D48:** these numbers rest on the first fit of the left-out weights. Part (a) was computed again from the corrected answers with the same code (`limits_*_corrected.txt`), real / synthetic: correct "unknown" 65.5% to 79.5% / 63.0% to 79.3%, right 90.1% / 91.5%, answered 50.1% to 42.1% / 72.3% to 62.3%; against the present version made equally strict +6.8 points (2.9 to 10.8) / +4.4 (-1.1 to 10.3). So on real rooms about half of the gain is only a stricter setting, on synthetic ones most of it. Nothing changes in the decision. The tries of part (b) were not repeated.

## D47. Would learned image features help? Fixed before anything was computed (2026-12-29)
- **Question:** the assignment allows optional frozen features, and all looks here are a colour histogram and a rough size. Two things follow. Ours might be better with learned features (D39 only measured an upper limit). And the comparison may be unfair: ConceptGraphs and HiPer were built for CLIP and DINOv2 features, and our maps in their style get colour instead.
- **Where:** the 12 real development rooms, 720 questions. No held-out room is touched.
- **Features:** DINOv2-small (`facebook/dinov2-small`, commit `ed25f3a3`, SHA-256 checked, Apache 2.0, 88 MB), frozen, on the CPU. Input is what every system gets: the same small pictures and boxes. A box is widened by a tenth of its size on every side, turned upright (D43), filled up to a square with grey, and scaled to 224 pixels. The vector of the class token, scaled to length 1, is kept per box. Vectors of one place, or one mapped object, are averaged. A vector depends on one frame only, so nothing can come from the future.
- **In ours:** one more input beside colour and size in all three matching models, one minus the cosine between two places. Weights fitted again, always without the room they are used on.
- **In the two maps:** the vector takes the place of the colour histogram, as in the papers. Their settings are searched again on the same rooms, by the same measure (AURC), on both earlier grids together (D26). If the best setting lies on the edge of the grid, the grid is extended beyond that edge once.
- **For all:** calibration curves and thresholds by the usual procedure. The two required baselines stay without learned weights, as the assignment asks.
- **Compared,** at 80% coverage, with 95% intervals over rooms: (1) ours with features against ours; (2) each map with features against itself; (3) ours as submitted against each map with features; (4) ours with features against each map with features. (3) and (4) against the HiPer-style map also without the knowledge that a visit is still (D42).
- **Expected:** ours gains little. Knowing the true class would add 3.3 points (0.2 to 5.9), and features know less than that. The maps gain more than ours, because looks weigh more in their rules. Our lead over them shrinks.
- **What follows from it:** nothing in the submitted method, its settings or its held-out results changes. One model, one way of cutting the picture, one try. All four comparisons go into the report, also if a map with features passes ours.

**What came out** (`report/features.py`, `runs/v3_facts/features*.txt`; ours with the corrected fit of D48, made again before any accuracy was looked at).
- **The features do carry more than colour.** Telling one object from two by a single cue, AUC: at another place 0.87 against 0.69 for colour, near the same place 0.86 against 0.75. So the test was not lost by a weak input.

| At 80% coverage, real development rooms | With colour | With features | Gain | Ours as submitted ahead | Ours with features ahead |
|---|---|---|---|---|---|
| `ours` | 82.3% | 82.5% | +0.2 (-1.2 to 2.1) | - | - |
| `persistence_map` | 74.5% | 75.3% | +0.9 (-3.0 to 5.9) | +6.9 (2.3 to 10.1) | +7.1 (3.1 to 10.1) |
| `greedy_map` | 67.9% | 67.4% | -0.5 (-3.8 to 1.7) | +14.9 (8.7 to 21.4) | +15.1 (9.5 to 21.9) |

- Without the knowledge that a visit is still, against the HiPer-style map with features: ours as submitted +4.0 (-1.0 to 8.7), which may be nothing; ours with features +6.9 (2.8 to 10.2).
- So both advantages taken away at once, the lead of the submitted method over that map is not certain. The report says so.
- **I expected** ours to gain little, the maps more, and the lead to shrink. The first was right, the second was not: no system gains measurably, and the lead over the HiPer-style map goes from 7.8 to 6.9 points.
- **Not planned, seen in the table:** without the knowledge that a visit is still, features bring ours from 79.3% to 82.3% (+3.0, 0.3 to 4.7), as far as that knowledge does. With features ours also answers more (54.2% instead of 50.1%) and declines less of what cannot be settled (58.4% instead of 65.5%).
- **Settings of the maps:** the best were on the edge of the grid, so it was extended once, and nothing better was found. For the HiPer-style map the best weight of place against looks is then the published one, 0.25 (its published similarity limit of 0.5 is nearly as good as the best one, 0.3: AURC 0.243 against 0.240). With colour it needed 2, eight times as much weight on place. That is a sign that the map works as its authors meant it.
- **Reading:** on these rooms the lead does not come from giving the maps colour instead of learned features. It does not show how the original systems would do.
- **Limits:** development rooms, one small model, one way of cutting the pictures, small pictures.

## D48. Three development rooms had not been left out of the weights (found 2026-12-29, after both tests)
- **What was wrong:** on development rooms the matching weights are fitted once for every room, without it. To save time, `scripts/fit_identity.py` starts each of these fits at the weights of *all* rooms. The loss has kinks, because an object counts by its best pair. If the start lies on one, the search for better weights stops at once, and the room keeps weights that have seen it. This happened for `rio_dev_11`, `syn_dev_10` and `syn_dev_13`; `rio_dev_02` moved by at most 0.003. All other rooms got weights of their own, but from a start that knew them.
- **How it was found:** in the test with learned features (D47) three rooms had exactly the same weights, which cannot be right.
- **Not affected: both held-out tests.** Their rooms were in no fit. The submitted weights come from all development rooms, as intended. The first version neither: its fit starts from zero.
- **Affected:** the development tables of the second version (D38, D39, D42), of the third (D46), and a little the frozen curves and thresholds, which were fitted on these answers. The frozen values stay as they are; changing them now would make another version.
- **Repair:** `report/left_out.py` starts each fit from the simple first fit on the *other* rooms and gives it as many steps as the fit on all rooms. `tests/test_left_out.py` changes the left-out room and requires the same weights. `scripts/` stays as frozen. All development tables that need such weights were made again with the frozen code (`report/left_out_again.sh`, `runs/v3_clean_*`); the report uses these.
- **What it changed for ours** (before, after). The other systems have no such weights, and their answers came out the same.

| | Real rooms | Synthetic rooms |
|---|---|---|
| Right at 80% coverage | 82.1%, 82.3% | 86.7%, 86.8% |
| Answered | 51.8%, 50.1% | 71.4%, 72.3% |
| Right when answering | 88.5%, 88.9% | 89.6%, 89.8% |
| Correct "unknown" | 63.1%, 65.5% | 64.4%, 63.0% |
| AURC (lower is better) | 0.119, 0.130 | 0.077, 0.077 |
| ECE | 0.032, 0.052 | 0.033, 0.033 |
| Threshold | 0.7721, 0.7616 | 0.6536, 0.6469 |

- **Reading:** accuracy at 80% coverage and the gate of D38 hold. On real rooms the order of the answers and the calibration had looked a little better than they are.
- **Lesson:** a result that is "left out" needs a test that changes what was left out. The labels and the causality had such a test, the weights had none.

## D49. One threshold for each type of question: measured, not used (2026-12-29)
- **Why:** the report named the common threshold as the main weakness (D44) and a target per type as the next step. A next step should be measured before it is praised.
- **How:** the same rule (90% right on the other rooms), once for all questions and once for each type. Saved answers of the development rooms, corrected weights (`report/per_type.py`, `runs/v3_clean_facts/per_type.txt`).
- **Synthetic rooms:** correct "unknown" rises from 63.0% to 78.7%, but only 58.2% of the questions are answered instead of 72.3%, and needless "unknown" goes from 6.4% to 19.4%. "Left or right" is right in 85.1% instead of 83.1%, for half as many answers.
- **Real rooms:** hardly any change (correct "unknown" 65.5% to 67.2%; "left or right" 86.9% to 86.2% right).
- **Reading:** the common threshold lets weak answers through, but it is not the whole cause. Of the 43 wrong "left or right" answers in the second synthetic test 30 rest on a place that was out of date. The missing piece is a better estimate of whether something nobody looks at is still where it was. The report now says so. The method is not changed.
- **Also measured with it:** is the second version worse than the first at saying "unknown", or only bolder? Both, on real rooms. See the correction in D38. The confidence is fitted to the chance of being right, and a good guess can be right without proof; the second version guesses better. The second limit of the third version (D46) is the repair that was tried.

## D50. Report laid out for the reader, and how its examples were chosen (2026-12-29)
- **Layout:** page 1 shows the task, the main result and its limits. Then a table that says where each point of the assignment is answered. Long tables are in the appendix. Every number is still filled in from saved outputs by `report/build.py`.
- **The example on page 1 was picked by hand,** from a synthetic development room, because it explains the task well. The report says so. It is no evidence.
- **All other cases are picked by a rule** (`report/cases.py`): the most confident failure of each kind, or the first case in the order of the questions.
- **Chosen after the test:** the comparison with the version that keeps one explanation, where both answer and say the opposite. On the held-out synthetic rooms this happens in 15 of 279 questions; ours is right in 12, the other in 2, neither in 1. On the held-out real rooms both answer only 27 questions, and never say the opposite. The report shows the first case each way, also the one that ours gets wrong.
- **Nothing was run on held-out rooms for it.** The saved answers were read and their frames drawn.

## D51. The method drawn, and its matching space measured (2026-12-31)
- **Why:** the report had one small flow chart. It never said what two places are compared by, that there is no learned embedding, or how places help to settle identities. The assignment asks for exactly this ("choose what to remember and what evidence warrants updating an object's identity or location").
- **New in section 4:** the architecture; one comparison input by input; what the kept explanations hold at two moments of the example on page 1; what a later depth picture says about an old place; the formula for left and right. `report/cases.py` and `report/space.py` write the numbers (`runs/v3_facts/inside.json`, `space.json`, `space.txt`), `report/drawings.py` draws them, `tests/test_drawings.py` checks that the drawn columns add up to the log-odds.
- **Measured on the 12 real development rooms** (55,718 pairs of places from different visits, weights fitted without the room itself). How often does a pair of one object score higher than a pair of two?

| | against a look-alike | against any other object | best earlier place is right (838 places) |
|---|---|---|---|
| Colours alone | 0.65 | 0.77 | 34.4% |
| Learned features alone (DINOv2, D47) | 0.70 | 0.90 | 66.9% |
| All evidence of the submitted method | 0.89 | 0.95 | 82.0% |

- **Reading:** looks tell look-alikes apart only poorly, learned or not. Look-alikes are things of the same kind and size, or listed by 3RScan as interchangeable; so they may differ in colour.
- **Not expected:** weighing 100 explanations does not find the right earlier place more often than the best single pair does (80.7% against 82.0%). What they are worth shows in the answers (one explanation instead of many costs 3.6 points on real rooms). The report says both.
- **Corrected while measuring:** the first run sorted the pairs by measured distance. A thing that had stayed but was measured badly then counted as "at another place" (671 pairs instead of 295). The groups now follow the truth. No number of that run is used.
- **Other gaps in the report, now filled:** what each baseline and map does (section 5); how exact the positions are, and what stood at those far off (of 39 synthetic answers more than half a metre off, 26 give the place of another object; `report/places.py`); the noise tests as a chart (results of 28 December); the frame of the room and its x-axis; all 25 fitted numbers (appendix F); the laptop.
- **Outside proof of the freeze** (`runs/freeze_on_github.txt`): the log of GitHub's automatic checks shows when each tag arrived there. Three of the four held-out runs started after that. The second synthetic one started 39 minutes before; for it there is only the local history.
- **Unchanged:** method, settings, tests. Nothing was run on held-out rooms; their saved answers were read once more.

## D52. A second real dataset after all: recordings of a robot (2026-12-31, rules written before any system has seen it)
- **Why again:** D8 and D20 had dropped ObChange for three reasons: 11 to 13 GB of disk for two rooms, labels that sit on reconstructed table tops and not on images, and no look-alikes. The first two no longer hold.
  - The recordings can be read as a stream and thinned while they arrive. One then needs about 40 MB of disk instead of 1.1 to 2.3 GB. The traffic stays.
  - The labels do fit the images. In the first 20 frames of one kitchen recording the measured depth lies 0 and 1 mm (median) from the labelled surface of the two objects in view. Later frames are not checked yet.
- **What it can show:** another camera, carried by a robot, with a real clock; small things (cans, boxes, cups, balls) that somebody carried from one piece of furniture to another between visits. Its licence (CC BY 4.0) allows showing pictures, so a reviewer could replay a *real* clip, which 3RScan forbids.
- **What it cannot show:** look-alikes. A name that appears twice in a recording is one object, seen in two reconstructions. And with two rooms there are no intervals over rooms.
- **Rules:**
  1. Kitchen and living area, recordings `scene2` to `scene6`: five visits each. `scene1` has no labels. The conversion is built on the kitchen. The living area is opened only when the conversion is committed.
  2. Nothing is fitted, tuned or chosen on this data. Weights, curves, thresholds and all settings stay as frozen, for all six systems.
  3. There are two frozen sets, and both are run. The **main one is the synthetic set**, because there too things are carried around between visits and the frames are a video with a clock. With it, ours is not told that nothing moves during a visit, so all systems know the same. The 3RScan set (furniture, still pictures, ours is told) comes second. This is written down now, because choosing afterwards would be tuning.
  4. Expected: with the 3RScan set our method will hardly ever link a thing that was carried more than about 2 m. There, distance counts far more against a move (weight -4.08 instead of -0.85).
     And with both sets a place on a table will rarely be found *seen empty* once a small thing is gone. The rule asks that more than 80% of the depth readings lie 10 cm or more behind the old surface. For a can of 12 cm, seen from 30 degrees above, the table top is that far behind only 58% of it. The rule was made for bins and furniture; it stays as it is.
  5. Three frames per second, as in the synthetic rooms. Boxes come from the labelled surface points that the depth picture confirms, with the usual misses (10%) and loose edges (5%), and new box names in every frame.
  6. 40 questions per type and room from the same generator. Whether something without a label in a visit was absent is decided from the dataset's own description, before the first run. If it does not say, the state is "not recorded", as in 3RScan.
  7. One run. Reported whatever comes out, room by room, as counts. Never pooled with the other rooms and never called held-out.
- **Added while the conversion was built on the kitchen, still before any system has seen this data and before the living area was opened:**
  8. *Fetching.* Nobody needs the whole files. `robot/fetch.py` enters the compressed recordings in the middle and takes only the blocks with the wanted moments: about 1 MB per moment instead of 1.1 to 2.3 GB per recording. Bytes that are not certain are never used (`robot/midstream.py` says how it knows). Limit: 5 GB of traffic in all.
  9. *Camera pose.* The robot's own: wheels, joints and localisation, as recorded, interpolated to the moment of the depth picture. If a whole moment is left out and filled in from its neighbours, the camera is off by 0.8 mm (median) and by 11 mm at most. The pose is **not corrected** for the systems, although it drifts against the authors' reconstruction: a point 1 m ahead of the camera is off by 1.1 cm (median) and by 6 cm at most. In the living area the way is longer, and the drift grows along it: 2.8 cm (median), 20 cm at most, at the end of the last visit (`runs/robot_facts/rooms.txt`).
  10. *Boxes.* That drift would put a box 11 pixels (median) and at most 38 pixels beside its object. So for the boxes alone, the labelled surface is first laid onto each depth picture. On real pictures this takes a known error of 9 mm down to 0.3 mm.
  11. *Positions* are judged in the frame of the dataset, with the usual tolerance (5 cm around the object's box). The robot's drift counts against every system alike.
  12. *Absent.* The authors write that every object of their set is labelled in all recordings, and they count one that is labelled in only one of two recordings as new or removed. So an object without a label was not on the furniture: absent. In the kitchen, all five visits show the same counter, to within 4 cm on every side.
  13. A box needs 400 visible pixels and 30% of the object unhidden, as in the synthetic rooms. An object found within 5 cm of its old place has not moved. The lens bends the picture by 2.3 pixels at most, which is ignored.
  14. *The clip.* `robot/show.py` asks one question after every picture: where was this thing last seen? The thing is the one with the most different places in the kitchen, by the labels: the mug, five places in five visits. It was chosen before any run, and the clip is shown whatever the answers are.
  15. *What goes into the repository.* The licence (CC BY 4.0) allows copies with credit, so pictures, a video and a small clip for replaying are committed. The replay clip holds few pictures at half the size. It is made after the run and shows that answers can be repeated; its numbers are not results.
  16. *A run without label boxes.* In every run above the boxes come from labels. So the same questions are asked once more with the boxes of a detector: OWLv2 with the words and limits of D43, unchanged, on every picture of both rooms. The pictures are upright and are not turned. As in the assignment, the box a question asks about is given. The scoring is that of D43: a detector box shows an object if it overlaps the true box by half, and what the frames can settle is worked out again for what was boxed. Only the main frozen set, one run, reported whatever comes out. Expected: worse. A can has no word in the list, and boxes inside boxes (a mug in a sink) are common on a kitchen counter.
  17. *A second clip* follows the rule of the first one in the living area: the chips can, five places in five visits. When the names of the cups had been corrected (rule 21), the yellow cup had five places too. The can had been chosen before and stays; the picture with all answers about the cup is shown beside it. Both were fixed before any run.
  18. *Labels: when is a place seen empty?* Found by checking ten kitchen questions by eye, before any system had answered one. The labels of the other rooms call an old place empty if the depth lies 10 cm behind the old surface. That was made for bins and furniture. When a mug is gone, the counter is only a few centimetres behind its place. So the label would say "nobody can know", although every picture shows the empty place: of 3,817 cases in the kitchen in which the empty place of a thing was in view, the old rule notices 62 (`runs/robot_facts/empty.txt`).
      - For the labels of this data, and only for them, the question is what a viewer can see: the place is in the picture, nothing lies more than 5 cm in front of it, and the thing is not there. As before, two such pictures are needed.
      - Of the kitchen's 120 questions, 27 instead of 51 then count as "cannot be settled". The first ten of the 37 changed labels were checked by eye: all ten are what a person would say. So are five that stay ambiguous. They are the assignment's own example: a thing is found elsewhere, and its old place has not been looked at again yet.
      - The questions, all other label rules, whether an answer is right, and what the method itself calls empty do not change. The old labels are kept beside the new ones.
      - A first form of this rule (2 cm instead of 10) was written down an hour earlier and replaced before any run. It needed a very exact camera, and it could not see that a place was taken by another thing.
  19. *The first visit to the living area forced one change in the conversion.* The authors reconstructed every piece of furniture on its own, and there the pieces do not agree with each other to the millimetre. Laying all surfaces onto a depth picture together left boxes up to 24 pixels beside their things. Now all are laid together first and then each piece on its own; an object that two reconstructions show belongs to the one that shows more of it. Every piece then fits to 2 to 4 mm. The kitchen was converted again in the same way.
  20. *What is counted*, room by room and for every system (`robot/table.py`, fixed before the run): best guesses that are right, in all, by type of question, and by what happened to the things asked about (moved, gone, new, none of these); the share right at 80% coverage, the main number of all other tests; how many are answered and how many of these are right; and how often "unknown" was the right response and how often a needless one. Written beside it, as after the held-out tests: where two systems disagree, the surest mistakes, and what really stood at the place an answer names (`disagreements.txt`, `failures.txt`, `places.txt`).
  21. *One cup, two names.* Found by looking at trial questions about the living area, before any system had answered one. Two of its visits call the four stacking cups a, b, c, d, the others h, i, j. Taken literally, the green cup of visit 1 and the green cup of visit 3 would be two things.
      - The published widths of the ten cups of this object set go from 55 to 100 mm in steps of 5, so no two are of one size ([1502.03143](https://arxiv.org/abs/1502.03143), read; it gives the sizes in rising order and no letters, so a = 55 and j = 100 is my reading). In the pictures the four called a to d are 14 to 43 mm wider than that, and about as wide as g, h, i, j should be. Colours and marks are the same too (`runs/robot_facts/cups.txt` and `cups.jpg`, by `robot/cups.py`).
      - So a, b, c, d are read as g, h, i, j. This is my correction, not the authors'. Without it "same" would count as wrong for one and the same cup.
  22. *What the last checks showed*, when all ten recordings were converted and before any run. Nobody is in the pictures of either room. All names belong to the same things in all visits. Of 375 pairs of a place and a visit, 371 were looked at with nothing in front, so "no label" can be read as "not there". Of the living area's questions, 30 of 120 count as "cannot be settled"; rule 18 changed 40 labels. Twelve of these were checked by eye: all twelve are what a person would say.
      - The fifth visit to the living area came 42 hours after the first four. No system uses the length of a gap, only the order of the pictures and the visits.
      - One label is wrong in the data set: the mug of that visit is marked 3.4 cm beside the real one (median of 17 pictures, 2 to 7 cm; 0.4 to 1.2 cm in the other visits), so its boxes in 20 pictures lie partly beside it. It stays as it is. Every other thing, laid onto the pictures with its near surroundings alone, moves by less than 2 cm (median).
- **After the run** (everything above was written before it):
  23. *What came out*, main set, best guesses that are right of 120 questions per room (`runs/robot_synthetic_set/counts.md`):

      | | Kitchen | Living area |
      |---|---|---|
      | Ours | 76 | 72 |
      | Ours, one explanation | 75 | 68 |
      | HiPer-style | 76 | 77 |
      | ConceptGraphs-style | 73 | 62 |
      | Last sighting | 84 | 60 |

      - On these recordings the submitted method is not better than the simple ones. Nobody is best in both rooms. With the 3RScan set ours gets 74 and 70.
      - It is also too sure of itself. It answers 80 and 83 of 120 questions, and 75% and 80% of these answers are right; the threshold was meant for 90%. HiPer-style answers 61 and 60, and 90% and 93% are right.
  24. *Why* (`robot/cues.py`, `runs/robot_facts/cues.txt`; reads the truth). Of the places found in a later visit, 77% belong to a thing that has moved. In the rooms the method learned from it is 31% (synthetic) and 13% (3RScan). So the distance between two places says nothing here (AUC 0.52; on 3RScan it is the best single cue, 0.86), and colour says most (0.86). The frozen score lets distance count about as much as colour, and so it separates things worse (0.80) than colour alone. Of the 48 moved places it links 9 to the right thing and 29 to another one.
  25. *Is it the method, or what it had learned?* (`robot/refit.py`, `runs/robot_refit/counts.md`). Each room was answered again with what the **other** robot room teaches: the 25 weights of ours by the same fit as always, and for the two rivals the best of both grids of D26. Calibration and thresholds stay frozen.

      | Best guess right, of 120 | Kitchen | Living area |
      |---|---|---|
      | Ours | 87 | 80 |
      | HiPer-style | 78 | 69 |
      | ConceptGraphs-style | 71 | 64 |
      | Last sighting (nothing to learn) | 84 | 60 |

      - So the way the method works holds here; its weights do not carry over from rooms where most things stay to rooms where most things are carried around. In the new weights colour counts one and a half to two times as much and distance hardly at all.
      - This explains the result and is **not** a test result: it was made because the run went badly, it reads the truth of the other room, both rooms come from one robot and share some things (a mug, a bowl, a pitcher), and two rooms allow no intervals.
      - The submitted method, its weights and all earlier results stay as they are.
  26. *The same seen from one match at a time* (`robot/matching.py`, `runs/robot_facts/matching.txt`). Of the things found again, 20 in the kitchen and 29 in the living area, the earlier place with the highest score is one of the same thing in 7 and 10 cases as submitted, in 13 and 17 by colour alone, in 4 and 3 by nearness alone, and in 16 and 20 with the weights from the other room. The picture beside it, `showcase/robot_space.jpg`, shows the colour part of the matching space with the real things.
      - *And with a detector's boxes* (rule 16, `runs/robot_detector/counts.md`, one run). Best guesses right of 120, kitchen and living area: ours 72 and 52, HiPer-style 69 and 60, ConceptGraphs-style 57 and 45, last sighting 72 and 55. As expected everything gets worse, and ours most in the living area. It still answers 92 and 82 questions, and only 66 and 50 of these answers are right. The detector finds 87% and 83% of the labelled things in view; 36% and 49% of its boxes lie inside another one.
  27. *Would a learned look do better?* Written before it is computed. The method compares looks by colour, and D47 found that learned features (DINOv2-small) do not improve its answers on 3RScan, where most things stay and many look alike. Here things are carried around and no two are alike, so looks should count for more. The same features, computed in the same way for every box of both rooms, are added to the count of rule 26 as one more line: the best earlier match by the learned look alone. Expected: more right than by colour. No answers are made with them, and the submitted method does not change.
      - *Result:* 19 of 20 in the kitchen and 24 of 29 in the living area, against 13 and 17 by colour and 7 and 10 by the submitted score. So on data like this a learned look alone finds the right thing far more often than the submitted method does. That was not visible on 3RScan.
  28. *And inside the methods?* Also written before it is computed. The check of rule 25 once more (each room with weights or settings from the other one), with the learned look added in the way of D47: for ours, with one explanation and with 100, one more input in the three models beside colour and size; for the two maps the vector takes the place of the colours. The baselines stay. Settings of the maps: both grids of rule 25. Expected: all four gain clearly, and the HiPer-style map, which was built for such features, comes close to ours or passes it. Reported whatever comes out, as an exploration after the test on two rooms that are no longer new.
      - *Result* (`PSM_LOOKS=1 python robot/refit.py …`, `runs/robot_refit_looks/counts.md`; computed twice, equal). Best guesses right of 120:

      | | Kitchen, without | with a learned look | Living area, without | with a learned look |
      |---|---|---|---|---|
      | Ours | 87 | 94 | 80 | 84 |
      | Ours, one explanation | 88 | 92 | 78 | 84 |
      | HiPer-style | 78 | 94 | 69 | 78 |
      | ConceptGraphs-style | 71 | 72 | 64 | 59 |

      - The expectation was right for three of four. The HiPer-style map gains most and is level with ours in the kitchen, six behind in the living area. The ConceptGraphs-style map does not gain.
      - Of the answers ours gives, 87 of 91 and 80 of 87 are then right, so about the 90% that were intended, with the frozen threshold. Where nothing settles the question it says "unknown" in 23 of 27 and 27 of 30 cases.
      - So "no learned features", decided on 3RScan (D47), was right for rooms where most things stay and is wrong for rooms where most things are carried around and look different. The submitted method stays as it is: it is frozen, and this check used the truth of the other robot room. A next version should have a learned look as one more input.

## D53. The report in 15 pages, told in the order of the work (2026-12-31)
- **Why:** the report had grown to 29 pages. It named weak points on nearly every page, jumped between method and results, and many tables did not explain themselves.
- **Order now:** problem; published work and the three rules that follow from it; data and protocol; method; first version, repair, final version; final test; beyond the test (worse input, learned features, a detector, a robot); single decisions; bonus; cost and checks; limits and next steps. Every section ends with the question that the next one answers.
- **Where limits stand:** in one table at the end (limit, what was measured, next step) and in the four failures that the assignment asks for. A result that changes what a claim means stands once, beside the claim: no system was best in both robot rooms; the drop with a real detector; fewer correct "unknown" than the first version; 85.2% right instead of 90% on synthetic rooms; the lead without the knowledge that a visit is still; labels checked by an AI model; one tag 39 minutes late.
- **Left out of the PDF, kept in this file and in `runs/`:** the error in the development tables (D48); one threshold per type (D49); that weighing 100 explanations does not find the right earlier place more often than the best single pair (D51); robot results by case and with the 3RScan set (D52); outdated answers compared with the first version; the table of disputed labels; the long tables of the appendices. The statements on the use of AI are all kept.
- **New comparison, made after the test from the committed answers:** questions for which no look-alike had been seen (`python report/extra.py without RUN_DIR`). Nothing was run on the rooms again. Real, 342 questions, at 80% coverage: ours 72.6%, HiPer-style 64.9%, ConceptGraphs-style 57.2%, last sighting 43.9%. Synthetic, 315: 97.6, 90.1, 77.8, 71.0%.
- **Said too much in the draft, corrected before the commit:** "the lead does not depend on the 80% mark" (on synthetic rooms the HiPer-style map is level near 60%); "removed objects are the hardest case for every system" (not for the ConceptGraphs-style map); "holds up over time" (54% after two visits on synthetic rooms); fewer correct "unknown" "because it answers more" (that is only a part of it, D49); "seen empty was right every time" (0 of 4, but 4 of 27 on real rooms before); a table of "the 25 weights" that held 21. `tests/test_report.py` now compares the titles of the result figures with the saved results.
- **The README in the same way:** results first, then how it works, then the limits with their next steps in one section. Every fact of the old version is still in it.
- **The build stops** if a page overflows, if there are more than 15 pages, or if a number is no longer in its saved output.
- **Unchanged:** method, settings, all saved results. The 29-page version is in the history (commit 295d2b0).

## D54. A paper in the form of an IEEE conference paper, and the report in a new look (2026-12-31)
- **Why:** the user asked for a research paper of at most ten pages, and for a report that looks better, with the old one kept.
- **The paper:** `ieee_paper/paper.tex` (class IEEEtran), 10 pages, 18 figures, 3 tables, one algorithm, 23 sources. `ieee_paper/make.py` writes every measured number, two tables and all drawings from the saved outputs and stops if a number is no longer there. It has not been submitted to or reviewed by anyone. The acknowledgment says in the same words as the report how AI was used.
- **The report:** 15 pages, same order, same results; all drawings are new, and the formulas stand in one table. The version before is in the history (commit a9f4067).
- **Counted after the test, from answers that were already committed. Nothing was run on the held-out rooms again:**
  - *The lead by type of question* (`python report/extra.py types RUN_DIR`, `runs/heldout_v3_*_extra/types.txt`), ours minus the HiPer-style map at 80% coverage. Real: same object 6.0 (2.1 to 8.4), left or right 4.7 (0.0 to 8.4), last seen 9.4 (3.1 to 14.4). Synthetic: 7.1 (3.5 to 12.2), 2.0 (-3.1 to 6.6), 2.0 (-5.1 to 9.8).
  - *Three questions with the answers of four systems*, chosen by a rule (`chosen` in `report/cases.py`, `runs/v3_facts/cases.json`): the only one that ours answers rightly and both maps wrongly; of those that nobody can settle, the one where the HiPer-style map is surest of a wrong answer; and our own surest mistake.
  - *Look-alike pairs with one explanation only* (`report/pair_mistakes.py`, `runs/v3_facts/pair_mistakes.txt`). At least one of the two linked wrongly after a new visit: real final test 6.4% instead of 1.4% (5.0 points more, -1.8 to 8.2), synthetic development rooms 29.6% instead of 11.3% (18.3 points more, 11.7 to 24.2). So this is where several explanations pay off most. All systems are compared at one share of linked pairs, the largest that every one of them reaches. The fifth system reaches only 79% on the synthetic rooms, so the synthetic rows are now at 79% instead of 80%: ours 11.3% (was 11.6%), HiPer-style 14.6% (was 14.9%). The real rows did not change.
- **Said too much in the drafts, corrected before the commit:**
  - "First where things looked alike": on synthetic rooms the ConceptGraphs-style map is ahead there by 0.6 points (74.4% against 73.8%), and on new objects by 4.8 (89.2% against 84.4%). The report of this morning named only the removed objects, which was right for "both tests" but left these two out. Now all three are named, and the marks of the leading system are drawn on top.
  - "Ahead however long ago the object was seen" holds against the rivals. Our own variant with one explanation is ahead within a visit on real rooms (92.1% against 91.8%) and after two or more visits on synthetic ones (59.0% against 53.9%, 214 questions of which 32% can be settled).
  - "All others link at least 23.5% of the look-alikes wrongly" is true for the rivals, not for that variant (6.4%).
  - "First in both rooms of the robot" with the weights of the other room: ahead of the three rivals in both, but that variant has 88 right in the kitchen, ours 87.
- **Replaced:** `report/charts.py` and `report/drawings.py` by `graphs.py`, `sketches.py`, `plates.py`, `scene.py`, `letters.py`, `formulas.py` and `shown.py`. The paper uses the same drawings.
- **Found and repaired:** `report/film.py` had not run since commit a9f4067, because it called a drawing that had changed. The film is rendered again with the new drawings and names the paper at its end.
- **Tests:** `tests/test_paper.py` (form, numbers, drawings, and every statement that is made in words), `tests/test_drawings.py` (no words on other words, none outside the picture), `tests/test_report.py` (which cases a map leads, for each test).
- **Unchanged:** method, settings, all saved answers.

## D55. The README in the order of the criteria, one look for clips and pages, and a last audit (2027-01-02)
- **Why:** the repository was read once more as a reviewer would read it, with a fresh copy on this computer and one from GitHub. Everything ran. But the README told the work in the order in which it was done, its clips were MP4 files, which GitHub does not play, and the pages looked plain.
- **README:** in the order of the criteria, each with its evidence and its command. `report/readme.py` writes its 14 tables and the words of its banner from the saved outputs, and `tests/test_readme.py` compares them, follows every link of every page, and checks that the commands named there run on GitHub as well.
- **One look** (`robot/look.py`, `report/viewer.html`, `report/ask.css`) for the clips, the pictures, the film, the replays and the page to ask on. New: `showcase/index.html`, a page with all of them that needs no network; three replays to step through instead of one; the film and the overturned match as WebP, which GitHub plays.
- **The page to ask on** is `python report/ask.py`. It lays the new look and six example questions over the page of `psm serve`, which stays as it was, because `src/` is frozen. Server and answers are the same (`tests/test_ask.py`).
- **No new result.** The clips show the same answers, and the counts in `runs/robot_facts/clips.txt` did not change.
- **The final tests were made again from nothing** (`report/again.py`, `runs/made_again.txt`), to check that they can be reproduced: 16 synthetic and 20 real rooms, where pictures, questions, the answers of all six systems and the tables came out equal, file for file, and the 240 questions in the robot's two rooms, where all answers came out equal. Nothing was chosen or changed after it.
- **Found and corrected:**
  - The list of requirements said that the automatic checks search the whole history for files that may not be shared. It had been done by hand only. Now it is a test (`tests/test_repository.py`).
  - Failure 4 was explained with a confidence below the threshold. It is above it (0.67 against 0.65). The answer was held back because the calibration took the guess for more likely wrong than right, and such a guess is never given (`decide` in `src/psm/calibrate.py`).
  - The same list said that every `run.json` names 0 MB of GPU memory. Those without a measured cost name nothing; no GPU was used for any run.
- **The report read once more, every sentence with a number against its saved file. Four were true only in part:**
  - Reversing a judgement call behind the labels moves the correct "unknown" by "at most 3 points": true for the real development rooms only. In the final test it is up to 8.2 points on real rooms (65.8% to 57.6%) and 21.2 on synthetic ones (62.4% to 41.2%, `runs/heldout_v3_*/labels.txt`). Report and paper give these numbers now.
  - "The 90% rule lets the required baselines answer almost nothing": in the real rooms (0.1% and 0.8%). In the synthetic ones they answer 36.4% and 14.9%.
  - "Ahead of its rivals however long ago" left out our own variant with one explanation, which is ahead in two of the seven groups (D54). The caption names them now, and `tests/test_report.py` counts them.
  - As the next step for weak looks the report named only a learned look, although two pages before it calls knowing the kind of a thing the most promising input. Both are named now.
- **One more sentence was wrong, in several places:** an explanation was said to cover "the whole room" (README, paper, a caption and a drawing of the report, film, gallery). It covers the places that matter for the question: those asked about, what could be the same, and what else those could be (`HOPS` in `src/psm/memory/identity.py`). To weigh all objects of the room at once had been tried in phase 3 and was worse (dead ends, below). All say so now.
- **Then every sentence with a word like "every", "never", "only" or "all"** in the README, the report, the paper, the film and the gallery, read with the code and the saved answers beside it. About twenty said too much. The ones that matter:
  - *Thresholds.* "90% of the given answers are right on development rooms" does not hold for two systems: in real rooms the ConceptGraphs-style map and latest view reach it at no threshold, and got the protocol's second rule (most right answers after taking off twice the wrong ones). It stood in D27 only, although the protocol asks for it to be reported. Report, paper and README say it now.
  - *A place seen empty* was said to be "no longer given as its location". For "left or right now?" that is so: no saved run has such an answer, and with the frozen curves such a place reaches at most 0.50 (real) and 0.18 (synthetic), below the thresholds of 0.77 and 0.65. For "last seen" it is still the right answer and is given with this state, in 14 synthetic questions of the final test.
  - *The state of a place* comes with answers about places. "Same object?" has none.
  - *The alternative with one explanation* "never takes it back": wrong. It keeps the single best one at every step, but builds it again for every question as well. In the clip of the overturned match it takes its "same" back as well, three pictures after ours has said "different"; from then on it answers "unknown", with "different" as its best guess.
  - *"Twice as many answers as the next best map"* names the HiPer-style map now, because the ConceptGraphs-style one answers nearly as many (52.9%), with only 76.2% of them right.
  - *The cost of a new object* counts only after the first visit, and one curve per type of question is shifted by the reason; there is no curve for each reason.
  - *"All rooms have things moved, added or removed"*: all three kinds of rooms do. In three of the 52 real rooms nothing moved by more than 14 cm.
  - *"Object maps always answer"* (paper): most do, a few can decline (`docs/SURVEY.md`).
- **Then every comparison** ("first", "most", "ahead") was held against all six systems, our own variant with one explanation included. Most hold. Three did not say enough:
  - *By case* the variant was left out. It is ahead of ours on new objects in real rooms (89.4% against 87.3%, 59 questions) and on removed ones in both tests (41.1% against 40.7%, 57.8% against 56.5%). New table for all six systems, from the committed answers: `python report/extra.py cases RUN_DIR`, `runs/heldout_v3_*_extra/cases_every_system.txt`. README, report and paper say it, and the README's tables by case and of the robot's rooms have a place for the variant.
  - *"PSM stays first with a detector's boxes"* is true against both maps and last sighting. The variant is level there: 64.9% against 64.2% at 80% coverage, and 70.8% against 71.7% with one box per thing. Over all shares of answers it even errs less (AURC 0.253 against 0.286; 0.013 to 0.054 less). So keeping several explanations brings nothing with such boxes (`runs/v3_facts/detector_compare.txt`).
  - *"The compared systems link at least 23.5% of the pairs wrongly"* (paper) means last sighting and both maps, and now says so; the variant has 6.4%.
- **17 further tables of both final tests** (intervals, cases, types of question, time gaps, places, label rules and others) were worked out again from the saved answers, and came out equal.
- Added to README and report: by the rule for "last seen" that was used before D19, ours is first in the final test as well (77.9% and 79.3%). Added to the limits in the README: how much the label rules matter, and that no person has checked these labels.
- **Unchanged:** method, settings, all saved answers.

## Dead ends and bugs worth remembering (Phase 3)
- Merging overlapping pieces by a fixed rule: only about 7 in 10 such merges were right in a trial. It became a weighed possibility instead.
- Considering all objects in the room at once: the 30 explanations were spent on irrelevant objects and real doubt disappeared. Only possible partners of the asked objects count now. With the later rule D25 in place the difference is smaller (`HOPS` in the sweeps).
- Colour for recognising moved objects on real rooms: close to useless in a trial (AUC about 0.65).

## Dead ends and bugs worth remembering (Phase 2)
- A guess that sounded right was wrong: see D18. The sweep was run because the rule had been written first.
- The "seen empty" check first took three minutes for 12 rooms because it tested one object at a time. Testing all at once gives identical results.

## Dead ends and bugs worth remembering (Phase 1)
- An object that moved during a visit was put back at its old place in the next visit. Found by tracing every label marked "assumption broken" to the true history.
- The first renderer tested every pixel against every object and was too slow; it now limits each object to the pixels it can cover.
