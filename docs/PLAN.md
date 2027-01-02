# Plan (approved at Gate 0, 2026-12-26)

> **Kept as it was written at the start.** What was built instead of what was planned, and why, is in `docs/DECISIONS.md`; where the project stands is in `STATUS.md`. "The brief" is the outline this project started from; it is not part of this repository.

First written 2026-12-26. Revised the same day after two changes: 3RScan access is available, and the deadline is 2027-01-30. That is **36 calendar days including today and deadline day**, against the brief's 28. Nothing required is cut any more. Target submission is **28 January**, leaving two spare days.

## 1. This machine (measured 2026-12-26)

| Item | Value | Consequence |
|---|---|---|
| OS | Windows 11 Home, build 26300; WSL2 Ubuntu 24.04 present | Develop on Windows, CI on Linux |
| CPU | Intel i5-13420H, 8 cores, 12 threads | Enough for the CPU baseline |
| RAM | 15.7 GB, 5.9 GB free at check time | Process one visit at a time |
| GPU | RTX 3050 Laptop, 6 GB | Within the 16 GB limit. **Planned GPU use: 0 hours** |
| Disk E: | 32 GB free of 245 GB | All project data goes here |
| Disk C: | 16 GB free of 231 GB | Keep Docker, WSL and caches small |
| Python | 3.13 installed; `uv`, `gh`, `ffmpeg`, `adb` not installed | `uv` to be installed in Phase 1 |
| Network | 3RScan server: 150 KB/s today with 16 connections, 280 KB/s in an earlier 12-second test with 8 | Large sets overnight |

## 2. The facts that shape this plan

1. **3RScan works on this machine.** Two development visits were downloaded and checked (`runs/2026-12-26_3rscan_probe/`). On front surfaces, projected labels and sensor depth agree to 17 mm (median). It becomes the main real evidence.
2. **3RScan is not video.** Frames have no timestamps, and the camera moves a median of 10 cm and about 10 degrees between frames, sometimes 50 cm and 50 degrees. Rules written in seconds cannot be used on it, and frame-to-frame box tracking will be weak. The protocol is changed to match.
3. **The Poco M2 cannot record depth or tracked pose.** It is not on Google's ARCore list, its published specs list no gyroscope, and its "depth" camera is not described as time-of-flight.
4. **We may not redistribute 3RScan.** So reviewers need another clip to replay. It comes from ObChange (CC-BY-4.0) or, failing that, from synthetic data.

Limits of the check in point 1: two visits, one room. It shows the files and conventions work, not that every room is this clean.

## 3. Data strategy

| Priority | Data | Role |
|---|---|---|
| 1 | Synthetic (Tier C) | Built first. Controlled tests, bonus B1, guaranteed CPU replay |
| 2 | **3RScan (Tier A1)** | Main real evidence: 12 development rooms, 20 held-out rooms |
| 3 | ObChange kitchen (Tier A2) | Real video with a clock, and a clip we may share. One day to check it, go / no-go on 8 Jan |
| 4 | Own captures (Tier B) | Only if a real depth device is borrowed by 9 Jan |

ObChange is now a small addition, not a second benchmark. The two held-out ObChange rooms from the first draft are dropped: 11 to 13 GB of downloads for two rooms is poor value now that 3RScan works.

## 4. Schedule

| Phase | Dates | Work | Gate |
|---|---|---|---|
| 0 | 26 Dec | Plan, sources, data check | **Gate 0:** approval of this plan and the held-out rule |
| 1 | 27 Dec - 2 Jan | Locked environment, CI, frame schema, `AsOfStore`, causality tests; synthetic generator, labels, scorer; both baselines. Overnight: development rooms | **Gate 1 (2 Jan):** one command runs ingest, query, score on CPU; causality tests pass |
| 2 | 3 - 8 Jan | 3RScan adapter; survey; Living Scenes reproduction and diagnostic; ObChange check | **Gate 2 (8 Jan):** our number beside the paper's; design decision written |
| 3 | 9 - 15 Jan | Geometry, association, K-best hypotheses, visibility, memory states, three question handlers, evidence frames | **Gate 3 (15 Jan):** all questions answered on development rooms |
| 4 | 16 - 21 Jan | Calibration, ablations, robustness, B1, B2, disagreement case; choose tolerance and threshold. Overnight: held-out archives, not opened | **Gate 4 (21 Jan):** tag `freeze-v1` |
| 5 | 22 - 28 Jan | 22: held-out run, once. 23: failure analysis. 24-25: report. 26: clean clone. 27: hostile review, fixes, practice questions. 28: submit | Final checks in the brief, section 9 |
| - | 29 - 30 Jan | Spare | - |

Extras from the brief only after Gate 4, and only if Phase 5 is on time. The first would be the timeline viewer.

## 5. Reproduction, and why the brief's diagnostic changes

**What the code does.** The paper describes Hungarian matching and treats unmatched instances as removed or added. The released evaluation uses a greedy matcher (`sequential_matcher`) that pairs objects until the shorter list is used up, with **no rejection threshold**. An object is left unmatched only when the two visits contain different numbers of objects. Table 3's recall counts only objects present in both visits, so a false match to an absent object is never penalised.

So "of the unmatched instances, how many were never observed?" would mostly measure a difference in counts. The better question:

> When an object is absent from the later visit, how often does the method match it to something else anyway? And of the absent objects, how many had their old spot actually seen empty, rather than never looked at?

**Steps**
1. FlyingShapes, 100 MB: reproduce Table 2 instance recall (paper: 88.75) with the released weights and matcher. Then compare greedy with Hungarian.
2. 3RScan: the same matching on validation rooms that are **not** held out. There are 27, with 162 annotated moves and 31 removals. This is a subset, reported as such and **not** compared as equal to the full-split Table 3 (60.32 static, 87.50 dynamic, 71.77 all; checked in the paper).
3. Diagnostic on those rooms: forced false-match rate for removed objects, and whether each old spot was seen empty.
4. Design consequence to test: an explicit "no match" option plus a visibility check before calling anything removed. Ablated in Phase 4.

**Known obstacles.** Setup is Linux and conda with a 2022 PyTorch; `pytorch3d` 0.7.4 has no Windows build on its channel. The 3RScan preprocessing scripts are only on the author's Google Drive, linked in issue 2. If ours differ from theirs, the numbers may differ for that reason, and we will say so. We run matching only, on CPU, and list every patch. Encoder and matcher already run here (`runs/2026-12-26_ls_install_check/`); neither evaluation has been run.

**Time box:** 3 days including 3RScan. **Fallback:** FlyingShapes alone, then Rosen's persistence filter (released code, LGPL-3.0, small).

## 6. Disk budget: 10 GB total

Sizes marked "measured" come from the server's own file sizes or from disk. Free space is checked before every download.

| Item | Phases 1-2 | Phases 4-5 | Basis |
|---|---|---|---|
| Project environment (no deep learning) | 1.0 | 1.0 | Estimate |
| Living Scenes code, environment, weights | 1.0 | 0.3 | Measured. The environment is deleted after Gate 2; a script rebuilds it |
| FlyingShapes | 0.3 | 0 | 100 MB zip; unpacked size estimated |
| 3RScan development, 12 rooms, 40 visits | 2.5 | 0 | Measured, zipped. Deleted once derived files are verified |
| 3RScan reproduction rooms, up to 27 | 3.1 | 0 | Measured, zipped. Processed in batches if space is short, deleted after Gate 2 |
| 3RScan held-out, 20 rooms, 74 visits | 0 | 4.3 | Measured, zipped |
| Derived data, all rooms | 0.8 | 1.5 | Estimate |
| Synthetic data, ObChange clip, `runs/` | 0.5 | 0.8 | Estimate |
| **Total** | **9.2** | **7.9** | |
| Reserve | 0.8 | 2.1 | |

**Exceeded with permission (2026-12-27):** the user allowed the 4.3 GB held-out download without deleting the development or reproduction rooms, so the total goes above 10 GB (D32).

**Download volume:** development 2.5 GB, reproduction up to 3.1 GB, held-out 4.3 GB. At 150 KB/s that is about 5, 6 and 8 hours: four nights with a margin. We take `sequence.zip`, the labelled mesh and `semseg.v2.json`, and skip the textured mesh. The full 94 GB set is never downloaded.

## 7. Risks and fallbacks

| Risk | Likelihood | Fallback |
|---|---|---|
| 3RScan server slow or down | Medium | Development set in the first week, held-out archives by 20 Jan, resumable downloads |
| Sparse frames make association weak | High | Match in 3D by place, size and appearance, not by box overlap between frames. Report it as a property of the data |
| Visits not perfectly aligned | Certain. One pair: 42 mm median, 183 mm at the 90th percentile between unchanged surfaces | Include it in position uncertainty; the tolerance is chosen from development rooms |
| Thin objects: a cushion's old spot still shows the sofa behind it | Certain, seen in the check | "Seen empty" must allow "cannot tell". Counted separately |
| Look-alikes missing from the official `ambiguity` list | Certain, seen in the check | Own look-alike rule in the protocol, section 6 |
| ObChange unusable | Medium, **not yet verified** | Replay clip is synthetic, and the report says so |
| No depth device | High | Drop Tier B |
| Living Scenes 3RScan preprocessing cannot be matched | Medium | FlyingShapes result plus our own preprocessing, clearly labelled |
| Few real rooms, wide intervals | Certain | 20 rooms rather than 12; paired comparisons; per-room results |
| Multiple hypotheses give no gain | Medium | Report it. A measured null result is acceptable |
| A phase overruns | Medium | Two spare days, then the cut list |

**Cut in this order if late:** (1) every extra in the brief; (2) frozen image features; (3) Dockerfile; (4) own captures; (5) conformal risk control; (6) robustness curves beyond gap length and miss rate; (7) K-best hypotheses reduced to K = 2.

**Never cut:** causality tests, both baselines, held-out run, four failures, one reproduction, coverage beside accuracy, clean-clone check.

## 8. Decisions needed at Gate 0

1. This 36-day schedule, with 28 January as the target.
2. The held-out rule in `docs/EVAL_PROTOCOL.md` section 3: **20 rooms**, up from 12.
3. ObChange reduced to one small shareable clip.
4. The changed reproduction diagnostic in section 5.
