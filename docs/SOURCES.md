# Source check (Phase 0)

All checked on 2026-12-26. "Read" means I read the relevant parts of the paper or code itself. "Abstract" means only the abstract page. "Search only" means it appeared in a search summary and is **unverified**.

## 1. 3RScan

| Question | Finding | Source |
|---|---|---|
| Access | Google form. Needs name, affiliation, **advisor's name and email**, project description. Manual approval | [Form](https://forms.gle/NvL5dvB4tSFrHfQH6) linked from the [project page](https://waldjohannau.github.io/RIO) |
| Access problems | Open issue 29 (2026-04-16): token not received, no reply shown | [Issues](https://github.com/WaldJohannaU/3RScan/issues) |
| Terms | Non-commercial research and education only. A for-profit employer is also bound. Colleagues may use the data if they accept the terms first. The form does not say whether images may appear in a report | Form text, read |
| Licence label | A third-party survey lists CC BY-NC-SA 4.0. **Not confirmed** at an official source | [Survey](https://hpicgs.github.io/multi-temporal-point-cloud-datasets-survey/details/3RScan.html) |
| Size | 1,482 scans, 478 rooms, 94 GB (one user measured 85 GB) | README, survey, issue 20 |
| Layout | Per scan: `sequence.zip` (colour, depth, pose per frame, `_info.txt`), labelled mesh `.ply`, `semseg.v2.json`, textured mesh | README, FAQ, sample zip index |
| File sizes | Official 2-scan sample zip, 40 MB. Per frame: 0.15 MB colour, 0.08 MB depth (0.03 MB zipped). Labelled mesh 5.4-5.9 MB. The sample has only 51 frames per scan, so it does not give a full `sequence.zip` size | Index of `3RScan.v2.zip`, read by range request |
| Splits | 385 train, 47 validation, 46 test rooms | `3RScan.json`, counted by script |
| Removals | Train 446, validation 96, **test 0**. The test split has no removal labels, and Living Scenes says its ground truth server is no longer maintained | `3RScan.json`; Living Scenes, footnote |
| `ambiguity` field | Exists. Present in 156 train and 19 validation rooms | `3RScan.json` |
| Capture dates | None in `3RScan.json`. The reference is "usually the most complete or the first scan" | FAQ, file inspection |
| Poses | Bundle-adjusted offline with loop closure | [RIO paper](https://arxiv.org/abs/1908.06109), read |

Only totals were printed for validation and test rooms. The one full entry I looked at is a train room.

## 2. Living Scenes (CVPR 2024)

| Question | Finding |
|---|---|
| Table 3 numbers | **Correct**: 60.32 static, 87.50 dynamic, 71.77 all ([arXiv 2312.09138](https://arxiv.org/abs/2312.09138), read) |
| Code and weights | Public, MIT. Last commit July 2024. Weights file 88.8 MB is in the repository |
| Missing pieces | 3RScan preprocessing scripts are not in the repository. The author links them in [issue 2](https://github.com/GradientSpaces/LivingScenes/issues/2) (`gen_pc_scan.py`, `process_rescan.py`, `gen_object_mesh.py`, `utils.py`). Listing seen, files not yet opened |
| Paper versus code | Paper: Hungarian matching. Released evaluation: greedy `sequential_matcher`. Neither rejects a poor match |
| What recall ignores | Only objects present in both visits are scored, so false matches to absent objects do not count |
| Old packages | PyTorch 1.13.0 for CUDA 11.6 still on conda. `pytorch3d` 0.7.4 and `nvidiacub`: Linux builds only |
| Data needing no approval | [FlyingShapes](https://github.com/GradientSpaces/LivingScenes#flyingshape), 100 MB, used for Table 2 (paper: instance recall 88.75) |
| **Does it run today?** | **Partly.** Matching runs on this laptop's CPU with Python 3.13 and PyTorch 2.16: weights load, encoder and matcher files unmodified. Replaced or skipped: two `pytorch3d` functions, the mesh and registration helpers, package start-up code, CUDA loading. Meshing and registration were **not** tested, nor was the authors' conda install. Output: `runs/2026-12-26_ls_install_check/output.txt` |
| Forced matches | In the same check, three of six objects were replaced by new shapes. All 3 absent objects were matched to something anyway. **Random shapes, one trial: this shows the behaviour, not a rate** |

## 3. The four recent preprints in the brief

All four exist.

| arXiv | Real title | What matters to us | Depth of check |
|---|---|---|---|
| [2607.09267](https://arxiv.org/abs/2607.09267) | REMIND: RE-Identification with Memory for INDoor Navigation | Re-identifies objects after long gaps from RGB only, with an ambiguity safeguard. The abstract says the dataset is released, but the code README says datasets are not included | Parts read |
| [2610.10538](https://arxiv.org/abs/2610.10538) | Never Look Back: Understanding Persistence in 3D Object Memory from Egocentric Videos (system name: Ledger) | Records a move only after repeated evidence. Code needs a 24 GB GPU, so we cannot run it | Abstract, README |
| [2611.07662](https://arxiv.org/abs/2611.07662) | Which Objects Stay? Learning Hierarchical Persistence Beliefs... (system name: HiPer) | **Closest to our work.** Uses the 47 3RScan validation rooms. Reports that only 23 objects leave, and in only 7 of their 46 absent observations was the spot actually seen, because later scans mostly do not look there | Parts read |
| [2612.06469](https://arxiv.org/abs/2612.06469) | DejaVenu: Metric-Free Dynamic Spatial Memory... | Argues against metric maps. A useful opposing view | Abstract |

HiPer's 23 and our metadata count of 96 validation removals differ. I do not know their counting rule, so the two should not be compared.

## 4. Newer and related work the brief does not list

| Work | Relevance | Depth of check |
|---|---|---|
| [ReScene4D](https://arxiv.org/abs/2601.11508), CVPR 2026 | Consistent identities across sparse 3RScan scans; code public, MIT | Abstract |
| [AbstainEQA](https://arxiv.org/abs/2512.04597) (search result lists CVPR 2026) | Benchmark for saying "I don't know" in embodied question answering | Abstract |
| [SafeVantage](https://arxiv.org/abs/2609.36906), 2026 | Keeps "where I saw support" apart from "where I have looked", then answers yes, no or abstain. Very close to our visibility idea | Abstract |
| [EvolvingNav](https://arxiv.org/abs/2609.39166), 2026 | Down-weights a remembered location using visibility-conditioned negative evidence | Abstract |
| [DialogMem](https://arxiv.org/abs/2610.24767), AAAI 2027 | Memory and question answering over posed RGB-D | Abstract |
| [Out of Sight, Not Out of Mind](https://arxiv.org/abs/2404.05072) | Lift, match and keep. Code public, MIT, but needs EPIC-KITCHENS video | Parts read |
| [Khronos](https://arxiv.org/abs/2402.13817), [ConceptGraphs](https://arxiv.org/abs/2309.16650), [Panoptic Multi-TSDFs](https://arxiv.org/abs/2109.10165), [Conformal Risk Control](https://arxiv.org/abs/2208.02814) | Foundations named in the brief | Abstract |
| FindingDory, MeMoREval, WorldLines | Memory benchmarks | Search only, **unverified** |

**What this means for novelty.** Visibility-aware persistence and abstaining under partial views have both been published this year. We should not claim either idea as new. What we can defend is a careful, causal, per-query evaluation, and the forced-match diagnostic.

## 5. Real data that needs no approval

[ObChange](https://researchdata.tuwien.ac.at/records/y3ggy-hxp10), TU Wien, **CC-BY-4.0**. An HSR robot with an Asus Xtion RGB-D camera visits five rooms at least five times each. Static, moved, removed and new objects can be told apart. 117 GB in total; kitchen has 6 visits at about 1.1 GB zipped each. Raw recordings are described as holding colour, depth, intrinsics and the robot's transforms.

**Not yet verified:** pose quality, whether surface labels can be projected into frames, whether any room contains look-alike objects.

## 6. Phone

| Check | Result |
|---|---|
| ARCore device list | Poco M2 **not listed**. Poco M2 Pro is listed, and is a different phone ([Google](https://developers.google.com/ar/devices)) |
| Sensors | Accelerometer, proximity, compass. **No gyroscope listed** ([GSMArena](https://www.gsmarena.com/xiaomi_poco_m2-10434.php)) |
| Depth camera | "2 MP depth", f/2.4. No source describes it as time-of-flight |

You can confirm the gyroscope with any sensor-test app.
