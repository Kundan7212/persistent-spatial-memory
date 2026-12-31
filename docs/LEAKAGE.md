# Leakage audit

Started in Phase 1. "Avoided" needs a test; "disclosed" means it is in the data and we cannot remove it.

| Possible leak | Status | How |
|---|---|---|
| Code reads frames after the query time | **Avoided** | Reasoning code gets a `View` that holds only frames up to t. `tests/test_causality.py` changes, shuffles and deletes the future on disk; answers stay byte-identical. `tests/test_causality_real.py` does the same on three real rooms with the frozen settings |
| An answer cites a later frame | **Avoided** | Checked for every answer in every run; the run fails otherwise |
| A system reads ground truth | **Avoided** | Import test; answers are identical when the truth folder is absent |
| Case tags tell a system what kind of query it is | **Avoided** | Tags are stripped before a system sees the query; tested |
| Box IDs reveal identity | **Avoided** | Box names change from frame to frame, in synthetic data and in 3RScan. Tested for both: a 3RScan object gets many different box names, and the observation file holds no object ID or label (`tests/test_synthetic.py`, `tests/test_threerscan.py`) |
| Held-out rooms influence design | **Avoided within each test; disclosed between them** | Splits committed before any method code (`70b71ac`). The downloader and generator refuse held-out data. I drew two throwaway rooms from the held-out synthetic *families* (seed 99) to check that the shapes render; the held-out rooms themselves were not generated before the freeze. The *result* of the first test (weak on moved objects) is why there is a second version. Its rooms were never opened for the new design and it is not run on them; the second test uses other rooms, listed before `freeze-v3` (D38, D40) |
| 3RScan poses were refined using the whole recording | **Disclosed** | Adding a typical error of 3 cm and 1 degree to every frame lowers our accuracy at 80% coverage from 83.3% to 82.6% (`runs/v3_facts/robustness_3rscan.txt`; first version 0.9 points). The results do not depend on perfect poses, but this cannot show that no future information is in them |
| 3RScan visits are aligned using complete scans | **Disclosed** | Adding a typical 6 cm and 1 degree per visit lowers it to 83.0%, a smaller error of 3 cm to 81.9% (same file; first version 1.2 points for 6 cm) |
| 3RScan visit order is assumed | **Disclosed** | No capture dates exist |
| Thresholds or calibration fitted on test data | **Avoided** | Fitted on development rooms only, judged on left-out rooms, frozen by the tag `freeze-v1` and unchanged in `freeze-v2`; fitted anew on the same development rooms for the second version, `freeze-v3`. `scripts/heldout_run.sh` refuses changed code or settings and a second run |
| The robot recordings influence the method | **Avoided** | Method and settings were frozen on 28 December, the recordings fetched on the 31st. `robot/run.sh` refuses changed code or settings and a second run (D52) |
| Robot recordings: a picture's camera position is interpolated between recorded samples before *and after* it | **Disclosed** | Only single moments were fetched, so the nearest sample is some 40 ms away, at most 0.6 s. The robot itself had one at every moment. Filled in from its neighbours, a left-out moment is off by 0.8 mm (median), by 11 mm at most |
| Robot recordings: boxes come from surfaces labelled in a reconstruction of the whole visit | **Disclosed** | As on 3RScan. The correction that lays the labels onto each picture is kept apart from the input (`exact/`, read only for labels and scoring); the systems get the robot's own position, with its drift. Tested: the input holds no name of a thing |
| Development tables: identity weights of other rooms were fitted with the left-out room included | **Disclosed** | Small, and only in development numbers (D27) |
