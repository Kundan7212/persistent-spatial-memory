# Status

Last updated: 2026-12-26, end of Phase 2. **Waiting at Gate 2.** About 12 days ahead of the plan.

## Phase 2: what is there
| Item | Result | Evidence |
|---|---|---|
| 3RScan rooms in our format | all 12 development rooms, 13,125 frames | `src/psm/threerscan.py`, `tests/test_threerscan.py` |
| "Seen empty" rule on real rooms | wrong for 3 of 966 unchanged places | `runs/phase2_3rscan_facts/seen_empty.txt` |
| Both baselines on real rooms | 720 queries scored, provisional | `runs/phase2_3rscan_dev/table.md` |
| Fair tuning of the baseline | seven settings tried, the original won | D18 |
| Survey | written | `docs/SURVEY.md` |
| ObChange check | recommend no-go | D20 |
| Living Scenes, Table 2 (FlyingShapes) | 88.75% here, 88.75% in the paper; the three scene-level numbers match too | `runs/repro_flyingshapes/`, D22 |
| Living Scenes on 27 real validation rooms | 72.55% recall (a subset, not comparable with Table 3); 38 of 143 absent objects matched to something else; 53 of 137 unmatched objects were still there | `runs/repro_3rscan/output.txt`, D21 |
| Design decision | written | D21 |

## Open problems
- **"Last seen" cannot be scored fairly on real rooms as written.** Even perfect identity gives only 37%. Proposal in D19, needs your decision. All systems are rerun after it.
- Rules added since Gate 1, all fixed before any real-room result: D15 (what counts as true), D16 (look-alike size), D17 (box size).
- Later visits often do not look at old places, so on real rooms many questions can only be answered "unknown" (D21).

## What only you can do

| # | Task | By |
|---|---|---|
| 1 | At Gate 2: decide D19 (scoring positions) and D20 (no ObChange clip) | 8 Jan |
| 2 | Open `runs/hand_check/sheet.html`, answer 30 queries, save the text as `runs/hand_check/answers.txt`. About 45 minutes | 2 Jan |
| 3 | Ask Big Vision: exact time on 30 January; reviewers' GitHub usernames; whether using Claude is fine alongside Codex | 28 Dec |
| 4 | Say whether you can borrow a real depth device (neither Poco phone can record depth) | 9 Jan |
| 5 | Approve tolerance, threshold and the freeze tag | 21 Jan |
| 6 | Decide whether any 3RScan image goes in the report | 24 Jan |
| 7 | Read the report draft; answer the practice questions | 25-27 Jan |
| 8 | Invite reviewers, submit | 28 Jan (deadline 30 Jan) |

## Next step
After approval: apply D19 if accepted and rerun both baselines, then Phase 3 (our own method).
