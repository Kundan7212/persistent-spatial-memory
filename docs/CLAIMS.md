# Claims

| Claim | Command | Evidence |
|---|---|---|
| Earlier answers do not change when only future frames are changed, shuffled or deleted | `uv run pytest tests/test_causality.py` | CI log |
| No answer cites a frame later than its query | `uv run psm run ...` (fails otherwise) | `runs/phase1_synthetic_dev/run.json` |
| One query replayed alone gives the same answer as the full run | `uv run psm explain QUERY_ID ...` | `tests/test_causality.py` |
| Baseline results on 16 synthetic development rooms | `uv run psm score ...` | `runs/phase1_synthetic_dev/table.md` |
| The small replay reproduces the committed answers exactly | `uv run psm replay --small` | CI log |
