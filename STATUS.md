# Status

Last updated: 2026-12-27, Phase 5 in progress. Settings are frozen by the tag `freeze-v1`. **The held-out run has not been done and waits for the hand check.** Held-out rooms are being downloaded and only checked for damage. About 19 days ahead of the plan.

## Phase 5 so far
| Item | State | Evidence |
|---|---|---|
| Report | 10-page draft from saved outputs; held-out parts marked pending | `python report/build.py` |
| Records for every question, tables checkable without 3RScan | done | `python report/records.py check` |
| Fresh clone, new environment, CPU only | replay, overturn, records check and report all ran | 2026-12-27, commit `a8126c8` |
| Independent review | no leak found, no new tag needed; ten findings, all fixed or disclosed | D33 |
| Causality test on real rooms | identical answers | `tests/test_causality_real.py` |
| Held-out download, 4.3 GB | running; nothing deleted | `runs/download_log.csv` |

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

## Open problems
- Our method leaves half of the answerable real questions without an answer.
- With the frozen threshold the last-sighting baseline answers none of the real development questions. It is therefore also shown as built.
- After a new visit, our method links one of two look-alikes wrongly more often than the HiPer-style map (B1).
- The hand check is not done. A labelling error found after the held-out run could not be repaired cleanly.

## What only you can do

| # | Task | By |
|---|---|---|
| 1 | `runs/hand_check/sheet.html`: 30 synthetic questions, save as `runs/hand_check/answers.txt`. About 45 minutes. **Before the held-out run** | 2 Jan |
| 2 | `runs/hand_check/real/sheet.html`: 10 questions from real development rooms, save as `runs/hand_check/real/answers.txt`. **Before the held-out run** | 2 Jan |
| 3 | Ask Big Vision: exact time on 30 January; reviewers' GitHub usernames; whether using Claude is fine alongside Codex | 28 Dec |
| 4 | Say whether you can borrow a real depth device (neither Poco phone can record depth) | 9 Jan |
| 5 | Decide whether any 3RScan image goes in the report | 24 Jan |
| 6 | Read the report draft; answer the practice questions | 25-27 Jan |
| 7 | Invite reviewers, submit | 28 Jan (deadline 30 Jan) |

## Next step
Compare the hand check with the labels. Then `scripts/heldout_run.sh` and `report/heldout_extra.sh`, once per tier; explain the disagreement and four failures; final report.
