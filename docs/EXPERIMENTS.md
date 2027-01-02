# Experiments

| Run | What | Notes |
|---|---|---|
| `runs/heldout_v3_3rscan`, `runs/heldout_v3_3rscan_extra` | **Second held-out test**, 20 real rooms, 1,200 queries, code of `freeze-v3`, run once | **Main result.** D45 |
| `runs/heldout_v3_synthetic`, `runs/heldout_v3_synthetic_extra` | **Second held-out test**, 16 synthetic rooms, 960 queries, code of `freeze-v3`, run once | Main result of the second version on synthetic rooms. D44 |
| `runs/made_again.txt` | Both tests above, and the main one on the robot's recordings, made again from nothing on 2 January 2027: `python report/again.py`, `python report/again.py 3rscan` | Reason: to check that they can be reproduced. Every answer of every system came out equal, and in the first two every picture, question and table. D55 |
| `runs/heldout_v3_{3rscan,synthetic}_extra/no_look_alike.txt` | The questions of both tests above for which no look-alike had been seen | Counted after the test from the committed answers: `python report/extra.py without RUN_DIR`. D53 |
| `runs/heldout_v3_{3rscan,synthetic}_extra/types.txt` | The lead by type of question in both tests above | Counted after the test from the committed answers: `python report/extra.py types RUN_DIR`. D54 |
| `runs/heldout_v3_{3rscan,synthetic}_extra/cases_every_system.txt` | By what happened to the object, for all six systems | Counted after the test from the committed answers: `python report/extra.py cases RUN_DIR`. D55 |
| `runs/robot_synthetic_set`, `runs/robot_3rscan_set` | **Recordings of a robot** (ObChange), a kitchen and a living area, 120 questions each, code and settings of `freeze-v3`, run once | D52. The first is the main one, fixed before the run. Ours is not better than the simple methods. Counts per room, never pooled with other rooms |
| `runs/robot_detector` | The same questions, with the boxes of OWLv2 instead of label boxes, run once | D52, rule 16 |
| `runs/robot_refit` | The same questions, each room with weights and settings from the other robot room | Made after the run, reads the truth of the other room. Explains the result, is no test result |
| `runs/robot_refit_looks` | The same check with a learned look (DINOv2-small) as one more input of ours, and in place of the colours for the two maps | Made after the run. D52, rule 28. Nothing in the submitted method uses it |
| `runs/robot_facts` | Facts about the recordings (`rooms`, `cups`, `empty`, `labels`), why the method links too much (`cues`, `matching`), answers in the clips (`clips`) | `robot/run.sh`, `robot/cues.py`, `robot/matching.py`, `robot/showcase.sh` |
| `runs/heldout_{3rscan,synthetic}`, `runs/heldout_{3rscan,synthetic}_extra` | **First held-out test**, 20 real and 16 synthetic rooms, code of `freeze-v2`, run once | Result of the first version. D36, D37 |
| `runs/v3_clean_{3rscan,synthetic}_leave_one_out`, `runs/v3_clean_raw_{3rscan,synthetic}`, `runs/v3_clean_ablation_{3rscan,synthetic}`, `runs/v3_clean_not_told_3rscan`, `runs/v3_clean_facts` | Second version on development rooms, every room truly left out | **The development tables of the report** (D48). `bash report/left_out_again.sh TIER` |
| `runs/v3_clean_ceiling_3rscan` | Second version told the true class or the true look, same corrected fit | Upper limit, reads truth on purpose. Not a result |
| `runs/v3_features_3rscan`, `runs/v3_facts/features*.txt` | Learned image features (DINOv2-small) in ours and in the two maps, 12 real development rooms | D47. Rules written before the run. Nothing in the submitted method uses it |
| `runs/v4_facts` | A third version, tried on development rooms | D46. `limits_*_corrected.txt` is the same code on the corrected answers (D48). Not used; code on the branch `v4` |
| `runs/v3_raw_{3rscan,synthetic}`, `runs/v3_{3rscan,synthetic}_leave_one_out` | Second version: as given, then with calibration and threshold fitted on the other rooms | The first development tables (D38). The frozen curves and thresholds come from them. For three rooms the weights had not been fitted without the room (D48) |
| `runs/v3_{3rscan,synthetic}_dev` | Second version with the frozen settings | Fitted on the same rooms, so slightly flattering |
| `runs/v3_ablation_{3rscan,synthetic}` | Second version with one part taken out at a time | D38 |
| `runs/v3_not_told_3rscan` | Second version without knowing that a visit is still | Holds the curves used for the same table on held-out rooms. `exchange.*`: the look-alike pairs without that knowledge |
| `runs/v3_exchange_{3rscan,synthetic}` | Bonus B1 for the second version | |
| `runs/v3_ceiling_3rscan` | The same upper limit with the first fit | Replaced by `runs/v3_clean_ceiling_3rscan` (D48) |
| `runs/v3_detector_3rscan` | Real development rooms with the usual boxes, the boxes of OWLv2, and those with one box per thing; every fourth frame and those the questions need; frozen settings | D43. A test of robustness, not a main result |
| `runs/v3_facts` | Every text table of the second version | `scripts/development_tables.sh`, `report/development_extra.sh` |
| `runs/v3_facts/space.*`, `inside.json` | The matching space on real development rooms, and what the method holds in the example of the report | Reads truth. D51; `report/space.py`, `report/cases.py` |
| `runs/v3_facts/first.json`, `cases.json` | What the method holds in the first visit of the same example, and the three questions that the report and the paper show with the answers of four systems | For drawings only. D54; `report/cases.py` |
| `runs/freeze_on_github.txt` | When GitHub received each frozen version, and when the held-out runs started | D51 |
| `runs/2026-12-26_ls_install_check` | Living Scenes encoder and matcher on CPU | Behaviour only, not a result |
| `runs/2026-12-26_3rscan_probe` | Two development visits of 3RScan | Data check |
| `runs/phase4_raw_{3rscan,synthetic}` | All six systems, each room with identity weights fitted without it, confidences as the systems give them | Input for the calibration |
| `runs/phase4_{3rscan,synthetic}_leave_one_out` | The same answers with calibration and threshold fitted on the other rooms | **The main development tables** |
| `runs/phase4_{3rscan,synthetic}_dev` | All six systems with the frozen settings | Fitted on the same rooms, so slightly flattering |
| `runs/phase4_ablation_{3rscan,synthetic}` | Our method with one part taken out at a time | D28 |
| `runs/phase4_exchange_{3rscan,synthetic}` | Bonus B1, look-alike pairs across a gap | D30 |
| `runs/phase4_facts` | Paired intervals, robustness, gap length, label sensitivity, disagreement and failure lists | `scripts/development_tables.sh`, `scripts/exchange.py`, `scripts/robustness.py` |
| `runs/phase5_not_told_3rscan` | Ours without knowing that a visit is still, 12 real development rooms | D33. Next to the committed answers of the other systems |
| `runs/phase5_facts` | By case, baselines as built, outdated places, disagreements; intervals for the run above | `report/extra.py`, D33 |
| `runs/phase3_rivals` | Settings search for the two extra comparison methods; paired intervals for our method against each system | Development rooms. D26 |
| `runs/phase3_3rscan_dev` | All six systems, 12 real development rooms, 720 queries | Weights fitted on the same rooms; confidence not yet calibrated |
| `runs/phase3_3rscan_leave_one_out` | Same, each room answered with weights fitted without it | The fairer development number. Hand-set rules were still chosen on these rooms |
| `runs/phase3_synthetic_dev`, `runs/phase3_synthetic_leave_one_out` | The same two runs on 16 synthetic rooms, 960 queries | Not evidence about real rooms |
| `runs/phase3_facts` | Weight fits, checks of the memory's parts, sweeps of the hand-set rules | Development rooms, reads truth |
| `runs/phase2_3rscan_dev` | Both baselines, 12 real development rooms, 720 queries | Superseded: scored with the old position rule (D19) |
| `runs/phase2_3rscan_facts` | Checks of 3RScan annotations, the seen-empty rule, matching settings, best possible position score | Development rooms, reads truth |
| `runs/repro_flyingshapes` | Living Scenes Table 2 on CPU, greedy and Hungarian | Full test set; all four published numbers matched |
| `runs/repro_3rscan` | Living Scenes matching and our diagnostic, 27 validation rooms that are not held out | Subset with our own preprocessing. **Not** comparable with Table 3. One third of the matching was rerun: identical |
| `runs/repro_3rscan_dev` | Living Scenes matching and our diagnostic, trial run | Training-split rooms. **Not** comparable with the paper |
| `runs/phase2_obchange_check` | Object names in ObChange recordings | Led to D20 |
| `runs/phase1_synthetic_dev` | Both baselines, 16 synthetic development rooms, 960 queries | Superseded: scored with the old position rule (D19) |
