# Status

Last updated: 2026-12-27, end of Phase 3, with two extra comparison methods added on request (D26). **Waiting at Gate 3.** Gate 2 (with D19, D20, D21) approved 2026-12-26. About 19 days ahead of the plan.

## Phase 3: what is there
| Item | Result | Evidence |
|---|---|---|
| New "last seen" scoring (D19) | applied; both baselines rerun, answers byte-identical, old score shown beside the new | `runs/phase3_3rscan_dev/table.md` |
| Our method | answers all three question types, with confidence, frames, location status and reason | `src/psm/memory/`, `tests/test_memory.py` |
| Real development rooms, each left out of the weight fitting | 52.6% answered, 85.8% of answers right; last-sighting: 41.7% and 45.3% | `runs/phase3_3rscan_leave_one_out/table.md` |
| Same, at 80% coverage | 74.0% against 40.5% | same |
| Synthetic development rooms, same check | 48.9% answered, 94.2% right; last-sighting: 59.3% and 77.9% | `runs/phase3_synthetic_leave_one_out/table.md` |
| Against a HiPer-style map, real rooms, 80% coverage | 74.0% against 68.4%; difference 5.6 points (1.6 to 9.4) | `runs/phase3_rivals/compare_3rscan.txt` |
| Against a ConceptGraphs-style map, same | 74.0% against 64.9%; difference 9.0 points (4.5 to 13.5) | same |
| The same two on synthetic rooms | no clear difference (75.7% against 78.3% and 74.5%) | `runs/phase3_rivals/compare_synthetic.txt` |
| Building blocks | 95.9% of real boxes grouped with the right object | `runs/phase3_facts/` |

These are development numbers. The rules were chosen on these rooms; only the held-out run can confirm them.

## Open problems
- On synthetic rooms the HiPer-style map is level with our method, perhaps better at 80% coverage. Our method says "unknown" often there. Look at this first in Phase 4, during calibration.
- Keeping several explanations beats keeping one on real rooms (4.7 points at 80% coverage, 1.9 to 8.2), but not on synthetic rooms.
- Real objects that moved are rarely recognised, so many of those questions get "unknown".
- Confidence levels are partly set by hand and not calibrated.
- "Seen empty" is wrong in about 1 of 5 frames on real rooms for our method's own places.

## What only you can do

| # | Task | By |
|---|---|---|
| 1 | At Gate 3: approve the method (D23 to D26) and the start of Phase 4 | 15 Jan |
| 2 | Open `runs/hand_check/sheet.html`, answer 30 queries, save the text as `runs/hand_check/answers.txt`. About 45 minutes | 2 Jan |
| 3 | Ask Big Vision: exact time on 30 January; reviewers' GitHub usernames; whether using Claude is fine alongside Codex | 28 Dec |
| 4 | Say whether you can borrow a real depth device (neither Poco phone can record depth) | 9 Jan |
| 5 | Approve tolerance, threshold and the freeze tag | 21 Jan |
| 6 | Decide whether any 3RScan image goes in the report | 24 Jan |
| 7 | Read the report draft; answer the practice questions | 25-27 Jan |
| 8 | Invite reviewers, submit | 28 Jan (deadline 30 Jan) |

## Next step
After approval, Phase 4: calibration, ablations, robustness, bonus B1 and B2, the disagreement case, then the freeze tag.
