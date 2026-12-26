# Leakage audit

Started in Phase 1. "Avoided" needs a test; "disclosed" means it is in the data and we cannot remove it.

| Possible leak | Status | How |
|---|---|---|
| Code reads frames after the query time | **Avoided** | Reasoning code gets a `View` that holds only frames up to t. `tests/test_causality.py` changes, shuffles and deletes the future on disk; answers stay byte-identical |
| An answer cites a later frame | **Avoided** | Checked for every answer in every run; the run fails otherwise |
| A system reads ground truth | **Avoided** | Import test; answers are identical when the truth folder is absent |
| Case tags tell a system what kind of query it is | **Avoided** | Tags are stripped before a system sees the query; tested |
| Box IDs reveal identity | **Avoided** | Box names change from frame to frame, in synthetic data and in 3RScan. Tested for both: a 3RScan object gets many different box names, and the observation file holds no object ID or label (`tests/test_synthetic.py`, `tests/test_threerscan.py`) |
| Held-out rooms influence design | **Avoided so far** | Splits committed before any method code (`70b71ac`). The downloader and generator refuse held-out data. I drew two throwaway rooms from the held-out synthetic *families* (seed 99) to check that the shapes render; the held-out rooms themselves were not generated |
| 3RScan poses were refined using the whole recording | **Disclosed** | To be measured with added pose noise in Phase 4 |
| 3RScan visits are aligned using complete scans | **Disclosed** | Same |
| 3RScan visit order is assumed | **Disclosed** | No capture dates exist |
| Thresholds or calibration fitted on test data | Planned | Development rooms only, split by room, frozen by tag |
