# Persistent spatial memory

A camera visits a room several times. This system recognises objects across visits, remembers where each was last seen, and answers questions using only what the camera had seen by then. If the frames cannot settle a question, the answer is "unknown".

**Report:** [report/report.pdf](report/report.pdf), 25 pages, of which 6 are appendices; the first page holds the task and the main result.

![The answer to "do these boxes show the same object?" goes from "same" to "unknown" to "different" as new frames come in](report/figures/overturn.gif)

*New frames overturn a match the method was 98% sure of. Asked again for the earlier moment, it still gives the old answer: later frames never change it. Synthetic clip, found by search and not staged; run it with `uv run psm overturn`.*

## Results

Final test of the submitted version, run once in rooms no version had used before. Every system must answer the 80% of the questions it is surest of; the table shows how many of these answers are right.

| | Real rooms (20 from 3RScan, 1,200 questions) | Ours ahead, points | Synthetic rooms (16, 960 questions) | Ours ahead, points |
|---|---|---|---|---|
| **Ours** | **81.1%** | | **81.8%** | |
| Map built from HiPer's published rules | 77.7% | 3.4 (1.2 to 5.9) | 74.9% | 6.9 (1.3 to 11.6) |
| Map built from ConceptGraphs' published rules | 68.1% | 13.0 (8.2 to 17.7) | 75.4% | 6.4 (1.6 to 10.9) |
| Last sighting (required baseline) | 53.0% | 28.1 (23.0 to 33.4) | 65.9% | 15.9 (9.6 to 21.2) |
| Latest view (required baseline) | 80% not reached | | 80% not reached | |

In brackets: 95% intervals over rooms. The two maps are not those systems, only built after their published rules.

**Read these with it:**

- On real rooms only ours is told that nothing moves during a visit. Without that it is 3.1 points (1.0 to 5.6) ahead of the HiPer-style map.
- Learned features do not close the gap. With DINOv2 instead of colours, on development rooms, that map does not gain measurably, and ours, without them, stays 6.9 points (2.3 to 10.1) ahead. With both advantages taken away at once the lead is not certain: 4.0 points (-1.0 to 8.7).
- This is the second version. The first was tested once on other rooms: 79.1% real and 74.6% synthetic, against 76.0% and 74.6% for the HiPer-style map, and in synthetic rooms it was clearly worse on moved objects. The cause was found on development rooms, repaired, and tested once on new rooms. The two tests may not be subtracted from each other.
- **Main weakness:** "left or right" is answered too boldly. One confidence threshold serves all types of question. On synthetic rooms only 72.4% of the "left or right" answers are right, although 90% was asked for over all types together. One threshold per type would repair that only in part.
- **Not solved:** the real boxes come from 3RScan's labels, with errors added. With the boxes of a real detector (OWLv2, development rooms) ours falls from 82.1% to 64.2%, and its lead is no longer clear.

More limits: `docs/LIMITATIONS.md`. Every claim with its command and file: `docs/CLAIMS.md`.

## How it works

![Architecture: frames enter through a door that lets nothing later than the question pass; one row of boxes asks who an object is, the other where it is; both meet in the answer](report/figures/architecture.png)

- **Matching space: no learned embedding.** Two identical bins look the same to any network. So every place where something stood is described by what can be measured: its surface, size, height, 29 colour shares, and whether it was seen empty later. Weighted sums of the differences give the odds that two places show one object. On real development rooms, a pair of one object beats a pair of two look-alikes 65% of the time by colours, 70% by learned features (DINOv2), and 89% by all evidence.
- **Explanations.** Pairs can contradict each other, so the 100 best ways to sort all places into objects are weighed against each other, again for every question. New frames can overturn a match; old answers stay as they were.
- **Spatial reasoning.** A place is *in view now*, *remembered*, or *seen empty*, and it counts as empty only if later depth passed through it. A bin found where A stood makes it unlikely that the one across the room is A.

The report draws each of these with the real numbers of one example (section 4).

## Ten minutes for a reviewer

Runs on a laptop CPU. No weights, no download beyond the pinned packages.

```
pip install uv
uv sync --locked
uv run psm replay --small
uv run psm explain syn_dev_00_q015 --data data_small --run data_small/expected
uv run psm overturn
uv run python report/records.py check
uv run psm serve
```

| Asked for | Where to look | Command above |
|---|---|---|
| **Research depth:** the reproduced result informs a design decision or exposes a limitation | Report, section 2; `repro/living_scenes/README.md` | |
| **System design:** a remembered position is not a current one | Report, sections 4 and 5; every answer says "in view now", "remembered" or "seen empty" | `psm explain`, `psm serve` |
| **Evaluation rigor:** ambiguous cases, held-out rooms, accuracy with coverage | Report, sections 5, 6 and 8; `docs/EVAL_PROTOCOL.md`; `runs/heldout_v3_*/table.md` | `records.py check` writes the tables again from the saved answers |
| **Reproducibility:** replay a query, inspect its evidence, regenerate the table | `runs/explain/` after `psm explain` | `psm replay --small`, `psm explain`, `records.py check` |
| An answer never cites a future frame | Report, section 7; `src/psm/store.py`; `tests/test_causality.py` | `uv run pytest tests/test_causality.py` |
| **Bonus:** exchanged look-alikes; new evidence overturns a match | Report, section 9 | `psm overturn` |

`replay --small` reruns a small committed clip and fails unless every answer and the results table match the committed ones. `psm explain` answers one question again from nothing, checks it against the saved answer, and draws the frames it relied on.

## Ask it yourself

`uv run psm serve`, then open http://127.0.0.1:8000. Choose a moment with the slider, click two boxes, and ask. The page shows the answer, how sure it is, why, and the frames it rests on. A box from later than the chosen moment is refused.

![The page: a frame with boxes, the question, and the answer “left” with 97% and three evidence frames](report/figures/serve.png)

The picture shows the example of the report's first page, in the synthetic room `syn_dev_06`: the barrel seen in the first visit is the left one of the two. The same over HTTP:

```
curl -s http://127.0.0.1:8000/rooms/syn_dev_00/frames?t=2
curl -s http://127.0.0.1:8000/ask -d '{"room": "syn_dev_00", "type": "last_seen", "t": 1011, "box_a": {"frame_id": "syn_dev_00_v0_0000", "box_id": "b718"}}'
```

Any other data folder: `--config CONFIG --data DATA_DIR`. All addresses are listed in `src/psm/serve.py`. It has no login and listens on this computer only.

## Watch one answer over time

`uv run python report/viewer.py` writes two pages to `runs/explain/`: the question above and the overturned match. A slider steps through the frames; the page shows the answer after each one, its evidence, and what is remembered. For any other question: `uv run python report/viewer.py CONFIG DATA_DIR QUERY_ID`.

![At the time of the question A and B are only remembered, so the answer is "unknown". The grey part of the curve comes from later frames, which the answer may not use](report/figures/viewer.png)

*At the time of the question both places are only remembered, so the answer is "unknown". The grey part shows what later frames would have added; the answer may not use them.*

## Check the results tables without 3RScan

`uv run python report/records.py check` writes the results table of each main run again from the committed per-question records, intervals included, and compares (`runs/*/queries.jsonl`, `predictions_*.jsonl`, `judged.jsonl`). `uv run python report/build.py` builds the report from the same files, into `report/out/`. `uv run pytest` runs all tests.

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

`psm disagreements` and `psm failures` list cases chosen by fixed rules, with their frames. `scripts/development_tables.sh` made the frozen settings and the first development tables; `report/left_out_again.sh` makes the development tables of the report.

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
| `src/psm/eval/` | Labels, scorer, tables. The only part of the system that reads ground truth |
| `src/psm/synthetic/` | Synthetic rooms |
| `src/psm/threerscan.py` | Turns 3RScan rooms into the same format |
| `report/` | Builds the report and its drawings, checks the records, and the viewer |
| `repro/living_scenes/` | Reproduction of a published matcher, and our diagnostic |
| `splits/` | 3RScan rooms for development, reproduction and the final test |
| `docs/EVAL_PROTOCOL.md` | What counts as correct, and what counts as answerable |

3RScan data is not included and may not be redistributed. Accept its terms, then use `scripts/download_3rscan.py`.
