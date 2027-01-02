# Source check (Phase 0)

All checked on 2026-12-26. "Read" means I read the relevant parts of the paper or code itself. "Abstract" means only the abstract page. "Search only" means it appeared in a search summary and is **unverified**. "The brief" is the outline this project started from; it is not part of this repository.

## 1. 3RScan

| Question | Finding | Source |
|---|---|---|
| Access | **Available since 2026-12-26.** Google form (name, affiliation, advisor, project description), then a [download script](https://gist.github.com/WaldJohannaU/55f5e35992ea91157b789b15eac4d432), read. It uses no token | [Form](https://forms.gle/NvL5dvB4tSFrHfQH6) linked from the [project page](https://waldjohannau.github.io/RIO) |
| Access problems | Open issue 29 (2026-04-16): token not received, no reply shown | [Issues](https://github.com/WaldJohannaU/3RScan/issues) |
| Terms | Non-commercial research and education only. A for-profit employer is also bound. Colleagues may use the data if they accept the terms first. The form does not say whether images may appear in a report | Form text, read |
| Licence label | The official download script says CC BY-NC-SA 4.0. The separate [terms PDF](http://campar.in.tum.de/public_datasets/3RScan/3RScanTOU.pdf), read, names no licence and does not mention redistribution. We follow the stricter reading: no redistribution | [Survey](https://hpicgs.github.io/multi-temporal-point-cloud-datasets-survey/details/3RScan.html) |
| Size | 1,482 scans, 478 rooms, 94 GB (one user measured 85 GB) | README, survey, issue 20 |
| Layout | Per scan: `sequence.zip` (colour, depth, pose per frame, `_info.txt`), labelled mesh `.ply`, `semseg.v2.json`, textured mesh | README, FAQ, sample zip index |
| File sizes | Official 2-scan sample zip, 40 MB. Per frame: 0.15 MB colour, 0.08 MB depth (0.03 MB zipped). Labelled mesh 5.4-5.9 MB. The sample has only 51 frames per scan, so it does not give a full `sequence.zip` size | Index of `3RScan.v2.zip`, read by range request |
| Real file sizes | `sequence.zip` averages 43 MB over all 157 validation visits (largest 213 MB) and 53 MB over 90 sampled train visits. Labelled mesh about 4 MB | Server file sizes, no download |
| Frames | Numbered, **no timestamps**. 224x172 depth, 960x540 colour. The one frame viewed was stored sideways and blurred. 183 and 186 frames in the two visits checked | Probe, FAQ |
| Label and depth agreement | Front surfaces: median error 17 mm, about 90% within 10 cm. 26-28% of depth pixels are empty | Probe, 2 visits of 1 train room |
| Alignment between visits | 42 mm median, 183 mm at the 90th percentile between unchanged surfaces. Transforms are in **metres**, although the FAQ says millimetres | Probe |
| Splits | 385 train, 47 validation, 46 test rooms | `3RScan.json`, counted by script |
| Removals | Train 446, validation 96, **test 0**. The test split has no removal labels, and Living Scenes says its ground truth server is no longer maintained | `3RScan.json`; Living Scenes, footnote |
| `ambiguity` field | Exists. Present in 156 train and 19 validation rooms | `3RScan.json` |
| Capture dates | None in `3RScan.json`. The reference is "usually the most complete or the first scan" | FAQ, file inspection |
| Poses | Bundle-adjusted offline with loop closure | [RIO paper](https://arxiv.org/abs/1908.06109), read |

Only totals were printed for validation and test rooms, and no validation or test file was downloaded. The full entries I looked at are train rooms. Probe scripts: `repro/threerscan_probe/`. Output: `runs/2026-12-26_3rscan_probe/`.

## 2. Living Scenes (CVPR 2024)

| Question | Finding |
|---|---|
| Table 3 numbers | **Correct**: 60.32 static, 87.50 dynamic, 71.77 all ([arXiv 2312.09138](https://arxiv.org/abs/2312.09138), read) |
| Code and weights | Public, MIT. Last commit July 2024. Weights file 88.8 MB is in the repository |
| Missing pieces | 3RScan preprocessing scripts are not in the repository. The author links them in [issue 2](https://github.com/GradientSpaces/LivingScenes/issues/2) (`gen_pc_scan.py`, `process_rescan.py`, `gen_object_mesh.py`, `utils.py`). `gen_pc_scan.py` and `process_rescan.py` opened and read on 2026-12-26; the other two not. Ours is a Python version of the same steps: back-project depth, keep every 15th point, take the label of the nearest mesh vertex (theirs: first vertex of the nearest triangle) |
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

**Checked on 31 December** (partial reads of the archives): each recording is one ROS bag of about 50 s at 30 pictures per second, 640 x 480 colour and depth of the same camera, with calibration, a real clock and the robot's transforms into one map frame for all visits. Labels are surface points of each object in that frame. In the first 20 frames of kitchen `scene6` the depth lies 0 and 1 mm (median) from the labelled surface of the two objects in view. There are no look-alikes: a repeated name is one object seen in several reconstructions. Sizes inside the archives, `scene2` to `scene6`: kitchen 5.5 GB, living area 10.7 GB, office about 7 GB. The server allows partial reads, but answers "too many requests" to several at once.

**Used on 31 December, with the rules of D52.** Paper: E. Langer, T. Patten, M. Vincze, *Where Does It Belong? Autonomous Object Mapping in Open-World Settings*, Frontiers in Robotics and AI 9, 2022, [828732](https://doi.org/10.3389/frobt.2022.828732). Data: E. Langer, *ObChange*, version 1, [10.48436/y3ggy-hxp10](https://doi.org/10.48436/y3ggy-hxp10).
- Taken: kitchen and living area, recordings `scene2` to `scene6`, three moments per second (2,269 in all), and the label files: 2.5 GB of traffic. On disk 1.3 GB (pictures 0.57, labels 0.18, converted rooms 0.56); the rooms with a detector's boxes link to the same pictures.
- How: `robot/fetch.py` reads the compressed recordings from the middle and takes only the blocks with the wanted moments, one request at a time, at the pace the server asks for. Whole files would have been 16 GB.
- Kept in `data/robot/` (not in git). The colour pictures are saved as JPEG (quality 95, no colour thinning), the depth pictures with their original values as PNG.
- Pictures from it in the report: `report/figures/ask_*.jpg` and `room_robot.jpg` (cropped, boxes added), and those of `showcase/`. The report names the author and the licence beside them.
- Four names corrected: two visits to the living area use other letters for the same stacking cups (D52, rule 21). Sizes of these cups: B. Calli and others, *Benchmarking in Manipulation Research: The YCB Object and Model Set and Benchmarking Protocols*, 2015, [1502.03143](https://arxiv.org/abs/1502.03143), table of objects, read.
- What the licence asks for (credit, link, a note of what was changed) stands beside every picture that is shown: report, README, `showcase/README.md`, `data_robot/obs/*/manifest.json`.
- People: none in the pictures, except shoes and lower legs mirrored in the door of the microwave.

**Other real datasets looked at on 31 December, for a second test:**

| Dataset | Why not |
|---|---|
| [ETH ASL change detection](https://projects.asl.ethz.ch/datasets/change-detection/), CC BY 4.0 | Repeated visits with depth and poses, 7.0 to 31.0 GB, but no labels of objects |
| [MultiScan](https://3dlg-hcvc.github.io/multiscan) | CC BY-NC, needs an account; no statement that object numbers last over scans |
| [SceneDiff](https://arxiv.org/abs/2512.16908) | Colour video pairs, no depth, no poses |
| [FOCUS](https://arxiv.org/html/2610.05639v1) | Closest to our questions, but simulated, and no download found |
| Rescan | No poses and no licence |
| KTH long-term dataset | Fits best on paper, but its server could not be reached |

## 6. Phone

| Check | Result |
|---|---|
| ARCore device list | Poco M2 **not listed**. Poco M2 Pro is listed, and is a different phone ([Google](https://developers.google.com/ar/devices)) |
| Sensors | Accelerometer, proximity, compass. **No gyroscope listed** ([GSMArena](https://www.gsmarena.com/xiaomi_poco_m2-10434.php)) |
| Depth camera | "2 MP depth", f/2.4. No source describes it as time-of-flight |

Any sensor-test app could confirm the gyroscope.

## Classic references (bibliographic record checked on Crossref or arXiv, not read)

- Kuhn 1955, Hungarian method, [10.1002/nav.3800020109](https://doi.org/10.1002/nav.3800020109)
- Reid 1979, multiple-target tracking, [10.1109/tac.1979.1102177](https://doi.org/10.1109/tac.1979.1102177)
- Rosen, Mason and Leonard 2016, persistence filter, [10.1109/icra.2016.7487237](https://doi.org/10.1109/icra.2016.7487237)
- Geifman and El-Yaniv 2017, selective classification, [arXiv 1705.08500](https://arxiv.org/abs/1705.08500)
