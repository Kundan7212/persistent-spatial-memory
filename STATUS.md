# Status

Last updated: 2026-12-26, end of Phase 1. **Waiting at Gate 1 for your approval.** Seven days ahead of the plan's 2 January date.

## Phase 1: done, with evidence
| Item | Evidence |
|---|---|
| 3RScan splits fixed before any method code | commit `70b71ac`, `splits/`, `scripts/make_splits.py --check` |
| One command from nothing to a results table on CPU | `psm all`, 98 seconds for 16 rooms on this laptop |
| Earlier answers unchanged when the future is changed, shuffled or deleted | `tests/test_causality.py` |
| Labels, scorer, two baselines, single-query replay | 64 tests; hand-computed scorer cases; label rules tested on small stories |
| Small replay matches exactly on Windows and on Linux | `psm replay --small`; GitHub Actions run 1 |
| First baseline results, provisional | `runs/phase1_synthetic_dev/table.md` |

Our own method does not exist yet. All results so far are synthetic, on development rooms, with an uncalibrated threshold and a provisional tolerance.

## Open problems
- Label rule changed after approval: `docs/DECISIONS.md` D12 needs your yes.
- Reported positions are the centre of the visible surface; racks are off by 0.25 m (median). Phase 3.
- Development rooms downloaded: 40 of 40 visits, 120 files, 2.46 GB. Every file matches the checksum in `runs/download_log.csv`. Not yet used by any code.
- ObChange not yet checked. Living Scenes 3RScan preprocessing scripts not yet opened.

## What only you can do

| # | Task | By |
|---|---|---|
| 1 | Approve Gate 1, including decision D12 | 2 Jan |
| 2 | Open `runs/hand_check/sheet.html`, answer 30 queries, save the text as `runs/hand_check/answers.txt`. About 45 minutes | 2 Jan |
| 3 | Ask Big Vision: exact time on 30 January; reviewers' GitHub usernames; whether using Claude is fine alongside Codex | 28 Dec |
| 4 | Done: development download finished 26 Dec | - |
| 5 | Say whether you can borrow a real depth device (neither Poco phone can record depth) | 9 Jan |
| 6 | Approve tolerance, threshold and the freeze tag | 21 Jan |
| 7 | Decide whether any 3RScan image goes in the report | 24 Jan |
| 8 | Read the report draft; answer the practice questions | 25-27 Jan |
| 9 | Invite reviewers, submit | 28 Jan (deadline 30 Jan) |

## Next step
Phase 2: 3RScan adapter on development rooms, Living Scenes reproduction and diagnostic, survey, one-day ObChange check.
