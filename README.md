# Persistent spatial memory

Recognises objects across visits to a room, remembers where each was last seen, and answers using only what the camera had seen by the time of the question. If the frames cannot settle it, the answer is "unknown".

Two versions, each frozen by a tag and tested once on rooms nobody had used before. The first test (`freeze-v2`) showed that a simpler map was better at objects that had been moved. The second version (`freeze-v3`) repairs that.

| Right answers when 80% of the questions must be answered | Second version, real rooms | Second version, synthetic | First version, real rooms | First version, synthetic |
|---|---|---|---|---|
| Ours | **81.1%** | **81.8%** | 79.1% | 74.6% |
| Map built from HiPer's published rules | 77.7% | 74.9% | 76.0% | 74.6% |
| Map built from ConceptGraphs' published rules | 68.1% | 75.4% | 71.2% | 73.2% |
| Last sighting (required baseline) | 53.0% | 65.9% | 53.1% | 62.1% |
| Latest view (required baseline) | not reached | not reached | not reached | not reached |

The columns come from different rooms and may not be subtracted from each other. On real rooms only ours is told that nothing moves during a visit. Without that, the second version is still 3.1 points (1.0 to 5.6) ahead of the HiPer-style map; the first was level with it. Tables: `runs/heldout_*/table.md`. Reading and limits: `docs/DECISIONS.md` D36, D44 and D45, `docs/LIMITATIONS.md`.

The real boxes come from 3RScan's labels, with noise added. With the boxes of a real detector (OWLv2, development rooms) ours falls from 82.1% to 64.2%, and its lead over the HiPer-style map is no longer clear (3.8 points, -1.4 to 8.3). Why, and what helps: D43.

## Try it (CPU, no weights, no download)

```
pip install uv
uv sync --locked
uv run psm replay --small
uv run pytest
```

`replay --small` reruns a small committed clip and fails unless every answer and the results table match the committed ones.

## Ask it yourself

```
uv run psm serve
```

Open http://127.0.0.1:8000. Choose a moment with the slider, click two boxes, and ask. The page shows the answer, how sure it is, why, and the frames it rests on. A box from later than the chosen moment is refused. The same over HTTP:

```
curl -s http://127.0.0.1:8000/rooms/syn_dev_00/frames?t=2
curl -s http://127.0.0.1:8000/ask -d '{"room": "syn_dev_00", "type": "last_seen", "t": 1011, "box_a": {"frame_id": "syn_dev_00_v0_0000", "box_id": "b718"}}'
```

Any other data folder: `--config CONFIG --data DATA_DIR`. All addresses are listed in `src/psm/serve.py`. It has no login and listens on this computer only.

## See it change its mind

```
uv run psm overturn
```

New frames overturn a match the method was 98% sure of. Asking the old question at its old time still gives the old answer. Explained in `data_small/overturned/README.md`.

## Look at one query (no download needed)

```
uv run psm explain syn_dev_00_q015 --data data_small --run data_small/expected
uv run python report/viewer.py
```

`psm explain` answers the query again from nothing, checks it against the saved answer, and draws the frames it relied on in `runs/explain/`.

`report/viewer.py` writes two pages to the same folder: this query and the overturned match. Open them in a browser. A slider steps through the frames. The page shows the answer after each one, its evidence, and what is remembered. For any other query: `uv run python report/viewer.py CONFIG DATA_DIR QUERY_ID`.

![B was seen in the first visit. Its place has since been seen empty, so the answer is "unknown"](report/figures/viewer.png)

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
| `src/psm/serve.py` | The HTTP API and its page |
| `src/psm/calibrate.py` | Confidence to chance of being right, and to "unknown" |
| `configs/frozen.yaml` | Position tolerance and confidence thresholds fixed before the final test |
| `configs/identity_*.json`, `configs/decision_*.json` | Fitted values, written by `scripts/fit_identity.py` and `scripts/fit_decision.py` |
| `src/psm/eval/` | Labels, scorer, tables. The only code that reads ground truth |
| `src/psm/synthetic/` | Synthetic rooms |
| `src/psm/threerscan.py` | Turns 3RScan rooms into the same format |
| `report/` | Builds the report, checks the records, and the viewer |
| `repro/living_scenes/` | Reproduction of a published matcher, and our diagnostic |
| `splits/` | 3RScan rooms for development, reproduction and the final test |
| `docs/EVAL_PROTOCOL.md` | What counts as correct, and what counts as answerable |

3RScan data is not included and may not be redistributed. Accept its terms, then use `scripts/download_3rscan.py`.
