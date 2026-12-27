# Claims

| Claim | Command | Evidence |
|---|---|---|
| Earlier answers do not change when only future frames are changed, shuffled or deleted | `uv run pytest tests/test_causality.py` | CI log |
| No answer cites a frame later than its query | `uv run psm run ...` (fails otherwise) | `runs/phase4_3rscan_dev/run.json` |
| One query replayed alone gives the same answer as the full run | `uv run psm explain QUERY_ID ...` | `tests/test_causality.py` |
| Results of all systems on 16 synthetic development rooms | `uv run psm run ...`, `psm score ...` | `runs/phase4_synthetic_dev/table.md` |
| Results of all systems on 12 real development rooms | same, with `configs/3rscan_dev.yaml` | `runs/phase4_3rscan_dev/table.md` |
| On real development rooms, each decided by values fitted on the others, our method answers 35.4% of queries at 89.8% accuracy | `bash scripts/development_tables.sh 3rscan` | `runs/phase4_3rscan_leave_one_out/table.md` |
| On real development rooms, at 80% coverage, our method is 6.9 points (3.8 to 10.6) above a HiPer-style map, 13.5 (9.7 to 17.2) above a ConceptGraphs-style map and 28.0 (22.6 to 32.8) above last-sighting. On synthetic rooms there is no clear difference from the HiPer-style map | `bash scripts/development_tables.sh 3rscan` | `runs/phase4_facts/compare_3rscan.txt`, `compare_synthetic.txt` |
| After a new visit our method exchanges both look-alikes in 2.6% of synthetic pairs, the HiPer-style map in 10.8%; one wrong link happens in 17.0% and 2.1% | `python scripts/exchange.py ...` | `runs/phase4_facts/exchange_synthetic.txt` |
| Calibration and the answerability rule each improve accuracy at 80% coverage on real rooms; keeping several explanations and checking for empty places are not shown to | same | `runs/phase4_facts/ablation_3rscan.txt` |
| New frames overturn an earlier wrong match, and the old question keeps its old answer | `uv run psm overturn` | `data_small/overturned/`, `tests/test_overturn.py` |
| Every setting for the held-out rooms equals the development one | `uv run pytest tests/test_frozen.py` | CI log |
| 95.9% of real boxes with depth are grouped with the right object | `python scripts/check_memory.py configs/3rscan_dev.yaml data/3rscan/dev` | `runs/phase3_facts/memory_3rscan.txt` |
| The released Living Scenes matcher reproduces Table 2: 88.75% instance recall, and all three scene-level numbers | `repro/living_scenes/flyingshapes.py`, then `flyingshapes_check.py` | `runs/repro_flyingshapes/output.txt`, `check.txt` |
| On real validation rooms the released Living Scenes matcher pairs 38 of 143 objects that the later visit does not offer; 53 of the 137 it leaves unmatched are still in the later scan | `repro/living_scenes/score.py` (README there) | `runs/repro_3rscan/output.txt` |
| "Seen empty" is wrong for 3 of 966 places that had not changed, on real rooms | `python scripts/check_seen_empty.py data/3rscan/dev` | `runs/phase2_3rscan_facts/seen_empty.txt` |
| With perfect identity, 37% of real "last seen" positions are within 0.25 m of the object's centre | `python scripts/check_position_ceiling.py data/3rscan/dev` | `runs/phase2_3rscan_facts/ceiling_3rscan.txt` |
| The small replay reproduces the committed answers exactly | `uv run psm replay --small` | CI log |
