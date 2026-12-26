# Experiments

| Run | What | Notes |
|---|---|---|
| `runs/2026-12-26_ls_install_check` | Living Scenes encoder and matcher on CPU | Behaviour only, not a result |
| `runs/2026-12-26_3rscan_probe` | Two development visits of 3RScan | Data check |
| `runs/phase2_3rscan_dev` | Both baselines, 12 real development rooms, 720 queries | Provisional tolerance and threshold, uncalibrated |
| `runs/phase2_3rscan_facts` | Checks of 3RScan annotations, the seen-empty rule, matching settings, best possible position score | Development rooms, reads truth |
| `runs/repro_flyingshapes` | Living Scenes Table 2 on CPU, greedy and Hungarian | Full test set; all four published numbers matched |
| `runs/repro_3rscan` | Living Scenes matching and our diagnostic, 27 validation rooms that are not held out | Subset with our own preprocessing. **Not** comparable with Table 3. One third of the matching was rerun: identical |
| `runs/repro_3rscan_dev` | Living Scenes matching and our diagnostic, trial run | Training-split rooms. **Not** comparable with the paper |
| `runs/phase2_obchange_check` | Object names in ObChange recordings | Led to D20 |
| `runs/phase1_synthetic_dev` | Both baselines, 16 synthetic development rooms, 960 queries | Provisional tolerance and threshold, uncalibrated |
