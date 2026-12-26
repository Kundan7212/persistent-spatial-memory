# Claims

| Claim | Command | Evidence |
|---|---|---|
| Earlier answers do not change when only future frames are changed, shuffled or deleted | `uv run pytest tests/test_causality.py` | CI log |
| No answer cites a frame later than its query | `uv run psm run ...` (fails otherwise) | `runs/phase1_synthetic_dev/run.json` |
| One query replayed alone gives the same answer as the full run | `uv run psm explain QUERY_ID ...` | `tests/test_causality.py` |
| Baseline results on 16 synthetic development rooms | `uv run psm score ...` | `runs/phase1_synthetic_dev/table.md` |
| Baseline results on 12 real development rooms | `uv run psm score --config configs/3rscan_dev.yaml ...` | `runs/phase2_3rscan_dev/table.md` |
| The released Living Scenes matcher reproduces Table 2: 88.75% instance recall, and all three scene-level numbers | `repro/living_scenes/flyingshapes.py`, then `flyingshapes_check.py` | `runs/repro_flyingshapes/output.txt`, `check.txt` |
| On real validation rooms the released Living Scenes matcher pairs 38 of 143 objects that the later visit does not offer; 53 of the 137 it leaves unmatched are still in the later scan | `repro/living_scenes/score.py` (README there) | `runs/repro_3rscan/output.txt` |
| "Seen empty" is wrong for 3 of 966 places that had not changed, on real rooms | `python scripts/check_seen_empty.py data/3rscan/dev` | `runs/phase2_3rscan_facts/seen_empty.txt` |
| With perfect identity, 37% of real "last seen" positions are within 0.25 m of the object's centre | `python scripts/check_position_ceiling.py data/3rscan/dev` | `runs/phase2_3rscan_facts/ceiling_3rscan.txt` |
| The small replay reproduces the committed answers exactly | `uv run psm replay --small` | CI log |
