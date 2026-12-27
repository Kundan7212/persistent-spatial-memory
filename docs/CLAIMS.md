# Claims

| Claim | Command | Evidence |
|---|---|---|
| Earlier answers do not change when only future frames are changed, shuffled or deleted | `uv run pytest tests/test_causality.py` | CI log |
| No answer cites a frame later than its query | `uv run psm run ...` (fails otherwise) | `runs/phase3_3rscan_dev/run.json` |
| One query replayed alone gives the same answer as the full run | `uv run psm explain QUERY_ID ...` | `tests/test_causality.py` |
| Results of all systems on 16 synthetic development rooms | `uv run psm run ...`, `psm score ...` | `runs/phase3_synthetic_dev/table.md` |
| Results of all systems on 12 real development rooms | same, with `configs/3rscan_dev.yaml` | `runs/phase3_3rscan_dev/table.md` |
| With each real room left out of the weight fitting, our method answers 52.6% of queries at 85.8% accuracy; last-sighting answers 41.7% at 45.3% | `python scripts/leave_one_room_out.py ...` | `runs/phase3_3rscan_leave_one_out/table.md` |
| On real development rooms our method is 5.6 points (1.6 to 9.4) above a HiPer-style map and 9.0 (4.5 to 13.5) above a ConceptGraphs-style map at 80% coverage. On synthetic rooms there is no clear difference from the HiPer-style map | `python scripts/compare_systems.py ... ours` | `runs/phase3_rivals/compare_3rscan.txt`, `compare_synthetic.txt` |
| 95.9% of real boxes with depth are grouped with the right object | `python scripts/check_memory.py configs/3rscan_dev.yaml data/3rscan/dev` | `runs/phase3_facts/memory_3rscan.txt` |
| The released Living Scenes matcher reproduces Table 2: 88.75% instance recall, and all three scene-level numbers | `repro/living_scenes/flyingshapes.py`, then `flyingshapes_check.py` | `runs/repro_flyingshapes/output.txt`, `check.txt` |
| On real validation rooms the released Living Scenes matcher pairs 38 of 143 objects that the later visit does not offer; 53 of the 137 it leaves unmatched are still in the later scan | `repro/living_scenes/score.py` (README there) | `runs/repro_3rscan/output.txt` |
| "Seen empty" is wrong for 3 of 966 places that had not changed, on real rooms | `python scripts/check_seen_empty.py data/3rscan/dev` | `runs/phase2_3rscan_facts/seen_empty.txt` |
| With perfect identity, 37% of real "last seen" positions are within 0.25 m of the object's centre | `python scripts/check_position_ceiling.py data/3rscan/dev` | `runs/phase2_3rscan_facts/ceiling_3rscan.txt` |
| The small replay reproduces the committed answers exactly | `uv run psm replay --small` | CI log |
