# Status

Last updated: 2026-12-29, Phase 5. **`main` holds the second version of the method** (tag `freeze-v3`), made because the first held-out test showed clear weaknesses. The first version and its report are kept at commit `9f7180d` (code: tag `freeze-v2`).

## Third version, tried on branch `v4` (29 Dec): waits for your decision
| Item | State | Evidence |
|---|---|---|
| Boxes of a real detector | **goal not reached** after five tries: best 72.0% at 80% coverage with 84.9% right answers, 88% was asked. Stopped, code removed again (tag `v4-detector-trial`) | `runs/v4_facts/trials.txt`, D46 |
| Where that loss comes from | grouping the boxes of one visit. With perfect grouping: 81.1% with the detector, 90.6% with clean boxes | same |
| "Can this be answered?" check | goal reached on development rooms: correct "unknown" 63.1% to 78.2% (real), 64.4% to 79.0% (synthetic), but fewer answers: 51.8% to 42.6%, 71.4% to 62.3%. Accuracy at 80% coverage unchanged | `runs/v4_facts/limits_*.txt` |
| How much of it is the new check, not only more caution | 5.8 points (0.4 to 12.1) real, 4.1 (-2.3 to 10.7) synthetic | same |
| Held-out test | none. No test room opened, nothing downloaded | |
| All checks on branch `v4`, 29 Dec | 177 tests, types, style, both replays, and the results tables of 20 runs written again and equal. Guess, confidence and evidence equal the second version's for all 1,680 development questions and six systems | `uv run pytest`, `python report/records.py check` |

The rule written before the work asked for both parts, so without a new decision the second version is submitted and this is reported as tried.

## Second version: where it stands
| Item | State | Evidence |
|---|---|---|
| Method changed on development rooms only, gate passed | synthetic 78.0% to 86.7% at 80% coverage, real 81.4% to 82.1%; answered on real rooms 35.4% to 51.8% | `runs/v3_*_leave_one_out/table.md`, D38 |
| Lead over the HiPer-style map on real development rooms without the still-visit knowledge | 5.0 points (0.3 to 10.9), before 2.3 (-1.4 to 5.6) | `runs/v3_facts/not_told_3rscan.txt` |
| Frozen before any new test room existed here | tag `freeze-v3` | `git show freeze-v3` |
| **Second held-out test, synthetic, run once** | ours 81.8%, HiPer-style map 74.9%, last sighting 65.9% at 80% coverage. But 85.2% right answers instead of 90%, and more answers from outdated places | `runs/heldout_v3_synthetic/`, D44 |
| **Second held-out test, real, run once** | ours 81.1%, HiPer-style map 77.7%, last sighting 53.0% at 80% coverage; 89.2% right answers (90% intended). Without the still-visit knowledge the lead over the HiPer-style map is 3.1 points (1.0 to 5.6), so by the rule written before the test it counts. Not better on removed objects | `runs/heldout_v3_3rscan/`, `runs/heldout_v3_3rscan_extra/`, D45 |
| HTTP API with a page | done | `psm serve`, `tests/test_serve.py`, D41 |
| Test with boxes from a real detector, development rooms | done: ours falls from 82.1% to 64.2% at 80% coverage, its lead over the HiPer-style map (3.8 points, -1.4 to 8.3) is not clear. With one box per thing, chosen afterwards: 71.7%, lead 5.2 (1.2 to 9.9) | `runs/v3_facts/detector_*.txt`, D43 |
| All checks on 29 Dec | 175 tests, types, style, both replays, and the results tables of 16 runs written again and equal | `uv run pytest`, `python report/records.py check` |
| Report, documents | complete draft, nothing pending; waits for your reading | `python report/build.py` |

The sections below are about the first version.

## Phase 5 so far
| Item | State | Evidence |
|---|---|---|
| Report | 18-page draft from saved outputs, nothing pending | `python report/build.py` |
| Records for every question, tables checkable without 3RScan | done | `python report/records.py check` |
| Fresh clone, new environment, CPU only | replay, overturn, records check and report all ran | 2026-12-27, commit `a8126c8` |
| Independent review | no leak found, no new tag needed; ten findings, all fixed or disclosed | D33 |
| Blind check of 39 labels, by Claude and not by a person | agrees on 26 of 29 synthetic and 10 of 10 real questions; it uncovered one wrong label rule | `report/hand_check/`, D34 |
| Label rule corrected before any held-out room was opened | 7 of 960 synthetic labels changed, no real one, no answer; a test now covers all 1,680 questions | D35, `runs/phase5_facts/label_change.txt`, `tests/test_labels.py` |
| Rehearsal of the complete held-out scripts on development rooms | finished; refuses changed code and a second run | D35 |
| **Held-out synthetic rooms, run once** | at 80% coverage ours 74.6%, HiPer-style map 74.6%, last-sighting 62.1%; our threshold gives 86.3% right answers instead of 90% | `runs/heldout_synthetic/`, `runs/heldout_synthetic_extra/` |
| **Held-out real rooms, run once** | at 80% coverage ours 79.1%, HiPer-style map 76.0%, last-sighting 53.1%; without knowing that a visit is still, ours is level with the HiPer-style map | `runs/heldout_3rscan/`, `runs/heldout_3rscan_extra/`, D36 |
| Causality test on real rooms | identical answers | `tests/test_causality_real.py` |
| Remembered, in view now or seen empty, against the truth | "seen empty" is right in 14 of 17 real and 48 of 48 synthetic cases; "in view now" is hardly better than "remembered" on real rooms | `runs/heldout_*_extra/places.txt`, D37 |
| What learned features could add at most | +1.2 points at 80% coverage (-2.4 to 5.4) on development rooms, so none were added | `runs/phase5_facts/feature_ceiling.txt`, D37 |
| Page per question, and growth with the length of a recording | done; no HTTP API, the assignment does not ask for one | `report/viewer.py`, `report/scaling.py`, D37 |
| Every requirement checked against the PDF | all done but reviewer access | `docs/REQUIREMENTS.md` |
| Held-out download, 4.3 GB | complete, 74 visits; nothing deleted | `runs/download_log.csv` |

## Phase 4: what is there
All numbers are from development rooms. Each room is decided by values fitted on the other rooms, unless said otherwise.

| Item | Result | Evidence |
|---|---|---|
| Calibration and threshold, same procedure for all systems (D27) | our confidence is off by 0.03 on average on real rooms | `runs/phase4_3rscan_leave_one_out/table.md` |
| Real rooms, our method | 35.4% answered, 89.8% of answers right; 81.4% right at 80% coverage | same |
| Against the HiPer-style map, real rooms, 80% coverage | 81.4% against 74.5%; difference 6.9 points (3.8 to 10.6) | `runs/phase4_facts/compare_3rscan.txt` |
| Against the required last-sighting baseline, same | 81.4% against 53.5%; difference 28.0 points (22.6 to 32.8) | same |
| Synthetic rooms, our method | 57.6% answered, 90.1% right; 78.0% at 80% coverage. HiPer-style map 79.6%: no clear difference | `runs/phase4_facts/compare_synthetic.txt` |
| The same without knowing that a visit is still (only ours knows it) | 76.7% against 74.5%; difference 2.3 points (-1.4 to 5.6): **not clear** | `runs/phase5_facts/not_told_3rscan.txt` |
| Synthetic questions about moved objects | 63.4% against 76.5% for the HiPer-style map: **clearly worse** | `runs/phase5_facts/extra_synthetic.txt` |
| Ablations on real rooms (D28) | calibration and the look-alike rule clearly help; several explanations and "seen empty" are not shown to | `runs/phase4_facts/ablation_3rscan.txt` |
| Robustness, gap length, disputed labels (D31) | stable under missed boxes, shaken boxes and pose error; clearly worse after two or more visits | `runs/phase4_facts/` |
| Bonus B1, look-alikes exchanged (D30) | after a new visit 2.6% swapped (HiPer-style map 10.8%), but 17.0% half swapped (2.1%) | `runs/phase4_facts/exchange_synthetic.txt` |
| Bonus B2, overturned match | works: `psm overturn` | `data_small/overturned/README.md` |
| Disagreement case and failure lists | chosen by written rules; final ones come from the held-out run | `runs/phase4_facts/disagreements_3rscan.txt` |

## Corrected
- Keeping several explanations was reported as 4.7 points better than keeping one. After calibration the difference is 0.9 points and may be zero (D28).
- The lead over the HiPer-style map on real rooms comes mostly from knowledge that only our method has (D33).
- Calibration helps by choosing which question types to answer, not by better answers within a type (D33).
- One label rule used places that no picture had shown. It had made our method look slightly better on synthetic rooms: unsupported wrong answers are 8.3%, not 7.6% (D35).

## Open problems
Second version:
- **Not ready for a real detector:** it takes a thing and its part, boxed in one frame, for two things (D43). The repair would be a third version with new rooms; not done.

Second version, held-out rooms:
- Removed objects: 40.7% at 80% coverage on real rooms, not better than the HiPer-style map (44.8%).
- 34.4% of the answerable real questions stay without an answer.
- All 17 real left/right answers that rest on an outdated place are wrong; on synthetic rooms 30 of 38.
- On synthetic rooms the threshold gives 85.2% right answers instead of 90%, and 72.4% for "left or right".
- Something of another kind near the old place can be taken for the object. Knowing the class would help by about 3 points on development rooms. That needs a third version and new held-out rooms, so it is written up as the next step and not done.
- 2.8% of the real boxes do not show their object, because the scan lacks what hides it.
- No person has checked the labels.

## What only you can do

| # | Task | By |
|---|---|---|
| 1 | Optional: answer `runs/hand_check/real/sheet_easy.html` yourself (10 real questions) without looking at `report/hand_check/`. Only then may the report say that a person checked labels | 24 Jan |
| 2 | Ask Big Vision: exact time on 30 January, and reviewers' GitHub usernames. (You confirmed on 27 Dec that using Claude is allowed) | **overdue, was 28 Dec** |
| 3 | Say whether you can borrow a real depth device (neither Poco phone can record depth) | 9 Jan |
| 4 | Decide whether any 3RScan image goes in the report | 24 Jan |
| 5 | Read the report draft; answer the practice questions | 25-27 Jan |
| 6 | Invite reviewers, submit | 28 Jan (deadline 30 Jan) |

## Next step
1. You: push `main`, `v3` and the tag `freeze-v3` (auto mode does not let Claude push). Then the checks on GitHub have to pass.
2. You: read the report and try the practice questions in `docs/DEFENSE_NOTES.md`.
3. Then: your corrections, the decision about 3RScan pictures (24 Jan), the final PDF, reviewers invited, submission on 28 Jan.
