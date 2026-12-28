# Claims

| Claim | Command | Evidence |
|---|---|---|
| **Second version, held-out synthetic rooms**, 16, run once with tag `freeze-v3`: at 80% coverage ours 81.8%, 6.9 points (1.3 to 11.6) above the HiPer-style map and 15.9 (9.6 to 21.2) above last-sighting | `bash scripts/heldout_run.sh synthetic` (refuses a second run) | `runs/heldout_v3_synthetic/` |
| There, on moved objects, ours is not below the HiPer-style map (7.2 points, -1.2 to 15.7) | `bash report/heldout_extra.sh synthetic` | `runs/heldout_v3_synthetic_extra/extra.txt` |
| There, only 85.2% of its answers are right instead of 90%, and 30 of 38 left/right answers about outdated places are wrong | same | same, and `runs/heldout_v3_synthetic/table.md` |
| Second version, real development rooms, leave one room out: 82.1% at 80% coverage; 7.6 points (2.8 to 12.3) above the HiPer-style map, 5.0 (0.3 to 10.9) without knowing that a visit is still | `bash scripts/development_tables.sh 3rscan`, `bash report/development_extra.sh 3rscan TEMP` | `runs/v3_facts/compare_3rscan.txt`, `not_told_3rscan.txt` |
| Fitting the weights on the choice, not on pairs, adds 7.9 points (3.0 to 13.4) on synthetic development rooms; on real ones no clear gain at 80% coverage (0.7, -1.7 to 2.6) | same | `runs/v3_facts/ablation_*.txt` |
| After a new visit the second version exchanges both look-alikes in 3.8% of synthetic pairs and gets one wrong in 7.5%; HiPer-style map 10.3% and 4.2% | `python scripts/exchange.py ...` | `runs/v3_facts/exchange_synthetic.txt` |
| The API answers exactly as a replay from nothing and refuses a box from later than the question | `uv run pytest tests/test_serve.py` | CI log |
| *The rows below are about the first version (`freeze-v2`) unless they say otherwise* | | |
| Earlier answers do not change when only future frames are changed, shuffled or deleted | `uv run pytest tests/test_causality.py` | CI log |
| No answer cites a frame later than its query | `uv run psm run ...` (fails otherwise) | `runs/phase4_3rscan_dev/run.json` |
| One query replayed alone gives the same answer as the full run | `uv run psm explain QUERY_ID ...` | `tests/test_causality.py` |
| Results of all systems on 16 synthetic development rooms | `uv run psm run ...`, `psm score ...` | `runs/phase4_synthetic_dev/table.md` |
| Results of all systems on 12 real development rooms | same, with `configs/3rscan_dev.yaml` | `runs/phase4_3rscan_dev/table.md` |
| On real development rooms, each decided by values fitted on the others, our method answers 35.4% of queries at 89.8% accuracy | `bash scripts/development_tables.sh 3rscan` | `runs/phase4_3rscan_leave_one_out/table.md` |
| On real development rooms, at 80% coverage, our method is 6.9 points (3.8 to 10.6) above a HiPer-style map, 13.5 (9.7 to 17.2) above a ConceptGraphs-style map and 28.0 (22.6 to 32.8) above last-sighting. Ours knows that a visit is still, the others do not (next row). On synthetic rooms there is no clear difference from the HiPer-style map | `bash scripts/development_tables.sh 3rscan` | `runs/phase4_facts/compare_3rscan.txt`, `compare_synthetic.txt` |
| Without that knowledge the lead on real development rooms is 2.3 points (-1.4 to 5.6) over the HiPer-style map and 23.3 (18.4 to 27.6) over last-sighting | `python report/told.py ...`, then `scripts/compare_systems.py ... ours_not_told` | `runs/phase5_facts/not_told_3rscan.txt` |
| On synthetic questions about moved objects ours is 13.2 points (5.4 to 20.3) below the HiPer-style map at 80% coverage | `python report/extra.py tables ...` | `runs/phase5_facts/extra_synthetic.txt` |
| **Held-out synthetic rooms**, 16, run once with tag `freeze-v2`: ours answers 59.5% of the questions at 86.3% accuracy | `bash scripts/heldout_run.sh synthetic` (refuses a second run) | `runs/heldout_synthetic/table.md` |
| There, at 80% coverage, ours is 12.5 points (7.7 to 18.1) above last-sighting and level with the HiPer-style map (74.6% each, difference -3.5 to 2.7) | same | `runs/heldout_synthetic/compare.txt` |
| There, on questions about moved objects, ours is 7.9 points (0.9 to 16.4) below the HiPer-style map | `bash report/heldout_extra.sh synthetic` | `runs/heldout_synthetic_extra/extra.txt` |
| **Held-out real rooms**, 20, run once with tag `freeze-v2`: ours answers 37.4% of the questions at 89.5% accuracy and leaves 48.9% of the answerable ones unanswered | `bash scripts/heldout_run.sh 3rscan` (refuses a second run) | `runs/heldout_3rscan/table.md` |
| There, at 80% coverage, ours has 79.1%: 25.9 points (21.3 to 30.8) above last-sighting, 7.8 (4.3 to 11.7) above the ConceptGraphs-style map and 3.0 (0.5 to 5.7) above the HiPer-style map. Never quoted without the next row | same | `runs/heldout_3rscan/compare.txt` |
| There, without knowing that a visit is still, ours is 0.5 points (-2.8 to 3.7) above the HiPer-style map, which may be nothing, and 23.4 (18.6 to 28.1) above last-sighting | `bash report/heldout_extra.sh 3rscan` | `runs/heldout_3rscan_extra/compare_not_told.txt` |
| 2.9% of the held-out real boxes show something more than 0.5 m from their object; 31 of 1,200 questions use one | `python report/box_check.py data/3rscan/heldout` | `runs/heldout_3rscan_extra/boxes.txt` |
| When our method calls a place "seen empty", the object is there in 3 of 17 recorded real cases and 0 of 48 synthetic ones; it then gives no left/right answer (0 of 23, 0 of 64) | `python report/places.py CONFIG DATA_DIR RUN_DIR` | `runs/heldout_3rscan_extra/places.txt`, `runs/heldout_synthetic_extra/places.txt` |
| Knowing the true class of every object adds 1.2 points at 80% coverage on real development rooms (-2.4 to 5.4), in this design | `python report/feature_ceiling.py` | `runs/phase5_facts/feature_ceiling.txt` |
| Finding the explanations for one object takes a median of 12 to 24 ms with 85 to 93 remembered places, slowest 283 ms; times are rough | `python report/scaling.py configs/3rscan_dev.yaml data/3rscan/dev` | `runs/phase5_facts/scaling_3rscan.txt` |
| Earlier answers on real rooms are the same when later frames are removed or replaced by nonsense | `uv run pytest tests/test_causality_real.py` (needs 3RScan) | the test; skipped in CI |
| Answered from the pictures by Claude, blind to the labels and not by a person, 26 of 29 synthetic and 10 of 10 real questions agree with the label on whether they can be answered | `python report/hand_check/compare.py` (needs the rooms) | `report/hand_check/result.txt` |
| Whether a question counts as answerable depends only on what the pictures up to then show | `uv run pytest tests/test_labels.py` | CI log; on all 1,680 development and 2,160 held-out questions where the rooms are present |
| Correcting one label rule after the first freeze changed 7 of 960 synthetic development labels, no real one, and no answer | `python report/label_change.py runs/phase4_synthetic_leave_one_out` | `runs/phase5_facts/label_change.txt` |
| The results tables follow from the committed per-question records | `python report/records.py check` | CI log |
| After a new visit our method exchanges both look-alikes in 2.6% of synthetic pairs, the HiPer-style map in 10.8%; one wrong link happens in 17.0% and 2.1% | `python scripts/exchange.py ...` | `runs/phase4_facts/exchange_synthetic.txt` |
| Calibration and the answerability rule each improve accuracy at 80% coverage on real rooms, calibration by ordering questions of different types and not within a type; keeping several explanations and checking for empty places are not shown to | same | `runs/phase4_facts/ablation_3rscan.txt` |
| New frames overturn an earlier wrong match, and the old question keeps its old answer | `uv run psm overturn` | `data_small/overturned/`, `tests/test_overturn.py` |
| Every setting for the held-out rooms equals the development one | `uv run pytest tests/test_frozen.py` | CI log |
| 95.9% of real boxes with depth are grouped with the right object | `python scripts/check_memory.py configs/3rscan_dev.yaml data/3rscan/dev` | `runs/phase3_facts/memory_3rscan.txt` |
| The released Living Scenes matcher reproduces Table 2: 88.75% instance recall, and all three scene-level numbers | `repro/living_scenes/flyingshapes.py`, then `flyingshapes_check.py` | `runs/repro_flyingshapes/output.txt`, `check.txt` |
| On real validation rooms the released Living Scenes matcher pairs 38 of 143 objects that the later visit does not offer; 53 of the 137 it leaves unmatched are still in the later scan | `repro/living_scenes/score.py` (README there) | `runs/repro_3rscan/output.txt` |
| "Seen empty" is wrong for 3 of 966 places that had not changed, on real rooms | `python scripts/check_seen_empty.py data/3rscan/dev` | `runs/phase2_3rscan_facts/seen_empty.txt` |
| With perfect identity, 37% of real "last seen" positions are within 0.25 m of the object's centre | `python scripts/check_position_ceiling.py data/3rscan/dev` | `runs/phase2_3rscan_facts/ceiling_3rscan.txt` |
| The small replay reproduces the committed answers exactly | `uv run psm replay --small` | CI log |
