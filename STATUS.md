# Status

Last updated: 2027-01-02. **Submitted method: the second version, tag `freeze-v3`.** Its code, settings and weights have not changed since its test: `git diff freeze-v3 -- src configs scripts splits uv.lock` is empty. The first version is kept at the tag `freeze-v2`; a third one was tried and not used (branch `v4`). Older forms of this page are in its history.

## Where the assignment stands
| Part of the assignment | State | Where |
|---|---|---|
| 1. Survey and reproduction | done: Table 2 of Living Scenes reproduced exactly, and one assumption measured that breaks when things move out of sight | report section 2, `docs/SURVEY.md`, `repro/living_scenes/` |
| 2. Room visits and test cases | done: 3RScan, synthetic rooms, and recordings of a robot; rooms for the final test set aside first | report section 3, `splits/`, `docs/EVAL_PROTOCOL.md` |
| 3. System | done: three types of question, each answer with confidence and frames, and for places also their state, or "unknown" | report section 4, `src/psm/` |
| 4. Testing | done: both baselines and two stronger maps, accuracy with coverage, 80% coverage, causality, disagreements, four failures | report sections 6 to 8, `runs/heldout_v3_*` |
| 5. Repository | done: pinned packages, replay, scoring, records, splits, small replay on a laptop CPU | `README.md`, `.github/workflows/ci.yml` |
| Bonus 1 and 2 | done: exchanged look-alikes after short and long gaps; a replay in which new evidence overturns a match | report section 9 |

Row by row, with a test and a file for each: `docs/REQUIREMENTS.md`.

## Results of the submitted version, held-out rooms, run once
| Rooms | Ours, right at 80% coverage | HiPer-style map | ConceptGraphs-style map | Last sighting | Evidence |
|---|---|---|---|---|---|
| 20 real, 1,200 questions | 81.1% | 77.7% | 68.1% | 53.0% | `runs/heldout_v3_3rscan/`, D45 |
| 16 synthetic, 960 questions | 81.8% | 74.9% | 75.4% | 65.9% | `runs/heldout_v3_synthetic/`, D44 |

At its own threshold: 54.8% of the real questions answered, 89.2% of the answers right (90% intended); synthetic 72.4% and 85.2%. Without knowing that a visit is still, the lead over the HiPer-style map on real rooms is 3.1 points (1.0 to 5.6).

## Done since that test
| What | Result | Evidence |
|---|---|---|
| Boxes from a real detector, development rooms | ours falls from 82.1% to 64.2%, lead no longer clear | `runs/v3_facts/detector_*.txt`, D43 |
| Third version, two goals written down first | one reached, one not, so not submitted and no test rooms used | `runs/v4_facts/`, D46 |
| Learned features (DINOv2) for ours and both maps, development rooms | nobody gains measurably; ours stays 6.9 points (2.3 to 10.1) ahead of the HiPer-style map | `runs/v3_facts/features.txt`, D47 |
| Error found in the development tables, repaired | three of 28 rooms had not been left out of the weights. All these tables made again; accuracy at 80% coverage changes by 0.1 to 0.2 points. Held-out tests not affected | `tests/test_left_out.py`, `runs/v3_clean_facts/`, D48 |
| One threshold per question type, measured | repairs the main weakness only in part | `runs/v3_clean_facts/per_type.txt`, D49 |
| What several explanations are worth on look-alikes | with only the best one, 29.6% of the synthetic development pairs are linked wrongly instead of 11.3% (18.3 points, 11.7 to 24.2); in real held-out rooms 6.4% instead of 1.4%, not certain | `runs/v3_facts/pair_mistakes.txt`, D54 |
| A second kind of real data: recordings of a robot | kitchen and living area of ObChange (CC BY 4.0), 2,269 pictures, 240 questions, run once with everything frozen. **Ours is not better there than the simple methods:** 76 and 72 of 120 best guesses right; last sighting 84 and 60, HiPer-style map 76 and 77. Cause measured: 77% of what is found again had been moved, so nearness misleads. With weights from the other robot room: 87 and 80 (an explanation, no test) | `runs/robot_*`, D52, report section 7 |
| The same recordings with the boxes of a real detector, run once | everything gets worse: ours 72 and 52, HiPer-style map 69 and 60, last sighting 72 and 55; only 66 of 92 and 50 of 82 of our answers are right | `runs/robot_detector/`, D52, report section 7 |
| A learned look in the robot's rooms, after the test | there it helps a lot, unlike on 3RScan: with DINOv2 as one more input and weights from the other room ours gets 94 and 84, the HiPer-style map 94 and 78. Not in the submitted method, which is frozen | `runs/robot_refit_looks/`, `runs/robot_facts/matching.txt`, D52 rules 27 and 28 |
| Report in 15 pages; the same work as a paper in 10 | every measured number is looked up in the saved outputs while they are built. The paper has not been submitted or reviewed | `report/report.pdf`, `ieee_paper/paper.pdf`, D53, D54 |
| Film, clips, pictures, replays and the page to ask on, in one design | nothing computed anew: the same answers, drawn again | `showcase/`, `report/ask.py`, D55 |
| Both final tests made again from nothing, on 2 January 2027 | equal in every picture, question, answer and table: 960 synthetic questions in two minutes, 1,200 real ones in 19. The answers to the robot's 240 questions came out equal as well | `runs/made_again.txt`, `report/again.py`, D55 |
| README for the reviewer | in the order of the criteria, each with its evidence and its command; tables written from the saved outputs | `README.md`, `report/readme.py`, `tests/test_readme.py`, D55 |

## Checks on 2 January 2027
| Check | Result |
|---|---|
| All 343 tests in the project folder, where the rooms of 3RScan are present | all passed |
| The same in a new clone from git, without 3RScan, with the commands of the automatic check on GitHub | 334 passed, 9 skipped because they need rooms that are not there; style, format and types without a finding; every replay equal to the saved answers |
| In an earlier fresh copy of the same day, the README's commands for a laptop (`uv` was installed already), the page to ask on and the HTTP lines | each gives what the README says; the six commands for a laptop take 58 seconds together, and about two minutes in the new clone, when the memory was full of other programs |
| In that copy, the synthetic final test and the synthetic development rooms, made again from nothing | every answer and both tables equal the saved ones; about two minutes each |
| In the project folder, both final tests and the one on the robot's recordings, made again | every answer equal (`runs/made_again.txt`) |
| The report, built again in that copy | 15 pages with the same text |
| 17 further tables of both final tests (intervals, cases, types of question, time gaps, places, label rules and others), worked out again from the saved answers | all equal |
| Every sentence with a number in the report, read against the saved file it comes from | four were true only in part and are now exact (D55) |
| Every sentence with "every", "never", "only" or "all", and every comparison ("first", "most", "ahead"), in README, report, paper, film and gallery, read against code and saved answers | about twenty said too much, and three comparisons had left out our own variant with one explanation; all are exact now (D55) |
| Method, settings and splits against the tag `freeze-v3` | no difference |
| The whole history in git | no data of 3RScan, no weights, no secret, no assignment PDF (`tests/test_repository.py`) |

## Corrected
- **Development tables:** see above (D48).
- "At an equal number of answers the two versions say *unknown* equally well" was wrong for real rooms. The second declines fewer of the unanswerable questions there (-9.2 points, -15.1 to -2.3) (D38, D49).
- Calibration was reported to help on real rooms. In the second version, with the corrected tables, that is not certain any more (+3.6 points, -0.9 to 6.4).
- Several explanations: 4.7 points without calibration, 0.9 with it in the first version (not certain), 3.6 in the second (certain) (D28, D48).
- One label rule used places that no picture had shown; corrected before any held-out room was opened (D35).
- The list of requirements named a search of the whole history for files that may not be shared. It had been done by hand, but not by the automatic checks. Now it is a test (`tests/test_repository.py`, D55).
- The report gave the effect of the label rules only for real development rooms (at most 3 points of correct "unknown"). In the final test it is up to 8 points on real rooms and 21 on synthetic ones. It also said that the required baselines answer almost nothing, which is true in the real rooms only (D55).
- README, paper and film said that an explanation covers the whole room. It covers the places that matter for the question (D55).
- In real rooms two systems, the ConceptGraphs-style map and latest view, reach 90% right answers at no threshold and got the second rule of the protocol. This stood in the log of decisions only. Report, paper and README say it now (D55).
- A place seen empty was said to be "no longer given". It is never used for "left or right now?", but it stays the right answer to "last seen", with this state (D55).
- About twenty sentences said "every", "never" or "all" where it was not quite so, and are exact now. No number of a result changed (D55).
- Several explanations do not pay everywhere. Our variant with one explanation is ahead of ours on new objects in real rooms (89.4% against 87.3%) and on removed ones in both tests, and level with a detector's boxes (64.9% against 64.2%). The tables by case had left it out; README, report and paper say it now (D55).

## Open problems
- **Not ready for a real detector.** It takes a thing and its part, boxed in one frame, for two things.
- **"Left or right" is answered too boldly:** 72.4% right on synthetic held-out rooms; 30 of the 43 wrong answers rest on a place that was out of date.
- It declines fewer of the questions that nobody can settle than the first version did, on real rooms.
- Removed objects: 40.7% at 80% coverage on real rooms, not better than the HiPer-style map (44.8%). On synthetic rooms the ConceptGraphs-style map is ahead there (68.5% against 56.5%) and on new objects (89.2% against 84.4%).
- 34.4% of the answerable real questions stay without an answer.
- No person has checked the labels.
- **The learned weights do not suit rooms where most things are carried around, and a learned look is missing there** (D52). Real evidence comes from two data sets; the second has only two rooms and no look-alikes.

Each repair would be another version and needs rooms that no version has seen.

## Left to do by hand
Invite the reviewers on GitHub, and submit the link with the PDF.

## Next step for the method
A version with a learned look and weights that follow the room, the two things that failed on the robot recordings. It could be tested once on the three rooms of that data set whose pictures nobody has opened (office, big room, small room; the big room also has things that exist twice).
