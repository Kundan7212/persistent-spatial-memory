# Plan (DRAFT, waiting for approval)

Written 2026-12-26. Deadline 2027-01-10. That is **16 calendar days including today and deadline day**. The brief assumes 28, so this plan cuts scope rather than quality checks.

## 1. This machine (measured 2026-12-26)

| Item | Value | Consequence |
|---|---|---|
| OS | Windows 11 Home, build 26300; WSL2 Ubuntu 24.04 present | Develop on Windows, CI on Linux |
| CPU | Intel i5-13420H, 8 cores, 12 threads | Enough for the CPU baseline |
| RAM | 15.7 GB, 5.9 GB free at check time | Process one scan at a time |
| GPU | RTX 3050 Laptop, 6 GB | Within the 16 GB limit. **Planned GPU use: 0 hours** |
| Disk E: | 32.6 GB free of 244 GB | All project data goes here |
| Disk C: | 16.3 GB free of 230 GB | Keep Docker, WSL and caches small |
| Python | 3.13 installed; `uv`, `gh`, `ffmpeg`, `adb` not installed | `uv` to be installed in Phase 1 |
| Network | About 50 KB/s on one connection to TUM. With 8 connections: TUM 280 KB/s, TU Wien 324 KB/s (12-second tests) | Download in parallel; large sets overnight |

## 2. The three facts that shape this plan

1. **3RScan access may not arrive in time.** It needs a form with an advisor's name and email, then manual approval. An open GitHub issue from April 2026 reports a token that never came, and we are asking during the Christmas and New Year break. So nothing on the critical path may depend on it.
2. **The Poco M2 cannot record depth or tracked pose.** It is not on Google's ARCore device list (the Poco M2 *Pro* is a different phone), its published specs list no gyroscope, and its 2 MP "depth" camera is listed only as a camera, with no time-of-flight sensor.
3. **Two sources need no approval.** ObChange (real robot RGB-D, repeated room visits, CC-BY-4.0) and FlyingShapes (100 MB, the synthetic test set that Living Scenes reports in its Table 2).

## 3. Data strategy

| Priority | Data | Decision point |
|---|---|---|
| 1 | Synthetic (Tier C) | Always. Built first |
| 2 | ObChange (Tier A2) | Start probing 27 Dec. Go / no-go on 31 Dec |
| 3 | 3RScan (Tier A1) | **Cut-off: token by end of 3 Jan.** Later than that, it is not used and the report says why |
| 4 | Own captures (Tier B) | Only if a real depth device is borrowed by 30 Dec |

If 3RScan arrives it becomes the main real evidence and ObChange the second. If neither works, the real-data claim is dropped and the report says results are synthetic only. That would be a clearly weaker submission, which is why both routes start now.

## 4. Day by day

| Day | Date | Work | Evidence at the end |
|---|---|---|---|
| 1 | Sat 26 Dec | Phase 0: this plan. **You: send the 3RScan form** | Docs, repo |
| 2 | Sun 27 Dec | *Gate 0.* Locked environment, frame schema, `AsOfStore`, causality tests. ObChange probe: are poses and labels usable? | Tests pass in CI |
| 3 | Mon 28 Dec | Synthetic generator, query and label scripts, scorer | Scorer tests on hand-computed cases |
| 4 | Tue 29 Dec | Both baselines, end-to-end run, small CPU replay. You check 30 labels | *Gate 1:* one command does ingest, query, score |
| 5 | Wed 30 Dec | Reproduction: Living Scenes matching on FlyingShapes, CPU | Our number beside the paper's |
| 6 | Thu 31 Dec | Diagnostic (section 5), survey table. ObChange go / no-go | *Gate 2:* finding and design decision written |
| 7 | Fri 1 Jan | Real-data adapter; overnight download | One real room ingested |
| 8 | Sat 2 Jan | Geometry and association (gates, costs, K-best) | Position error with true identities |
| 9 | Sun 3 Jan | Visibility and memory states. **3RScan cut-off** | Scenario test for each update rule |
| 10 | Mon 4 Jan | Three question handlers, answerability, evidence frames | *Gate 3:* all questions answered on development rooms |
| 11 | Tue 5 Jan | Calibration, ablations, bonus B1 | Development tables with intervals |
| 12 | Wed 6 Jan | Bonus B2, disagreement case, robustness, choose tolerance and threshold | *Gate 4:* tag `freeze-v1` |
| 13 | Thu 7 Jan | Held-out run, once. Failure analysis | Saved outputs and generated tables |
| 14 | Fri 8 Jan | Report | Full draft PDF |
| 15 | Sat 9 Jan | Clean-clone reproduction, hostile review, fixes, quiz you | Log of the clean run |
| 16 | Sun 10 Jan | Buffer. **You: submit** | - |

Overnight downloads need the laptop left on and awake: 30 Dec to 3 Jan.

## 5. Reproduction, and why the brief's diagnostic changes

**What the code does.** The paper describes Hungarian matching and treats unmatched instances as removed or added. The released evaluation uses a greedy matcher (`sequential_matcher`) that pairs objects until the shorter list is used up, with **no rejection threshold**. An object is left unmatched only when the two visits contain different numbers of objects. Table 3's recall counts only objects present in both visits, so a false match to an absent object is never penalised.

So "of the unmatched instances, how many were never observed?" would mostly measure a difference in counts. The better question:

> When an object is absent from the later visit, how often does the method match it to something else anyway? And of the absent objects, how many had their old spot actually seen empty, rather than never looked at?

**Steps**
1. Reproduce Table 2 instance recall on FlyingShapes (paper: 88.75) with the released weights and matcher. Then compare greedy with Hungarian.
2. Diagnostic: remove a controlled share of objects from the second visit; measure the forced false-match rate.
3. If 3RScan arrives: run matching on non-held-out validation rooms, reported as a subset and **not** compared with the full-split Table 3 numbers (60.32 static, 87.50 dynamic, 71.77 all; checked in the paper).
4. Design consequence to test: an explicit "no match" option plus a visibility check before calling anything removed. Ablated in Phase 4.

**Known obstacles.** Setup is Linux and conda with a 2022 PyTorch; `pytorch3d` 0.7.4 has no Windows build on its channel. The preprocessing scripts for 3RScan are missing from the repository and are only on the author's Google Drive, linked in issue 2. We run matching only, on CPU, and list every patch we make. Phase 0 check: encoder and matcher already run on this CPU (`runs/2026-12-26_ls_install_check/`). The FlyingShapes evaluation itself has not been run.

**Time box:** 2 days. **Fallback:** Rosen's persistence filter (released code, LGPL-3.0, small), with a diagnostic on treating "not detected" as "gone".

## 6. Disk budget: 10 GB total

| Item | Budget | Basis |
|---|---|---|
| Project environment (no deep learning) | 1.0 GB | Estimate |
| Living Scenes code, weights, CPU PyTorch | 1.5 GB | Installed today; E: free space went from about 33 to 32 GB |
| FlyingShapes | 0.5 GB | 100 MB zip known; unpacked size estimate |
| 3RScan raw, rolling window | 2.0 GB | About 49 MB per scan, see below. Raw files deleted after derived files are verified |
| 3RScan derived | 1.5 GB | Estimate |
| ObChange derived | 1.0 GB | Bags are streamed and never stored whole |
| Synthetic data and `runs/` | 0.7 GB | Estimate |
| Reserve | 1.8 GB | - |
| **Total** | **10.0 GB** | Free space checked before every download |

**3RScan size.** The full dataset is 94 GB. The official 2-scan sample gives 0.15 MB colour and 0.03 MB depth per frame, and the RIO paper gives about 363,000 frames over 1,482 scans. That works out to about 43 MB of frames plus 6 MB of labels per scan. This is an estimate until we measure one real scan. We skip the textured meshes.

**Download volume** (not stored all at once): 3RScan about 5.5 GB for roughly 112 scans, about 5.5 hours at 280 KB/s. ObChange kitchen, 3 visits: about 3.2 GB, about 3 hours at 324 KB/s. The two held-out ObChange rooms, 3 visits each: roughly 11 to 13 GB more, 9 to 11 hours, streamed and not stored. If they are not complete by 5 Jan we use the rooms we have and say so. Both speeds come from short tests and may drop. The full ObChange set is 117 GB and will not be downloaded.

## 7. Risks and fallbacks

| Risk | Likelihood | Fallback |
|---|---|---|
| 3RScan token late or never | High | ObChange plus synthetic. Ask whether anyone at Big Vision already has access (the terms allow sharing with colleagues who agree to them) |
| ObChange poses or labels unusable for 2D boxes | Medium, **not yet verified** | Checked on day 2, before anything depends on it |
| No depth device | High | Drop Tier B. Real replay clip comes from ObChange |
| Living Scenes evaluation does not run on FlyingShapes | Low to medium; the matcher already runs | 2-day box, then persistence filter |
| Few real rooms, wide intervals | Certain | Say so; paired comparisons; per-room results |
| Multiple hypotheses give no gain | Medium | Report it. A measured null result is acceptable |
| Label rules look self-serving | Medium | World truth is the main score; sensitivity table; your hand check |
| Slow downloads | High | Parallel connections, overnight, resumable, fewer scans per room |
| Phase 3 overruns | Medium | Cut list below |

**Cut in this order if late:** (1) every extra in the brief: viewer, HTTP API, scaling benchmark, detector test; (2) frozen image features; (3) Dockerfile; (4) own captures; (5) conformal risk control; (6) robustness curves beyond gap length and miss rate; (7) K-best hypotheses reduced to K = 2.

**Never cut:** causality tests, both baselines, held-out run, four failures, one reproduction, coverage beside accuracy, clean-clone check.

## 8. Decisions needed at Gate 0

1. This 16-day scope and the cut list.
2. The held-out rule in `docs/EVAL_PROTOCOL.md` section 3.
3. ObChange as the real-data route that does not depend on TUM.
4. The changed reproduction diagnostic in section 5.
