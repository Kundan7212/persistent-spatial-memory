# Persistent spatial memory

Recognises objects across visits to a room, remembers where each was last seen, and answers using only what the camera had seen by the time of the question. If the frames cannot settle it, the answer is "unknown".

**Status: Phase 1.** Data format, causal store, synthetic rooms, labels, scorer and the two required baselines. Our own method is not built yet.

## Try it (CPU, no weights, no download)

```
pip install uv
uv sync --locked
uv run psm replay --small
uv run pytest
```

`replay --small` reruns a small committed clip and fails unless every answer and the results table match the committed ones.

## Regenerate the synthetic development results (about 2 minutes)

```
uv run psm all --config configs/synthetic_dev.yaml --data data/synthetic/dev --out runs/my_run
```

## Look at one query

```
uv run psm explain syn_dev_00_q006 --data data/synthetic/dev --run runs/my_run
```

This answers the query again from nothing, checks it against the saved answer, and draws the frames it relied on in `runs/explain/`.

## Where things are

| Path | What |
|---|---|
| `src/psm/store.py` | The only way to read observations: `AsOfStore.view(t)` |
| `src/psm/perception.py` | Box and depth to a position and simple descriptors |
| `src/psm/baselines/` | `latest_view` and `last_sighting` |
| `src/psm/eval/` | Labels, scorer, tables. The only code that reads ground truth |
| `src/psm/synthetic/` | Synthetic rooms |
| `splits/` | 3RScan rooms for development, reproduction and the final test |
| `docs/EVAL_PROTOCOL.md` | What counts as correct, and what counts as answerable |

3RScan data is not included and may not be redistributed. Accept its terms, then use `scripts/download_3rscan.py`.
