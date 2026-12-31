# Status

Last updated: 2026-12-31. **Submitted method: the second version, tag `freeze-v3`.** Nothing in it has changed since its test. The first version is kept at the tag `freeze-v2`; a third one was tried and not used (branch `v4`). Older status tables are in the history of this file.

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
| **Error found in the development tables, repaired** | three of 28 rooms had not been left out of the weights. All these tables made again; accuracy at 80% coverage changes by 0.1 to 0.2 points. Held-out tests not affected | `tests/test_left_out.py`, `runs/v3_clean_facts/`, D48 |
| One threshold per question type, measured | repairs the main weakness only in part | `runs/v3_clean_facts/per_type.txt`, D49 |
| **Report in 15 pages, told in the order of the work, in a new look** (31 December) | 34 figures, all drawn anew, and 16 tables that explain themselves; the formulas in one table; limits in one table at the end; the titles of the result figures are checked against the saved results. Older versions are in the history: 15 pages (commit a9f4067), 29 pages (295d2b0) | `report/report.pdf`, `python report/build.py`, D53, D54 |
| **The same work as a paper** (31 December, night) | the form of an IEEE conference paper, 10 pages, 18 figures, 3 tables, formulas and algorithm, 23 sources. Every measured number comes from the saved outputs. Not submitted or reviewed | `ieee_paper/paper.pdf`, `python ieee_paper/make.py`, `tests/test_paper.py`, D54 |
| What several explanations are worth on look-alikes, counted from the committed answers | with only the best one, 29.6% of the synthetic development pairs are linked wrongly instead of 11.3% (18.3 points, 11.7 to 24.2); in real held-out rooms 6.4% instead of 1.4%, not certain | `runs/v3_facts/pair_mistakes.txt`, D54 |
| README | animation of the overturned match, results, ten minutes for a reviewer, the page of `psm serve` | `README.md` |
| Numbers in the report and README checked by a test | equal to the saved outputs | `tests/test_report.py` |
| **Architecture, matching space and spatial reasoning drawn** (31 December) | five drawings with the real numbers of one example; how well each comparison tells objects apart: look-alikes 65% by colours, 70% by learned features, 89% by all evidence | report section 4; `runs/v3_facts/space.txt`, `inside.json`, `tests/test_drawings.py`, D51 |
| Other gaps in the report, filled (31 December) | what each compared system does, how exact the positions are, a chart of the noise tests, proof from GitHub that the method was frozen first, all fitted numbers | report sections 3, 4, 6 and 7, last page; `runs/freeze_on_github.txt` |
| **A second kind of real data: recordings of a robot** (31 December) | kitchen and living area of ObChange (CC BY 4.0), 2,269 pictures, 240 questions, run once with everything frozen. **Ours is not better there than the simple methods:** 76 and 72 of 120 best guesses right; last sighting 84 and 60, HiPer-style map 76 and 77. Cause measured: 77% of what is found again had been moved, so nearness misleads. With weights from the other robot room: 87 and 80 (an explanation, no test) | `runs/robot_*`, D52, report section 7 |
| The same recordings with the boxes of a real detector, run once | everything gets worse: ours 72 and 52, HiPer-style map 69 and 60, last sighting 72 and 55; only 66 of 92 and 50 of 82 of our answers are right | `runs/robot_detector/`, D52, report section 7 |
| **A learned look in the robot's rooms** (after the test) | there it helps a lot, unlike on 3RScan: with DINOv2 as one more input and weights from the other room ours gets 94 and 84, the HiPer-style map 94 and 78. Not in the submitted method, which is frozen | `runs/robot_refit_looks/`, `runs/robot_facts/matching.txt`, D52 rules 27 and 28 |
| Clips and pictures of real data | a film of the project (2 min 23 s), two clips with every answer, every decision step by step, pictures in order of time, the matching space with real things, a page to step through, a small real clip that anyone can replay | `showcase/README.md`, `data_robot/`, `robot/showcase.sh` |

## Checks on 29 December
| Check | Result |
|---|---|
| Fresh copy of the repository, new environment, no data | 175 tests passed, 9 skipped because they need the rooms |
| The README's commands there | installed in 14 s, replay 35 s (equal to the committed answers), explain 5 s, overturn 9 s, records check 23 s, report 34 s |
| Here, with all rooms | the whole suite passed, among it causality on three real rooms and the labels of all 6,000 questions |
| Results tables of 21 runs, written again from the saved answers | equal |
| Style and types | clean |
| GitHub, after the upload | same as this computer; its automatic tests pass for `main`, `v3` and `v4`. The tag `v4-detector-trial` stops at the style check: trial scripts, not submitted |
| Code and settings since the freeze | `git diff freeze-v3 -- src configs scripts splits uv.lock` is empty |

## Checks on 31 December, at the end of the day's work
| Check | Result |
|---|---|
| Whole test suite here, with all rooms | 223 tests passed, none skipped; among them causality on three real rooms of 3RScan and on the robot's kitchen |
| Fresh copy of the repository, new environment, no data: every step GitHub runs | 214 tests passed, 9 skipped because they need the rooms; replays, tables, style and types as here |
| The commands of the README: `psm replay --small`, `robot/replay.py`, `psm overturn`, `records.py check` | all equal to the committed answers and tables |
| The five robot runs, counted again from the saved answers (`robot/table.py check`) | equal |
| Both checks made after the robot test, computed a second time | every file equal |
| The film and the clips, opened in Chrome | play |
| Style and types | clean |
| Code and settings since the freeze | `git diff freeze-v3 -- src configs scripts splits uv.lock` is empty |
| On GitHub | uploaded to `main` on 31 December up to commit 1ba53bc (`git log origin/main..main` is empty when both are equal) |

## Checks on 31 December, after the new report
| Check | Result |
|---|---|
| Whole test suite here, with all rooms, in independent parts that ran side by side | 254 tests passed, none skipped; among them causality on three real rooms of 3RScan and on the robot's kitchen, and the labels of all questions |
| Fresh copy of the repository, no data: every step GitHub runs (with the environment of this computer) | 245 tests passed, 9 skipped because they need the rooms; replays, tables, style and types as here |
| `report/build.py` | 15 pages, every page fits, every number found in its saved output |
| All 15 pages looked at as pictures | one wrong row found in a chart and removed (Figure 11) |
| `psm replay --small`, `robot/replay.py`, `psm overturn`, `records.py check`, `robot/table.py check` | all equal to the committed answers and tables |
| Style and types | clean |
| Code and settings since the freeze | `git diff freeze-v3 -- src configs scripts splits uv.lock` is empty |

## Checks on 31 December, after the paper and the new look
| Check | Result |
|---|---|
| Whole test suite here, with all rooms, in four parts side by side | 313 tests passed, none skipped |
| Fresh copy of the committed files, no data: every step GitHub runs (with the environment of this computer) | 304 tests passed, 9 skipped because they need the rooms; replays, tables, style and types as here |
| `ieee_paper/make.py` | 10 pages, no line too wide, all fonts embedded; every measured number found in its saved output |
| `report/build.py` | 15 pages, every page fits, every number found in its saved output |
| All pages of both looked at as pictures, both texts read from start to end | four statements were too strong and are corrected (D54) |
| The film, opened in Chrome | plays, 2 min 23 s |
| Style and types | clean |
| Code and settings since the freeze | `git diff freeze-v3 -- src configs scripts splits uv.lock` is empty |
| On GitHub | **not yet uploaded:** the paper, the new look of the report, the film and these notes |

## Corrected
- **Development tables:** see above (D48).
- "At an equal number of answers the two versions say *unknown* equally well" was wrong for real rooms. The second declines fewer of the unanswerable questions there (-9.2 points, -15.1 to -2.3) (D38, D49).
- Calibration was reported to help on real rooms. In the second version, with the corrected tables, that is not certain any more (+3.6 points, -0.9 to 6.4).
- Several explanations: 4.7 points without calibration, 0.9 with it in the first version (not certain), 3.6 in the second (certain) (D28, D48).
- One label rule used places that no picture had shown; corrected before any held-out room was opened (D35).

## Open problems
- **Not ready for a real detector.** It takes a thing and its part, boxed in one frame, for two things.
- **"Left or right" is answered too boldly:** 72.4% right on synthetic held-out rooms; 30 of the 43 wrong answers rest on a place that was out of date.
- It declines fewer of the questions that nobody can settle than the first version did, on real rooms.
- Removed objects: 40.7% at 80% coverage on real rooms, not better than the HiPer-style map (44.8%). On synthetic rooms the ConceptGraphs-style map is ahead there (68.5% against 56.5%) and on new objects (89.2% against 84.4%).
- 34.4% of the answerable real questions stay without an answer.
- No person has checked the labels.
- **The learned weights do not suit rooms where most things are carried around, and a learned look is missing there** (D52). Real evidence now comes from two data sets; the second has only two rooms and no look-alikes.

Each repair would be another version and needs rooms that no version has seen.

## What only you can do
| # | Task | By |
|---|---|---|
| 1 | **Make the repository on GitHub private** (Settings, General, Danger Zone, Change visibility). Everything up to the evening of 31 December is uploaded, and anyone can open it | now |
| 1b | Look at `showcase/README.md` and `showcase/film.mp4`: is this what you want to show? | when you like |
| 1c | Read the paper. Under the title stand only your name and the repository: add a university or an e-mail if you want them there. Decide whether it goes to Big Vision beside the report | 25-27 Jan |
| 2 | Big Vision has answered and named the reviewers. Still to be written here: the exact time on 30 January | now |
| 3 | Optional: answer `runs/hand_check/real/sheet_easy.html` yourself (10 real questions) without looking at `report/hand_check/`. Only then may the report say that a person checked labels | 24 Jan |
| 4 | Say whether you can borrow a real depth device (neither Poco phone can record depth) | 9 Jan |
| 5 | Decide whether any 3RScan picture goes in the report (now: none) | 24 Jan |
| 6 | Read the report; practise `docs/DEFENSE_NOTES.md`, first the parts "The report, page by page" and "The second version" | 25-27 Jan |
| 7 | Invite the reviewers, submit | 28 Jan (deadline 30 Jan) |

## Next step
1. You: read the paper (10 pages) and the report in its new look (15 pages) and say what to change; tasks 1 to 1c.
2. You: look at the README on GitHub once (do the moving pictures and the film play?).
3. To decide: a next version with a learned look and weights that follow the room, the two things that failed on the robot recordings. It could be tested once on the three rooms of that data set that nobody has opened (office, big room, small room; the big room also has things that exist twice). It replaces the submitted version only if it is at least as good everywhere.
4. Then: the final PDF, reviewers invited, submission on 28 January.
