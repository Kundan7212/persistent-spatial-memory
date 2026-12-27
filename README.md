# Persistent spatial memory

Recognises objects across visits to a room, remembers where each was last seen, and answers using only what the camera had seen by the time of the question. If the frames cannot settle it, the answer is "unknown".

**Status: Phase 5, settings frozen by the tag `freeze-v2`.** Our method, both required baselines and two stronger comparison methods answer all three questions on synthetic and real development rooms, with calibrated confidence. The held-out test on synthetic rooms has been run, once (`runs/heldout_synthetic/table.md`). The real held-out rooms have not been opened yet.

## Try it (CPU, no weights, no download)

```
pip install uv
uv sync --locked
uv run psm replay --small
uv run pytest
```

`replay --small` reruns a small committed clip and fails unless every answer and the results table match the committed ones.

## See it change its mind

```
uv run psm overturn
```

New frames overturn a match the method was 97% sure of. Asking the old question at its old time still gives the old answer. Explained in `data_small/overturned/README.md`.

## Check the results tables without 3RScan

```
uv run python report/records.py check
```

Writes the results table of each main run again from the committed per-question records, intervals included, and compares (`runs/*/queries.jsonl`, `predictions_*.jsonl`, `judged.jsonl`). `uv run python report/build.py` builds the report from the same files.

## Regenerate the synthetic development results (about 2 minutes)

```
uv run psm all --config configs/synthetic_dev.yaml --data data/synthetic/dev --out runs/my_run
```

## Real rooms (needs 3RScan access; 2.5 GB download, then about 15 minutes)

Put `3RScan.json` in `data/3rscan/meta/`, then:

```
python scripts/download_3rscan.py dev
uv run psm all --config configs/3rscan_dev.yaml --data data/3rscan/dev --out runs/my_real_run
```

## Look at one query

```
uv run psm explain syn_dev_00_q006 --data data/synthetic/dev --run runs/my_run
```

`psm explain` answers the query again from nothing, checks it against the saved answer, and draws the frames it relied on in `runs/explain/`.

`psm disagreements` and `psm failures` list cases chosen by fixed rules, with their frames. `scripts/development_tables.sh` rebuilds every development table.

## Where things are

| Path | What |
|---|---|
| `src/psm/store.py` | The only way to read observations: `AsOfStore.view(t)` |
| `src/psm/perception.py` | Box and depth to a position and simple descriptors |
| `src/psm/baselines/` | `latest_view` and `last_sighting` |
| `src/psm/rivals.py` | Two more comparison methods, in the style of ConceptGraphs and HiPer |
| `src/psm/memory/` | Our method: `stays.py` groups boxes, `identity.py` keeps several explanations, `system.py` answers |
| `src/psm/visibility.py` | Was a remembered place seen empty? |
| `src/psm/calibrate.py` | Confidence to chance of being right, and to "unknown" |
| `configs/frozen.yaml` | Position tolerance and confidence thresholds fixed before the final test |
| `configs/identity_*.json`, `configs/decision_*.json` | Fitted values, written by `scripts/fit_identity.py` and `scripts/fit_decision.py` |
| `src/psm/eval/` | Labels, scorer, tables. The only code that reads ground truth |
| `src/psm/synthetic/` | Synthetic rooms |
| `src/psm/threerscan.py` | Turns 3RScan rooms into the same format |
| `repro/living_scenes/` | Reproduction of a published matcher, and our diagnostic |
| `splits/` | 3RScan rooms for development, reproduction and the final test |
| `docs/EVAL_PROTOCOL.md` | What counts as correct, and what counts as answerable |

3RScan data is not included and may not be redistributed. Accept its terms, then use `scripts/download_3rscan.py`.
