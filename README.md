<div align="center">

<img src="showcase/banner.jpg" width="100%" alt="Persistent spatial memory. One mug in five visits of a real robot. Final test in 20 real rooms, run once: 81.1% right at 80% coverage, 28.1 points more than last sighting, the required baseline. 1.4% of look-alike pairs linked wrongly after a new visit, last sighting 23.5%. No GPU.">

[![Automatic checks](https://github.com/Kundan7212/persistent-spatial-memory/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Kundan7212/persistent-spatial-memory/actions/workflows/ci.yml)
[![Python 3.12 or 3.13](https://img.shields.io/badge/Python-3.12_%7C_3.13-1758a6?logo=python&logoColor=white)](pyproject.toml)
[![Runs on a laptop CPU](https://img.shields.io/badge/runs_on-laptop_CPU-16805a)](#cost)
[![No neural network](https://img.shields.io/badge/neural_network-none-16805a)](#system-design)
[![36 unseen rooms, run once](https://img.shields.io/badge/final_test-36_unseen_rooms%2C_run_once-1758a6)](#evaluation-rigor)
[![No answer uses a later frame](https://img.shields.io/badge/later_frames_used-0-16805a)](#no-answer-uses-the-future)

**[Report (PDF, 15 pages)](report/report.pdf)** &nbsp;•&nbsp; [Film (2 min 38 s)](showcase/film.webp) &nbsp;•&nbsp; [The criteria](#the-criteria-one-by-one) &nbsp;•&nbsp; [Results](#evaluation-rigor) &nbsp;•&nbsp; [Run it](#reproducibility) &nbsp;•&nbsp; [Ask it yourself](#ask-it-yourself) &nbsp;•&nbsp; [Limits](#limits-and-next-steps)

</div>

A camera visits a room several times. In between, things are moved, taken away or added while nobody is looking. **PSM**, a persistent spatial memory, recognises objects across the visits, remembers where each was last seen, and answers from the pictures taken up to the moment of the question, never from later ones.

| You ask | It answers |
|---|---|
| Do these two boxes show the **same object**? | `same`, `different` or `unknown` |
| Is A **left or right** of B now, along the room's x-axis? | `left`, `right` or `unknown` |
| Where and when was A **last seen**? | a position, a time and a frame, or `unknown` |

Every answer comes with its confidence and the frames behind it. Where places are asked for, it also says whether each one is in view now, only remembered, or has been seen empty.

## On real pictures

![A robot's pictures of a kitchen counter on five visits, and beside them the counter from above with the place where the memory has the mug](showcase/robot_mug.webp)

*A robot passes the same kitchen counter five times in 17 minutes, and in between somebody moves things. After every picture the same question is asked: where was the mug last seen? It finds the mug again in the sink, says "unknown" as long as it does not recognise it, takes a red bowl for it on the fourth visit, which is marked as wrong, and has the mug again at the end. Nothing is staged. Pictures: Edith Langer, [ObChange](https://doi.org/10.48436/y3ggy-hxp10), CC BY 4.0; boxes, map and texts added.*

<table>
<tr>
<td width="33%"><a href="showcase/film.webp"><img src="showcase/film.jpg" alt="First picture of the film"></a></td>
<td width="33%"><a href="#watch-one-answer-over-time"><img src="showcase/replay_overturned.jpg" alt="A replay page: picture, answer, evidence, and the confidence over time"></a></td>
<td width="33%"><a href="#ask-it-yourself"><img src="showcase/robot_ask.jpg" alt="The page on which one clicks two boxes and asks"></a></td>
</tr>
<tr>
<td><b><a href="showcase/film.webp">The film</a></b><br>The whole project in 2 min 38 s, without sound.</td>
<td><b><a href="#watch-one-answer-over-time">Replays</a></b><br>Step through the pictures and watch one answer change.</td>
<td><b><a href="#ask-it-yourself">Your own questions</a></b><br>Choose a moment, click two boxes, ask.</td>
</tr>
</table>

**Three minutes?** The film. **Ten minutes?** The commands under [Reproducibility](#reproducibility). **An hour?** The [report](report/report.pdf). More clips and pictures, each with what it shows, are in [showcase/](showcase/README.md); after cloning, `showcase/index.html` has film, clips and replays on one page.

## The criteria, one by one

| Criterion | What you find here | See for yourself |
|---|---|---|
| **[Research depth](#research-depth)**<br>The reproduced result leads to a design decision | Table 2 of *Living Scenes* came out as published, to the last digit. The same matcher in real rooms then showed that "no match" does not mean "gone". Three rules of the design follow from that | [`repro/living_scenes/`](repro/living_scenes/README.md), [`docs/SURVEY.md`](docs/SURVEY.md), report section 2 |
| **[System design](#system-design)**<br>A remembered position is not a current one | Every answer about a place says which of the two it rests on. A place counts as empty only if later depth went through it | `uv run psm explain …`, [`src/psm/memory/`](src/psm/memory), report section 4 |
| **[Evaluation rigor](#evaluation-rigor)**<br>Hard cases and unseen rooms, accuracy with coverage | 36 rooms that no version had used, 2,160 questions, run once. Six systems on identical input, by question type, by hard case, and at equal coverage | `uv run python report/records.py check`, [`docs/EVAL_PROTOCOL.md`](docs/EVAL_PROTOCOL.md), report sections 3, 6, 7 and 8 |
| **[Reproducibility](#reproducibility)**<br>Replay a question, see its evidence, make the table again | One command for each, on a laptop CPU, each done in seconds. No weights, no data to download. The whole synthetic final test can be made again from nothing, and comes out as saved | `uv run psm replay --small`, `uv run python report/again.py`, report section 10 |
| **[Bonus](#bonus)**<br>Exchanged look-alikes, and a match that is overturned | After a new visit in real rooms 1.4% of the look-alike pairs are linked wrongly, with last sighting 23.5%. A wrong match held at 98% is taken back when new pictures come in | `uv run psm overturn`, report section 9 |

## Research depth

**A published result, reproduced.** [Living Scenes](https://arxiv.org/abs/2312.09138) (CVPR 2024) finds the same objects again in a later scan. Its released weights and matcher, on its full test set of 400 scan pairs:

<!--reproduced-->

| Living Scenes, Table 2 | Instance recall | Pairs ≥ 50% | Pairs ≥ 75% | Pairs ≥ 100% |
| --- | :-: | :-: | :-: | :-: |
| Published | 88.75% | 97.50% | 78.00% | 72.00% |
| **Reproduced here** | **88.75%** | **97.50%** | **78.00%** | **72.00%** |

<!--/reproduced-->

**The limit it exposed.** The paper takes an object without a match for "removed or added". That holds only if every visit sees everything. So I ran the same matcher on 19 real rooms and looked up what had become of each object, and built the findings into the design:

<!--rules-->

| What the experiment showed | The rule | In the method | What it is worth |
| --- | --- | --- | --- |
| 38 of 143 objects that were no longer offered were matched to another one | “New” is always an option | A cost for a new object, fitted on the real choice among all earlier places | +8.1 points (3.1 to 13.5) on synthetic development rooms |
| 53 of 137 objects without a match were still in the room | “No match” is not “removed” | Three states of a place: in view now, remembered, seen empty | 64.8% of the “remembered” places still hold their object (real rooms) |
| 61 of these 137 had stood where the camera did not look again | Only depth proves a place empty | Later pictures look through every old place | 0 of 4 and 0 of 16 places called “seen empty” still held their object (real, synthetic test); in the real rooms used before it was 4 of 27 |

<!--/rules-->

Before that I read 13 published systems at their source and compared what each does with an object that nobody is looking at: [`docs/SURVEY.md`](docs/SURVEY.md). To tell "I looked and it was empty" from "I did not look", and to decline an answer, are published ideas. What this work adds is that both are carried through to the answers, and measured.

## System design

![Architecture in seven steps. Posed pictures enter, those later than the question are locked out. Then: see, remember places, compare them, look again through old places, weigh up to 100 explanations, answer or say "unknown"](report/figures/architecture.png)

Boxes and depth become *places*: one surface, at one spot, in one visit. Places are compared. An explanation sorts those that matter for the question into objects; the 100 best are weighed against each other, and the answer follows from them, or "unknown". The explanations are worked out again for every question, so a new picture can overturn a match while an old answer stays as it was. There is no neural network in it; the matching rests on 25 fitted numbers.

### A remembered position is not a current one

<!--states-->

| State of a place | What it means | Object really there, real rooms | … synthetic rooms |
| --- | --- | :-: | :-: |
| **In view now**<br>`observed_now` | The newest picture shows it | 57 of 71 (80.3%) | 92 of 120 (76.7%) |
| **Remembered**<br>`remembered` | Seen there before. Since then hidden, missed or out of view | 195 of 301 (64.8%) | 76 of 184 (41.3%) |
| **Seen empty**<br>`refuted` | Later depth went through the place. Still the answer to “last seen”, never to “now” | 0 of 4 (0.0%) | 0 of 16 (0.0%) |

<!--/states-->

*Final test, all "last seen" questions for which a place was found, best guesses included; places whose truth was not recorded do not count. Seen empty takes two later pictures in which more than 80% of the depth readings at the old surface lie 10 cm or more behind it.*

One saved answer, from the small clip of the robot's kitchen that comes with the code: is the mug (A) left or right of the pudding box (B), which is out of view? Right, and that is true. On this clip all other systems say "unknown".

<!--answer-->

```json
{
  "query_id": "robot_kitchen_q053",
  "value": "right",
  "confidence": 0.962963,
  "location_status": {"a": "observed_now", "b": "remembered"},
  "evidence": ["robot_kitchen_v4_0136", "robot_kitchen_v4_0071", "robot_kitchen_v4_0104"],
  "reason": "current_places",
  "guess": "right"
}
```

<!--/answer-->

### What changes its mind

| The camera sees | Who is it? | Where is it? |
|---|---|---|
| Two boxes in one picture | Two objects, for certain | |
| A similar thing at the old place, later | Most likely the same object | In view now |
| A similar thing somewhere else | The same one, moved, or another: both stay open | The old place is doubted until this is settled |
| Depth that goes through the old place | A similar thing elsewhere is now likelier the same | Seen empty: still where it was last seen, never where it is now |
| The old place hidden, or only the box missing | Nothing changes | Remembered: less sure of "now" in a later visit |

### Assumptions and settings

<!--settings-->

| Setting or assumption | Value | Why, and how it was chosen |
| --- | --- | --- |
| **Position tolerance** of “last seen” | At most 5 cm outside the object's true box, and the right time | On development rooms, with the true identities, so it does not depend on our matching. By the rule before it, 25 cm from the centre, ours is first in the final test as well: 77.9% in real rooms, 79.3% in synthetic ones |
| **Confidence threshold** of ours | 0.77 in real rooms, 0.65 in synthetic ones | The lowest at which 90% of the given answers are right on development rooms. Every system has its own, by the same rule |
| Two boxes in one picture | Two things | True for boxes made from labels. A detector boxes a thing and its parts |
| One visit of 3RScan | Nothing moves in it | It is one still scan. Results without this knowledge stand beside the others |
| Twins that change places between two visits | Nobody can notice | Counted and kept: 34 of 960 questions of the synthetic test |

<!--/settings-->

*Fixed by the tag `freeze-v3` before the final test, in [`configs/frozen.yaml`](configs/frozen.yaml). All assumptions: [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md).*

### Two things that look the same

![Three pictures. Visit 1: bin A beside a rack. Visit 2: a bin, B; same object? Unknown, 54%. 3.7 seconds later two bins are in view, one of them where A stood: different, 94%](showcase/alike.jpg)

The two bins are exactly alike, so no picture of B alone can settle this, with or without a network. What settles it is a bin at A's old place. So a place is described by what can be measured: its surface, size, height, 29 colour shares, and whether it was seen empty later. On real development rooms a pair of one object beats a pair of two look-alikes 65% of the time by colours, 70% by learned features (DINOv2), and 89% by all evidence.

Pairs can contradict each other, so whole explanations are weighed, not pairs. With only the best explanation, 29.6% of the look-alike pairs in synthetic rooms made for this question would be linked wrongly after a new visit, not 11.3%. How one decision is taken, number by number: [for the mug](showcase/robot_mug_decisions.jpg), and [the colours as a space](showcase/robot_space.jpg).

## Evaluation rigor

**How it was tested.** 20 real rooms (3RScan) and 16 synthetic ones, with new layouts and new looks, were kept for the end. The method was frozen with the tag `freeze-v3` and run on them once. Every system gets the same pictures, boxes, colours and calibration. Every question has two labels: what is true, and whether the pictures seen by then can settle it at all. Brackets are 95% intervals over rooms.

GitHub's own log confirms that the frozen version was there before the real test began. For the synthetic test the tag was set first but uploaded 39 minutes after the start: [`runs/freeze_on_github.txt`](runs/freeze_on_github.txt).

![Bars: right at 80% coverage for six systems, real and synthetic, and the lead of ours with its interval. Curves: share of right answers at every coverage. Right: confidence against truth](showcase/results.png)

<!--final-->

| Right at 80% coverage | 20 real rooms<br>1,200 questions | Ours ahead<br>points | 16 synthetic rooms<br>960 questions | Ours ahead<br>points |
| --- | :-: | :-: | :-: | :-: |
| **Ours** | **81.1%** |  | **81.8%** |  |
| Ours, one explanation | 79.2% | 2.0 (0.2 to 3.3) | 76.4% | 5.3 (1.8 to 8.6) |
| HiPer-style map | 77.7% | 3.4 (1.2 to 5.9) | 74.9% | 6.9 (1.3 to 11.6) |
| ConceptGraphs-style map | 68.1% | 13.0 (8.2 to 17.7) | 75.4% | 6.4 (1.6 to 10.9) |
| Last sighting (required) | 53.0% | 28.1 (23.0 to 33.4) | 65.9% | 15.9 (9.6 to 21.2) |
| Latest view (required) | (max 6.2%) |  | (max 44.5%) |  |

<!--/final-->

*80% coverage: every system has to answer the 80% of the questions it is surest of. (max …): it has a guess for that share at most, so 80% is not reached. The two maps are built here after the published rules of [HiPer](https://arxiv.org/abs/2611.07662) and [ConceptGraphs](https://arxiv.org/abs/2309.16650); they are not those systems.*

- **First on every type of question** at these 80%, in real and in synthetic rooms. In synthetic rooms the lead over the HiPer-style map is certain only for "same object?", 7.1 points (3.5 to 12.2); for "left or right" it is 2.0 points (−3.1 to 6.6), for "last seen" 2.0 points (−5.1 to 9.8).
- **Twice as many answers as the HiPer-style map** in real rooms, 54.8% of the questions against 26.2%, and more of them right: 89.2% against 86.3%. The ConceptGraphs-style map answers almost as many, 52.9%, but only 76.2% of its answers are right.
- **Look-alikes:** after a new visit in real rooms it links 1.4% of the look-alike pairs wrongly, last sighting and the two maps 23.5% and more.
- **Worse input costs little:** missed boxes, loose box edges, wrong poses and noisy depth cost at most 4.2 points (synthetic development rooms).
- **The lead was checked.** In real rooms only ours is told that nothing moves during a visit. Without that it is 3.1 points (1.0 to 5.6) ahead of the HiPer-style map. Learned features do not close the gap either: with DINOv2 instead of colours, on development rooms, that map does not gain measurably, and ours, without them, stays 6.9 points (2.3 to 10.1) ahead. With both advantages taken away at once the lead is not certain: 4.0 points (−1.0 to 8.7).

### By question and by hard case, real rooms

<!--kinds-real-->

| Right at 80% coverage | Questions | **Ours** | Ours, one explanation | HiPer-style map | ConceptGraphs-style map | Last sighting |
| --- | :-: | :-: | :-: | :-: | :-: | :-: |
| Same object? | 400 | **92.2%** | 90.0% | 86.1% | 79.4% | 78.4% |
| Left or right now? | 400 | **78.4%** | 77.8% | 73.8% | (max 75%) | 55.9% |
| Where and when last seen? | 400 | **75.6%** | 70.0% | 66.2% | 53.8% | 16.9% |
| … with a look-alike in the room | 858 | **84.9%** | 83.5% | 82.8% | 72.6% | 56.4% |
| … about something that was moved | 494 | **83.8%** | 81.2% | 78.0% | 66.3% | 55.4% |
| … with missed detections | 936 | **82.6%** | 80.4% | 78.5% | 69.6% | 53.2% |
| … about something new | 59 | 87.3% | **89.4%** | not reached | not reached | not reached |
| … about something taken away | 172 | 40.7% | 41.1% | **44.8%** | 41.4% | 32.4% |

<!--/kinds-real-->

<details>
<summary><b>The same for synthetic rooms</b></summary>

<!--kinds-synthetic-->

| Right at 80% coverage | Questions | **Ours** | Ours, one explanation | HiPer-style map | ConceptGraphs-style map | Last sighting |
| --- | :-: | :-: | :-: | :-: | :-: | :-: |
| Same object? | 320 | **96.1%** | 88.7% | 89.0% | 87.1% | 79.3% |
| Left or right now? | 320 | **55.9%** | 51.6% | 53.9% | 53.5% | 48.0% |
| Where and when last seen? | 320 | **80.9%** | 68.1% | 78.9% | 71.9% | 63.7% |
| … with a look-alike in the room | 645 | 73.8% | 68.2% | 67.1% | **74.4%** | 62.4% |
| … about something that was moved | 417 | **72.5%** | 64.9% | 65.3% | 53.1% | 58.3% |
| … with missed detections | 633 | **79.8%** | 74.3% | 73.3% | 73.3% | 64.4% |
| … about something new | 360 | 84.4% | 78.8% | 82.6% | **89.2%** | 74.0% |
| … about something taken away | 292 | 56.5% | 57.8% | 50.9% | **68.5%** | 49.2% |

<!--/kinds-synthetic-->

</details>

*Latest view reaches 80% in none of these rows. On something new in real rooms, and on something taken away in both, our own variant with one explanation is ahead of ours.*

### When each system decides itself when to say "unknown"

<!--own-->

| At its own threshold | Answered<br>real | Of these right<br>real | Correct “unknown”<br>real | Answered<br>synthetic | Of these right<br>synthetic | Correct “unknown”<br>synthetic |
| --- | :-: | :-: | :-: | :-: | :-: | :-: |
| **Ours** | 54.8% | 89.2% | 65.8% | 72.4% | 85.2% | 62.4% |
| Ours, one explanation | 2.2% | 100.0% | 100.0% | 30.5% | 84.3% | 82.6% |
| HiPer-style map | 26.2% | 86.3% | 74.5% | 55.2% | 87.9% | 83.7% |
| ConceptGraphs-style map | 52.9% | 76.2% | 43.4% | 20.2% | 95.9% | 98.9% |
| Last sighting | 0.1% | 100.0% | 100.0% | 36.4% | 81.7% | 89.0% |
| Latest view | 0.8% | 40.0% | 98.1% | 14.9% | 83.9% | 96.6% |

*Each threshold is the lowest at which 90% of the given answers were right on development rooms. In real rooms the ConceptGraphs-style map and latest view reach that at no threshold; theirs is the one with the most right answers after taking off twice the wrong ones. In the final test ours came to 89.2% in real rooms and to 85.2% in synthetic ones, with their new shapes and colours. Correct “unknown”: of the questions that nobody can settle, the share that was declined.*

<!--/own-->

### No answer uses the future

All reasoning code reads the pictures through one door, `AsOfStore.view(t)`, which holds nothing later than `t`. The tests change, shuffle and delete everything after `t`, and the earlier answer has to come back the same, with its confidence and frame IDs: [`tests/test_causality.py`](tests/test_causality.py). Every run also fails if an answer cites a later frame.

### Where a plausible alternative disagrees

<!--opposite-->

The alternative is the same method, but it keeps only the single best explanation at every step. The two respond differently to 630 of the 1,200 real questions, and ours is right in 559 of them, mostly because only ours is sure enough to give the answer. In 15 synthetic questions they say the opposite: ours is right in 12, the alternative in 2. The first of these:

![Four pictures of two visits with barrel A in the first and barrel B in the second](report/figures/opposite_ours.jpg)

*Same object? Ours: “different”, 96%. The alternative: “same”, 92%. When visit 2 begins only one barrel is boxed, and the best explanation is that A has moved there; the alternative settles on that. Then an equal barrel is boxed where A had stood. Ours changes its mind: A never moved, and B is another one.*

<!--/opposite-->

### Four failures, explained

<!--failures-->

<table>
<tr>
<td width="56%"><img src="report/figures/failure_swap.jpg" alt="Frames of the failure: Identity swap that nobody could notice"></td>
<td><b>1. Identity swap that nobody could notice</b><br>Is A the same as B? “Same”, wrongly. Two equal barrels had changed places between the visits, and the pictures look as if nothing had moved. 34 of 960 questions hold such a change; all stay in the tables.</td>
</tr>
<tr>
<td width="56%"><img src="report/figures/failure_stale.jpg" alt="Frames of the failure: Outdated location"></td>
<td><b>2. Outdated location</b><br>Is A left or right of B now? “Left”, 72%, but A was gone. Table A stood there only during visit 2, half outside the picture. A barrel of the same blue was linked with it, and its place was given. Colour and rough size are not a shape.</td>
</tr>
<tr>
<td width="56%"><img src="report/figures/failure_unanswerable.jpg" alt="Frames of the failure: Too sure from a sliver"></td>
<td><b>3. Too sure from a sliver</b><br>Only the top edge of barrel A was ever in the picture; 9 of its 10 boxes touch the border. So nothing spoke against another green barrel 1.2 m away, and an answer was given where nobody could know.</td>
</tr>
<tr>
<td width="56%"><img src="report/figures/failure_needless.jpg" alt="Frames of the failure: Needless “unknown”"></td>
<td><b>4. Needless “unknown”</b><br>A never moved, and in visit 2 both barrels are in view at once, so they are different. The proof rests on first linking A to its later sighting. On development rooms such proofs were right less often than direct ones, so it was not trusted.</td>
</tr>
</table>

<!--/failures-->

*Synthetic final test, the most confident case of each kind, listed by `psm failures` and not picked by hand. The same four kinds in real rooms, in words, because no picture of 3RScan is passed on here: report, section 8.*

## Reproducibility

### A minute or two on a laptop CPU

```
pip install uv
uv sync --locked
uv run psm replay --small
uv run python robot/replay.py
uv run psm explain robot_kitchen_q053 --data data_robot --run data_robot/expected
uv run psm overturn
uv run python report/records.py check
```

| Command | What it does | What you should see | Time |
|---|---|---|---|
| `uv sync --locked` | Installs the pinned packages | `Installed … packages` | 18 s, and the first time a download of about 75 MB |
| `psm replay --small` | Answers every question of a small synthetic clip again, with all six systems | `replay matches the committed answers and table exactly` | 10 s |
| `robot/replay.py` | The same with real pictures of the kitchen | `7 files are equal: every answer and the table, on real robot pictures` | 12 s |
| `psm explain …` | Replays one question from nothing and draws the frames behind each answer into `runs/explain/` | `equals the saved answer: True` for each system | 3 s |
| `psm overturn` | Shows a match that is taken back, then asks the old question again | `The old answer is byte-identical.` | 5 s |
| `records.py check` | Writes the results tables of all main runs again from the saved answers, intervals included | `written again, equal` for each run | 16 s |

*Times from two fresh copies on the laptop of this work (Intel i5-13420H), the longer of the two. In a third one, with the memory full of other programs, the five after the installation took two minutes together instead of 46 seconds. The same commands, and the tests, run on GitHub after every push; the few tests that need pictures of 3RScan are skipped there.*

### The whole final test, from nothing

```
uv run python report/again.py
```

It draws the 16 synthetic rooms anew, asks the 960 questions, answers them with all six systems, and compares every part with the saved final test: pictures, questions, answers, table. On 2 January 2027 all of it came out equal, file for file, in about two minutes. So did the 20 real rooms with their 1,200 questions, out of the raw files of 3RScan (`uv run python report/again.py 3rscan`, 19 minutes, needs access to 3RScan): [`runs/made_again.txt`](runs/made_again.txt).

### Ask it yourself

`uv run python report/ask.py`, then open http://127.0.0.1:8000. Choose a moment, click two boxes, ask.

![The page: a kitchen sink with the mug as A, the answer "right, 96% sure", A in view now, B remembered, and the pictures behind it](showcase/robot_ask.jpg)

The page shows the answer, how sure it is, why, and the pictures it rests on. A box from later than the chosen moment is refused. It has no login and listens on this computer only.

<details>
<summary><b>Other rooms, and the same over HTTP</b></summary>

The small synthetic rooms: `uv run python report/ask.py data_small`. `uv run psm serve` opens the same on a plain page, and is the HTTP interface:

```
uv run psm serve
curl -s http://127.0.0.1:8000/rooms/syn_dev_00/frames?t=2
curl -s http://127.0.0.1:8000/ask -d '{"room": "syn_dev_00", "type": "last_seen", "t": 1011, "box_a": {"frame_id": "syn_dev_00_v0_0000", "box_id": "b718"}}'
```

Any other data folder: `uv run psm serve --config CONFIG --data DATA_DIR`. All addresses are listed in [`src/psm/serve.py`](src/psm/serve.py).

</details>

### Watch one answer over time

<table>
<tr>
<td width="33%"><img src="showcase/replay_overturned.jpg" alt="Replay of the overturned match"></td>
<td width="33%"><img src="showcase/replay_seen_empty.jpg" alt="Replay of a place that is seen empty"></td>
<td width="33%"><img src="showcase/robot_replay.jpg" alt="Replay in the real kitchen"></td>
</tr>
<tr>
<td><b>A match is overturned</b><br><code>showcase/replay_overturned.html</code></td>
<td><b>A place is seen empty</b><br><code>showcase/replay_seen_empty.html</code></td>
<td><b>The mug in the real kitchen</b><br><code>showcase/robot_replay.html</code></td>
</tr>
</table>

A slider steps through the pictures. The page shows the answer after each one, its evidence, and what is remembered, seen from above. GitHub shows such files only as text, so open them after cloning. For any other question: `uv run python report/viewer.py CONFIG DATA_DIR QUERY_ID`.

### Cost

<!--cost-->

| Measured in the final test | 20 real rooms | 16 synthetic rooms |
| --- | :-: | :-: |
| Reading and storing one picture | 10 ms | 11 ms |
| One question, **ours** | 0.37 s | 52 ms |
| One question, HiPer-style map | 0.12 s | 15 ms |
| One question, last sighting | 37 ms | 2 ms |
| Peak memory of all Python objects | 62 MB | 9 MB |
| GPU memory | 0 | 0 |

<!--/cost-->

<details>
<summary><b>Everything else: the whole test suite, the synthetic rooms, the real rooms, the robot recordings</b></summary>

**All tests, and the report.** `uv run pytest` runs all tests; the few that need pictures of 3RScan are skipped without them. `uv run python report/build.py` builds the report from the saved answers, into `report/out/`.

**Synthetic development rooms, about 2 minutes.**

```
uv run psm all --config configs/synthetic_dev.yaml --data data/synthetic/dev --out runs/my_run
```

**Real rooms.** They need 3RScan access, a download of 2.5 GB, then about 15 minutes. Put `3RScan.json` in `data/3rscan/meta/`, then:

```
python scripts/download_3rscan.py dev
uv run psm all --config configs/3rscan_dev.yaml --data data/3rscan/dev --out runs/my_real_run
```

**Robot recordings.** Open licence, about 2.5 GB of traffic, 1.3 GB of disk.

```
uv run python robot/fetch.py kitchen --labels scene2 scene3 scene4 scene5 scene6
uv run python robot/fetch.py kitchen scene2 scene3 scene4 scene5 scene6
```

The same for `living`. The whole recordings are 16 GB; the script takes three moments per second out of the middle of the compressed files, at the pace the server allows (some hours). Then `bash robot/run.sh rooms` and `bash robot/run.sh labels`; the second refuses to run again while its results are there.

**Cases and development tables.** `psm disagreements` and `psm failures` list cases chosen by fixed rules, with their frames. `scripts/development_tables.sh` made the frozen settings and the first development tables; `report/left_out_again.sh` makes the development tables of the report.

</details>

## Bonus

### New evidence overturns an earlier match

![The answer to "do these boxes show the same object?" goes from "same" to "unknown" to "different" as new pictures come in](showcase/overturned.webp)

*The method was 98% sure of a wrong match. Later pictures show both racks apart, and the match is taken back. Asked again for the earlier moment, it still gives the old answer, byte for byte: later pictures never change it. Synthetic clip, found by searching the synthetic development rooms, not staged. Run it with `uv run psm overturn`.*

### How often do two look-alikes exchange identities?

<!--twins-->

| Pairs of look-alikes linked wrongly | After 2 to 10 seconds<br>synthetic<br>202 pairs, 80% linked | After a new visit<br>synthetic<br>270 pairs, 79% linked | After a new visit<br>real, final test<br>801 pairs, 53% linked |
| --- | :-: | :-: | :-: |
| **Ours** | **0.0%**<br>0.0% exchanged | **11.3%**<br>3.8% exchanged | **1.4%**<br>0.0% exchanged |
| Ours, one explanation | **0.0%**<br>0.0% exchanged | 29.6%<br>14.1% exchanged | 6.4%<br>0.5% exchanged |
| HiPer-style map | **0.0%**<br>0.0% exchanged | 14.6%<br>10.3% exchanged | 24.6%<br>0.9% exchanged |
| ConceptGraphs-style map | 3.5%<br>0.0% exchanged | 53.5%<br>3.3% exchanged | 42.4%<br>2.1% exchanged |
| Last sighting | 17.1%<br>2.5% exchanged | 50.7%<br>14.1% exchanged | 23.5%<br>1.2% exchanged |

<!--/twins-->

*A pair: two identical things, both boxed before the gap and after it. In each column all systems link the same share of the pairs, the ones they are surest of. Above: pairs with any wrong link. Below: both taken for each other. The synthetic pairs come from rooms made for this question; there, after a new visit, the lead over the HiPer-style map is not certain.*

## Limits and next steps

| Limit | What was measured | Next step |
|---|---|---|
| The real boxes come from 3RScan's labels, with errors added | With the boxes of a real detector (OWLv2, development rooms) ours falls from 82.1% to 64.2%. Its lead over the maps is no longer certain, and several explanations bring nothing there: with one it has 64.9%. It takes a thing and a box on a part of it for two things | Outlines instead of boxes, and "A is a part of B" |
| One confidence threshold serves all types of question | "Left or right" gets the boldest answers: in synthetic rooms 72.4% of them are right, although 90% was asked for over all types together. One threshold per type would repair that only in part | Confidence in whether the pictures can settle a question at all |
| Whether the pictures can settle a question is decided by rules of my own, three of them judgement calls. No person has checked these labels yet | Reversing one rule moves the correct "unknown" of ours in the final test by up to 8 points (real) and 21 (synthetic). Which answers are right does not depend on them | Labels checked by people |
| The weights belong to a kind of room | The robot's rooms, below | Weights that follow how much is carried around, and a learned look as one more input |

**The robot's rooms.** Two rooms, 120 questions in each, run once with everything frozen. No system was best in both; ours was 8 and 5 answers behind the best.

<!--robot-->

| Best guesses right, of 120 | Kitchen<br>as submitted | Living area<br>as submitted | Kitchen<br>learned in the other room | Living area<br>learned in the other room | Kitchen<br>and a learned look | Living area<br>and a learned look |
| --- | :-: | :-: | :-: | :-: | :-: | :-: |
| **Ours** | 76 | 72 | 87 | 80 | 94 | 84 |
| Ours, with only the best explanation | 75 | 68 | 88 | 78 | 92 | 84 |
| Map built from HiPer's published rules | 76 | 77 | 78 | 69 | 94 | 78 |
| Map built from ConceptGraphs' published rules | 73 | 62 | 71 | 64 | 72 | 59 |
| Last sighting | 84 | 60 | 84 | 60 | 84 | 60 |

<!--/robot-->

In these rooms 77% of the places found in a later visit belong to something that has been moved. Where the method had learned its weights it is 13% (real) and 31% (synthetic). So it trusts nearness too much, and linked 35 of these 62 places to another thing. The columns after the first two were tried after the test, to find the cause. With weights from the other robot room (the two maps got their settings from there as well, last sighting has nothing to learn) ours is ahead of last sighting and both maps in both rooms. With DINOv2 as one more input, ours gets 94 and 84 and the HiPer-style map 94 and 78, so a learned look is the first thing I would add now; on 3RScan the same features had improved nothing, and the method was frozen without them. These columns explain the result and are no test result, and two rooms allow no intervals.

**This is the second version.** The first was tested once on other rooms: 79.1% real and 74.6% synthetic, against 76.0% and 74.6% for the HiPer-style map, and in synthetic rooms it was clearly worse on moved objects. The cause was found on development rooms, repaired, and tested once on new rooms. The two tests may not be subtracted from each other.

More limits: [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md). Every claim with its command and file: [`docs/CLAIMS.md`](docs/CLAIMS.md).

## Everything that was asked for

<details>
<summary><b>The assignment, point by point, with the place and the check for each</b></summary>

| Asked for | Where | Check |
|---|---|---|
| Survey of matching across views and remembering positions | [`docs/SURVEY.md`](docs/SURVEY.md), report section 2 | 13 systems, read at source |
| One result reproduced from released code | [`repro/living_scenes/`](repro/living_scenes/README.md) | `runs/repro_flyingshapes/output.txt` |
| An assumption that changes when objects move out of sight | [Research depth](#research-depth) | `runs/repro_3rscan/output.txt` |
| Time-ordered colour, depth, calibration, poses and boxes | [`src/psm/schema.py`](src/psm/schema.py), `data_small/`, `data_robot/` | `tests/test_store.py` |
| Camera motion, missed detections, look-alikes, things moved, added or removed | [`src/psm/eval/make_queries.py`](src/psm/eval/make_queries.py) | counts in `runs/heldout_v3_*/table.md` |
| New layouts and new looks kept for the final test | [`splits/`](splits), [`src/psm/synthetic/world.py`](src/psm/synthetic/world.py) | `tests/test_splits.py` |
| The three questions, with confidence and frame IDs, or "unknown" | [`src/psm/memory/system.py`](src/psm/memory/system.py) | `tests/test_memory.py`, `tests/test_baselines.py` |
| Latest view and last sighting on identical inputs | [`src/psm/baselines/`](src/psm/baselines) | `tests/test_baselines.py` |
| Accuracy by type, share answered, correct "unknown" | [Evaluation rigor](#evaluation-rigor) | `tests/test_score.py`, `report/records.py check` |
| Comparison at 80% coverage where it can be reached | [Evaluation rigor](#evaluation-rigor) | `runs/heldout_v3_*/compare.txt` |
| An earlier question while only later frames change | [No answer uses the future](#no-answer-uses-the-future) | `tests/test_causality.py` |
| A plausible alternative, where the two disagree | [Where a plausible alternative disagrees](#where-a-plausible-alternative-disagrees) | `psm disagreements` |
| Four failures with frames, with exchanged identities and outdated places | [Four failures](#four-failures-explained), report section 8 | `psm failures` |
| Pinned packages, replay and scoring commands, records, splits | [`uv.lock`](uv.lock), [`runs/heldout_v3_3rscan/`](runs/heldout_v3_3rscan), [`splits/`](splits) | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |
| A small replay on a CPU, and a check for future frames | `data_small/` | `psm replay --small` |
| Matching assumptions, position tolerance, threshold, chosen before the final test | [Assumptions and settings](#assumptions-and-settings), [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md) | `tests/test_frozen.py` |
| Answers per question, frames, settings, runtime, GPU memory | `predictions_*.jsonl`, `run.json` and `table.md` in each folder of `runs/` | [Cost](#cost) |
| Technical report | [`report/report.pdf`](report/report.pdf) | `tests/test_report.py` looks its numbers up in the saved outputs |
| Bonus: exchanged look-alikes; an overturned match | [Bonus](#bonus) | `runs/v3_facts/exchange_synthetic.txt`, `tests/test_overturn.py` |

The long form, with every test and file: [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md).

</details>

## Where things are

| Path | What |
|---|---|
| [`src/psm/`](src/psm) | The system. `store.py` is the only door to the pictures; `perception.py` turns boxes and depth into surfaces; `memory/` is our method; `baselines/` and `rivals.py` are the systems it is compared with; `visibility.py` looks through old places; `calibrate.py` decides when to say "unknown"; `eval/` is the only part that reads the truth |
| [`configs/`](configs) | `frozen.yaml`: position tolerance and thresholds, fixed before the final test. `identity_*.json`, `decision_*.json`: the fitted numbers |
| [`runs/`](runs) | The saved results. `heldout_v3_*` is the final test: questions, answers of every system, tables |
| [`data_small/`](data_small), [`data_robot/`](data_robot) | A few synthetic and a few real pictures, to replay answers and ask your own questions |
| [`report/`](report), [`ieee_paper/`](ieee_paper) | The report and the scripts that build it from the saved results. The same work in 10 pages, in the form of a conference paper ([PDF](ieee_paper/paper.pdf)); not submitted or reviewed |
| [`showcase/`](showcase) | Film, clips, pictures and replays |
| [`robot/`](robot) | The robot recordings: fetching, conversion, the test, the clips |
| [`repro/living_scenes/`](repro/living_scenes) | The reproduced result and the experiment that follows it |
| [`splits/`](splits) | Real rooms for development, reproduction and the final test |
| [`docs/`](docs) | [Protocol](docs/EVAL_PROTOCOL.md), [assumptions](docs/ASSUMPTIONS.md), [decisions](docs/DECISIONS.md), [claims](docs/CLAIMS.md), [limits](docs/LIMITATIONS.md), [survey](docs/SURVEY.md) |
| [`tests/`](tests) | The automatic tests |

## Data and licences

No picture, depth or mesh of 3RScan is included; its terms are read strictly here. Ask for access on [its page](https://waldjohannau.github.io/RIO), then use `scripts/download_3rscan.py`. The robot pictures are from *ObChange* by Edith Langer, TU Wien ([doi 10.48436/y3ggy-hxp10](https://doi.org/10.48436/y3ggy-hxp10)), licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); thinned, made smaller, boxes and texts added. All other rooms are synthetic and made by this code.
