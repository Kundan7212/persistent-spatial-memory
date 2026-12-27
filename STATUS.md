# Status

Last updated: 2026-12-27, end of Phase 4. **Waiting at Gate 4.** Settings are frozen by the tag `freeze-v1`. No held-out room has been downloaded, generated or opened. About 19 days ahead of the plan.

## Phase 4: what is there
All numbers are from development rooms. Each room is decided by values fitted on the other rooms, unless said otherwise.

| Item | Result | Evidence |
|---|---|---|
| Calibration and threshold, same procedure for all systems (D27) | our confidence is off by 0.03 on average on real rooms | `runs/phase4_3rscan_leave_one_out/table.md` |
| Real rooms, our method | 35.4% answered, 89.8% of answers right; 81.4% right at 80% coverage | same |
| Against the HiPer-style map, real rooms, 80% coverage | 81.4% against 74.5%; difference 6.9 points (3.8 to 10.6) | `runs/phase4_facts/compare_3rscan.txt` |
| Against the required last-sighting baseline, same | 81.4% against 53.5%; difference 28.0 points (22.6 to 32.8) | same |
| Synthetic rooms, our method | 57.6% answered, 90.1% right; 78.0% at 80% coverage. HiPer-style map 79.6%: no clear difference | `runs/phase4_facts/compare_synthetic.txt` |
| Ablations on real rooms (D28) | calibration and the look-alike rule clearly help; several explanations and "seen empty" are not shown to | `runs/phase4_facts/ablation_3rscan.txt` |
| Robustness, gap length, disputed labels (D31) | stable under missed boxes, shaken boxes and pose error; clearly worse after two or more visits | `runs/phase4_facts/` |
| Bonus B1, look-alikes exchanged (D30) | after a new visit 2.6% swapped (HiPer-style map 10.8%), but 17.0% half swapped (2.1%) | `runs/phase4_facts/exchange_synthetic.txt` |
| Bonus B2, overturned match | works: `psm overturn` | `data_small/overturned/README.md` |
| Disagreement case and failure lists | chosen by written rules; final ones come from the held-out run | `runs/phase4_facts/disagreements_3rscan.txt` |

## Corrected from Phase 3
Keeping several explanations was reported as 4.7 points better than keeping one. After calibration the difference is 0.9 points and may be zero. The claim is withdrawn (D28).

## Open problems
- Our method leaves half of the answerable real questions without an answer.
- At its own threshold the last-sighting baseline answers almost nothing on real rooms (1.9%), so the comparison at 80% coverage is the meaningful one.
- After a new visit, our method links one of two look-alikes wrongly more often than the HiPer-style map (B1).
- The hand check of 30 labels is not done. If it finds a labelling error, the labels must be fixed, everything rerun and a new tag made, with the reason written down. Better before the held-out run than after.

## What only you can do

| # | Task | By |
|---|---|---|
| 1 | Open `runs/hand_check/sheet.html`, answer 30 queries, save the text as `runs/hand_check/answers.txt`. About 45 minutes. **Before the held-out run** | 2 Jan |
| 2 | Ask Big Vision: exact time on 30 January; reviewers' GitHub usernames; whether using Claude is fine alongside Codex | 28 Dec |
| 3 | Allow the 4.3 GB held-out download, and deleting the reproduction rooms to stay within 10 GB | before Phase 5 |
| 4 | Say whether you can borrow a real depth device (neither Poco phone can record depth) | 9 Jan |
| 5 | Decide whether any 3RScan image goes in the report | 24 Jan |
| 6 | Read the report draft; answer the practice questions | 25-27 Jan |
| 7 | Invite reviewers, submit | 28 Jan (deadline 30 Jan) |

## Next step
After approval, Phase 5: the held-out run, once, with `scripts/heldout_run.sh`; four failures explained; the report; clean-clone check; hostile review.
