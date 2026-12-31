# Persistent spatial memory (PSM)

A camera visits a room several times. This system recognises objects across visits, remembers where each was last seen, and answers questions using only what the camera had seen by then. If the frames cannot settle a question, the answer is "unknown".

- **Report:** [report/report.pdf](report/report.pdf), 15 pages, told in the order of the work; the first page holds the task, the idea and the main result.
- **Paper:** [ieee_paper/paper.pdf](ieee_paper/paper.pdf), the same work in 10 pages, in the form of an IEEE conference paper, with the formulas and the algorithm. Not submitted or reviewed.
- **Film:** [showcase/film.mp4](showcase/film.mp4), 2 minutes 23 seconds, no sound: a real robot, how a decision is taken, look-alikes, results and limits. More [clips and pictures](showcase/README.md).

![A robot's pictures of a kitchen counter on five visits, and beside them the counter from above with the place where the memory has the mug](showcase/robot_mug.webp)

*Real pictures. A robot passes the same kitchen counter five times in 17 minutes, and in between somebody moves things. After every picture the same question is asked: where was the mug last seen? Only the pictures up to then may be used. It finds the mug again in the sink, says "unknown" as long as it does not recognise it, takes a red bowl for it on the fourth visit, which is marked as wrong, and has the mug again at the end. [Full clip](showcase/robot_mug.mp4), [a second room, and every decision step by step](showcase/README.md). Pictures: Edith Langer, [ObChange](https://doi.org/10.48436/y3ggy-hxp10), CC BY 4.0; boxes, map and texts added.*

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

- **First on every type of question** at these 80% (same object, left or right, last seen), on real and on synthetic rooms.
- **Twice as many answers as the strongest rival** on real rooms, 54.8% of the questions against 26.2%, and more of them right: 89.2% against 86.3%.
- **Look-alikes:** after a new visit in real rooms it links 1.4% of the look-alike pairs wrongly, the rivals 23.5% and more.
- **Worse input costs little:** missed boxes, loose box edges, wrong poses and noisy depth cost at most 4.2 points (synthetic development rooms).
- **The lead was checked.** On real rooms only ours is told that nothing moves during a visit. Without that it is 3.1 points (1.0 to 5.6) ahead of the HiPer-style map. Learned features do not close the gap either: with DINOv2 instead of colours, on development rooms, that map does not gain measurably, and ours, without them, stays 6.9 points (2.3 to 10.1) ahead. With both advantages taken away at once the lead is not certain: 4.0 points (−1.0 to 8.7).

On the robot's recordings shown above, where most things are carried around, no system was best in both rooms. The counts, and what they taught, are under [limits and next steps](#limits-and-next-steps).

## How it works

![Architecture in seven steps. Posed pictures enter, those later than the question are locked out. Then: see, remember places, compare them, look again through old places, weigh up to 100 explanations, answer or say "unknown"](report/figures/architecture.png)

- **Matching space: no learned embedding.** Two identical bins look the same to any network. So every place where something stood is described by what can be measured: its surface, size, height, 29 colour shares, and whether it was seen empty later. Weighted sums of the differences give the odds that two places show one object. On real development rooms, a pair of one object beats a pair of two look-alikes 65% of the time by colours, 70% by learned features (DINOv2), and 89% by all evidence.

  ![Every place of the real kitchen as a small picture, places with similar colours close together; beside it, how often the best match is the same thing](showcase/robot_space.jpg)

  *The colours as a space, with the things of the real kitchen: the square roots of the 29 shares are a point, and the picture shows the plane that keeps most of their spread. The red mug, bowl and plate cannot be told apart by colour alone. Right: how often the best match is the right one. The submitted weights fail there, and a learned look would find most (see Limits and next steps).*
- **Explanations.** Pairs can contradict each other, so the 100 best ways to sort all places into objects are weighed against each other, again for every question. New frames can overturn a match; old answers stay as they were. This helps most with look-alikes: with only the best explanation, 29.6% of the pairs in synthetic development rooms would be linked wrongly, not 11.3%.
- **Spatial reasoning.** A place is *in view now*, *remembered*, or *seen empty*, and it counts as empty only if later depth passed through it. A bin found where A stood makes it unlikely that the one across the room is A.

The report (section 4) and the paper draw each of these with the real numbers of one example.

## Limits and next steps

| Limit | What was measured | Next step |
|---|---|---|
| The real boxes come from 3RScan's labels, with errors added | With the boxes of a real detector (OWLv2, development rooms) ours falls from 82.1% to 64.2%, and its lead is no longer certain. It takes a thing and a box on a part of it for two things | Outlines instead of boxes, and "A is a part of B" |
| One confidence threshold serves all types of question | "Left or right" gets the boldest answers: on synthetic rooms 72.4% of them are right, although 90% was asked for over all types together. One threshold per type would repair that only in part | Confidence in whether the frames can settle a question at all |
| The weights belong to a kind of room | The robot's rooms, below | Weights that follow how much is carried around, and a learned look as one more input |

**This is the second version.** The first was tested once on other rooms: 79.1% real and 74.6% synthetic, against 76.0% and 74.6% for the HiPer-style map, and in synthetic rooms it was clearly worse on moved objects. The cause was found on development rooms, repaired, and tested once on new rooms. The two tests may not be subtracted from each other.

**The robot's rooms.** Two rooms, 120 questions in each, run once with everything frozen. No system was best in both; ours was 8 and 5 answers behind the best. Best guesses that are right:

| | Kitchen | Living area | Kitchen, learned in the other room | Living area, learned in the other room |
|---|---|---|---|---|
| **Ours** | 76 | 72 | 87 | 80 |
| Map built from HiPer's published rules | 76 | 77 | 78 | 69 |
| Map built from ConceptGraphs' published rules | 73 | 62 | 71 | 64 |
| Last sighting | 84 | 60 | 84 | 60 |

In these rooms 77% of the places found in a later visit belong to something that has been moved. Where the method had learned its weights it is 13% (real) and 31% (synthetic). So it trusts nearness too much and links too many things. The last two columns were tried after the test, to find the cause: ours got its weights and the two maps got their settings from the other robot room, and nothing else changed (last sighting has nothing to learn). They point to the 25 weights and not to the way the method works. They are no test result, and two rooms allow no intervals.

A learned look would help there too. With DINOv2 as one more input, and weights from the other room, ours gets 94 and 84 and the HiPer-style map 94 and 78, also tried after the test. On 3RScan the same features had improved nothing, so the method was frozen without them. It is the first thing I would add now.

More limits: `docs/LIMITATIONS.md`. Every claim with its command and file: `docs/CLAIMS.md`.

## Ten minutes for a reviewer

Runs on a laptop CPU. No weights, no download beyond the pinned packages.

```
pip install uv
uv sync --locked
uv run psm replay --small
uv run python robot/replay.py
uv run psm explain syn_dev_00_q015 --data data_small --run data_small/expected
uv run psm overturn
uv run python report/records.py check
uv run psm serve
```

| Asked for | Where to look | Command above |
|---|---|---|
| **Research depth:** the reproduced result informs a design decision or exposes a limitation | Report, section 2; `repro/living_scenes/README.md` | |
| **System design:** a remembered position is not a current one | Report, sections 4 and 6; every answer says "in view now", "remembered" or "seen empty" | `psm explain`, `psm serve` |
| **Evaluation rigor:** ambiguous cases, held-out rooms, accuracy with coverage | Report, sections 3, 6, 7 and 8; `docs/EVAL_PROTOCOL.md`; `runs/heldout_v3_*/table.md` | `records.py check` writes the tables again from the saved answers |
| **Reproducibility:** replay a query, inspect its evidence, regenerate the table | `runs/explain/` after `psm explain` | `psm replay --small`, `robot/replay.py`, `psm explain`, `records.py check` |
| An answer never cites a future frame | Report, section 3; `src/psm/store.py`; `tests/test_causality.py` | `uv run pytest tests/test_causality.py` |
| **Bonus:** exchanged look-alikes; new evidence overturns a match | Report, section 9 | `psm overturn` |

`replay --small` reruns a small committed clip of a synthetic room and fails unless every answer and the results table match the committed ones; `robot/replay.py` does the same with a few pictures of the real kitchen. `psm explain` answers one question again from nothing, checks it against the saved answer, and draws the frames it relied on.

## Ask it yourself

`uv run psm serve`, then open http://127.0.0.1:8000. Choose a moment with the slider, click two boxes, and ask. The page shows the answer, how sure it is, why, and the frames it rests on. A box from later than the chosen moment is refused.

![The page: a frame with boxes, the question, and the answer “left” with 97% and three evidence frames](report/figures/serve.png)

The picture shows the example of the report's first page, in the synthetic room `syn_dev_06`: the barrel seen in the first visit is the left one of the two. The same over HTTP:

```
curl -s http://127.0.0.1:8000/rooms/syn_dev_00/frames?t=2
curl -s http://127.0.0.1:8000/ask -d '{"room": "syn_dev_00", "type": "last_seen", "t": 1011, "box_a": {"frame_id": "syn_dev_00_v0_0000", "box_id": "b718"}}'
```

The real kitchen: `uv run psm serve --config data_robot/config.yaml --data data_robot`. Any other data folder: `--config CONFIG --data DATA_DIR`. All addresses are listed in `src/psm/serve.py`. It has no login and listens on this computer only.

## Watch one answer over time

`uv run python report/viewer.py` writes two pages to `runs/explain/`: the question above and the overturned match. A slider steps through the frames; the page shows the answer after each one, its evidence, and what is remembered. For any other question: `uv run python report/viewer.py CONFIG DATA_DIR QUERY_ID`.

![At the time of the question A and B are only remembered, so the answer is "unknown". The grey part of the curve comes from later frames, which the answer may not use](report/figures/viewer.png)

*At the time of the question both places are only remembered, so the answer is "unknown". The grey part shows what later frames would have added; the answer may not use them.*

## Check the results tables without 3RScan

`uv run python report/records.py check` writes the results table of each main run again from the committed per-question records, intervals included, and compares (`runs/*/queries.jsonl`, `predictions_*.jsonl`, `judged.jsonl`). `uv run python report/build.py` builds the report from the same files, into `report/out/`, and `uv run python ieee_paper/make.py` the paper (needs LaTeX). `uv run pytest` runs all tests.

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

## Robot recordings (open licence; about 2.5 GB of traffic, 1.3 GB of disk, no GPU)

```
uv run python robot/fetch.py kitchen --labels scene2 scene3 scene4 scene5 scene6
uv run python robot/fetch.py kitchen scene2 scene3 scene4 scene5 scene6
```

The same for `living`. The whole recordings are 16 GB; the script takes three moments per second out of the middle of the compressed files, at the pace the server allows (some hours). Then `bash robot/run.sh rooms` and `bash robot/run.sh labels`; the second refuses to run again while its results are there.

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
| `ieee_paper/` | The paper: its text, and `make.py`, which takes every number and drawing from the saved results |
| `repro/living_scenes/` | Reproduction of a published matcher, and our diagnostic |
| `splits/` | 3RScan rooms for development, reproduction and the final test |
| `robot/` | The robot recordings: fetching, conversion, the test, clips and pictures |
| `data_robot/` | A few of these pictures, half size, to replay answers and to ask your own questions |
| `showcase/` | Clips and pictures to look at, with what each one shows |
| `docs/EVAL_PROTOCOL.md` | What counts as correct, and what counts as answerable |

3RScan data is not included and may not be redistributed. Accept its terms, then use `scripts/download_3rscan.py`. The robot pictures are from *ObChange* by Edith Langer, TU Wien ([doi 10.48436/y3ggy-hxp10](https://doi.org/10.48436/y3ggy-hxp10)), licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); thinned, made smaller, boxes and texts added.
