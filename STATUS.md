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
| Report rewritten for the reader | task and main result on page 1, a table of the assignment's criteria, cases as pictures, tables in an appendix; now 25 pages, 6 of them appendices | `report/report.pdf`, `python report/build.py` |
| README | animation of the overturned match, results, ten minutes for a reviewer, the page of `psm serve` | `README.md` |
| Numbers in the report and README checked by a test | equal to the saved outputs | `tests/test_report.py` |
| **Architecture, matching space and spatial reasoning drawn** (31 December) | five drawings with the real numbers of one example; how well each comparison tells objects apart: look-alikes 65% by colours, 70% by learned features, 89% by all evidence | report section 4; `runs/v3_facts/space.txt`, `inside.json`, `tests/test_drawings.py`, D51 |
| Other gaps in the report, filled (31 December) | what each compared system does, how exact the positions are, a chart of the noise tests, proof from GitHub that the method was frozen first, all fitted numbers | report sections 4, 5, 6, appendix F; `runs/freeze_on_github.txt` |
| A second real dataset chosen, rules written before any system sees it | recordings of a robot in a kitchen and a living area (ObChange, CC BY 4.0). **Not downloaded, not run** | D52 |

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

## Checks on 31 December (after the report's new method section)
| Check | Result |
|---|---|
| Whole test suite here, with all rooms | 195 tests passed, none skipped; among them causality on three real rooms |
| The new and the report's tests in a fresh copy without data | passed |
| Results tables of 21 runs, written again from the saved answers | equal |
| Style and types | clean |
| Code and settings since the freeze | `git diff freeze-v3 -- src configs scripts splits uv.lock` is empty |
| On GitHub | **not uploaded yet**: the seven commits since 29 December are on this computer only |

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
- Removed objects: 40.7% at 80% coverage on real rooms, not better than the HiPer-style map (44.8%).
- 34.4% of the answerable real questions stay without an answer.
- No person has checked the labels.
- Real evidence comes from one dataset (3RScan). The robot recordings (D52) would be a second one, but without look-alikes and with only two rooms.

Each repair would be another version and needs rooms that no version has seen.

## What only you can do
| # | Task | By |
|---|---|---|
| 1 | **Make the repository on GitHub private** (Settings, General, Danger Zone, Change visibility). Everything up to 29 December is uploaded, and anyone can still open it | now |
| 1b | Allow the download of the robot recordings, or say no: about 16 GB of traffic over 10 to 12 hours, about 0.7 GB stays on disk (kitchen alone 5.5 GB, 4 hours) | now |
| 2 | Big Vision has answered and named the reviewers. Still to be written here: the exact time on 30 January | now |
| 3 | Optional: answer `runs/hand_check/real/sheet_easy.html` yourself (10 real questions) without looking at `report/hand_check/`. Only then may the report say that a person checked labels | 24 Jan |
| 4 | Say whether you can borrow a real depth device (neither Poco phone can record depth) | 9 Jan |
| 5 | Decide whether any 3RScan picture goes in the report (now: none) | 24 Jan |
| 6 | Read the report; practise `docs/DEFENSE_NOTES.md`, first the part "The second version" | 25-27 Jan |
| 7 | Invite the reviewers, submit | 28 Jan (deadline 30 Jan) |

## Next step
1. You: tasks 1 and 1b.
2. With your permission: load the robot recordings, write the conversion, run the frozen method once by the rules of D52, and put the result in the report, whatever it is.
3. You: read the report and say what to change.
4. Then: the final PDF, reviewers invited, submission on 28 January.
