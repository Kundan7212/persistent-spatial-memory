# Survey: matching objects across views, and remembering where they are

Written 2026-12-26. Each paper marked "read" was opened at source, and the parts about method and limits were read; not every page was. "Not read" means only its bibliographic record was checked. Numbers are the authors' own.

## The question

A camera sees a blue bin, leaves, and later sees a blue bin. Is it the same one? Where is the first one now? Published systems differ in three choices:

1. **What makes two views the same object?** Shape, looks, place, or neighbours.
2. **What happens to an object nobody is looking at?** Forgotten, kept, slowly doubted, or tested against what the camera did see.
3. **Can the system decline to answer?**

## Comparison

| Work | Input | Identity cue | Memory | When an object is not seen | Can it say "don't know"? | Code |
|---|---|---|---|---|---|---|
| [RIO / 3RScan](https://arxiv.org/abs/1908.06109), 2019, read | RGB-D scans of one room on different days | Learned local 3D features | None; re-finds a given object | Out of scope | No. But the dataset lists interchangeable objects | Toolkit, MIT |
| [Living Scenes](https://arxiv.org/abs/2312.09138), 2024, read | Object point clouds from two or more scans | Shape embedding, trained on synthetic objects | Accumulates points per object | **"We treat unmatched instances as removed or added"** | No | MIT, weights included |
| [ReScene4D](https://arxiv.org/abs/2601.11508), 2026, read | Several 3D scans together | Learned jointly over scans | The set of scans | Not modelled | No. Its metric forgives swaps of identical objects | MIT |
| [REMIND](https://arxiv.org/abs/2607.09267), 2026, read | RGB video, no pose or depth | DINOv3 looks, neighbours, Hungarian matching | Several appearance samples per object | Identity kept; no position | Partly: near-ties become temporary "ambiguous" tracks | Announced as released; not checked |
| [Out of Sight, Not Out of Mind](https://arxiv.org/abs/2404.05072), 2025, read | First-person video lifted to 3D | Distance plus DINOv2 looks, Hungarian matching | Last 3D position per track | **Keeps the last position** | No | MIT |
| [Ledger](https://arxiv.org/abs/2610.10538), 2026, read | First-person video | Looks and place | Rest places; a move is recorded only after repeated evidence. **Built offline** | Kept | Not its focus | See `docs/SOURCES.md` |
| [ConceptGraphs](https://arxiv.org/abs/2309.16650), 2023, read | Posed RGB-D | Overlap plus semantic features, greedy matching | Object graph | Assumed still there | No | MIT |
| [Panoptic Multi-TSDFs](https://arxiv.org/abs/2109.10165), 2022, read | Posed RGB-D | Volumetric overlap and class | One small map per object | Three states: **persistent, unobserved, absent** | State only | BSD-3 |
| [Khronos](https://arxiv.org/abs/2402.13817), 2024, read | RGB-D or lidar | Geometry only, so moved objects are not re-linked | Object fragments over time | **Checks whether a camera ray passed through the old spot** | State only | BSD-3 |
| [HiPer](https://arxiv.org/abs/2611.07662), 2026, read | Repeated RGB-D sessions | Looks plus distance, Hungarian matching | A belief that each object is still there | Counts a miss **only if the spot was visible** | A probability | Linked; not checked |
| [DejaVenu](https://arxiv.org/abs/2612.06469), 2026, read | RGB, no metric map | Visual features inside a "place" | Graph of places with visit history | A missed detection counts as absence, which the authors list as a limitation | No | Linked; not checked |
| [SafeVantage](https://arxiv.org/abs/2609.36906), 2026, read | RGB-D, robot chooses views | Category, not identity | Views that support a claim, and where it has looked | Keeps "no evidence" apart from "evidence of absence" | **Yes: yes / no / abstain** | Linked; not checked |
| [EvolvingNav](https://arxiv.org/abs/2609.39166), 2026, read | RGB-D navigation | Target category | Belief over places | Lowers a place's probability by how visible it was | A probability | Not checked |

Foundations. [Hungarian assignment](https://doi.org/10.1002/nav.3800020109) (Kuhn 1955, not read) and [multiple-hypothesis tracking](https://doi.org/10.1109/tac.1979.1102177) (Reid 1979, not read): keep several explanations alive until later evidence decides. [Persistence filter](https://doi.org/10.1109/icra.2016.7487237) (Rosen et al. 2016, not read; described as in HiPer): the belief that something is still there decays with time. [Selective classification](https://arxiv.org/abs/1705.08500) (Geifman and El-Yaniv 2017, not read): accuracy must be judged together with coverage. [Conformal risk control](https://arxiv.org/abs/2208.02814) (read in part): a guaranteed error level, but only if new rooms are exchangeable with the calibration rooms and the loss is monotone. [AbstainEQA](https://arxiv.org/abs/2512.04597) (read in part): vision-language models are poor at declining; the best found 42.8% of the questions that should be declined, people 91.2%.

## What we learn

**1. Looks alone over-match.** HiPer reports that appearance linked 60% of *new* 3RScan objects to an old one. Living Scenes names identical and similar shapes as its main difficulty. REMIND handles this with an explicit margin and a "new object" option. We take both: a "none of these" option, and a visible gap between the best and second-best match.

**2. "Not matched" is not "gone".** We tested this assumption on real rooms: of 137 objects the Living Scenes matcher left unmatched, 53 were still in the later scan, and for 61 more the camera never had a proper view of the old place (`runs/repro_3rscan/output.txt`). Panoptic Multi-TSDFs, Khronos, HiPer and SafeVantage each separate "looked and it was empty" from "did not look". We take that separation and apply it per question.

**3. Real revisits rarely settle the matter.** On 3RScan, HiPer finds that only 7 of 46 later observations of departed objects actually looked at the spot. So a benchmark on this data must contain many questions that cannot be answered, and must score declining them.

**4. Evaluation usually skips the time limit.** Ledger builds its memory offline; Living Scenes calls itself a post-processing method. That is fine for their goals. Our task needs each answer to depend only on what had been seen by then, so we test it directly.

## What we do not claim

Visibility-aware memory and abstaining under partial views are both published ideas. We claim no novelty for them. What we add is an evaluation: per-question labels of what the frames can support, a check that answers cannot use the future, and look-alike identity scored at equal coverage on real rooms.
