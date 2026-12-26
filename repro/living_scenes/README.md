# Living Scenes: reproduction and diagnostic

Paper: [Living Scenes](https://arxiv.org/abs/2312.09138). Code and weights: MIT. CPU only. Matching only: registration and reconstruction are not reproduced.

| Script | Environment | What |
|---|---|---|
| `install_check.py` | theirs | Encoder and matcher load and behave |
| `flyingshapes.py` | theirs | Table 2, instance recall |
| `flyingshapes_check.py` | ours | Recount by object ID, and the interval on the Hungarian gain |
| `prepare.py` | ours | Object point clouds from 3RScan, and what the camera saw at each old place |
| `match.py` | theirs | Encode and match; saves similarities |
| `score.py` | ours | The authors' recall, then our diagnostic |

`common.py` replaces packages that have no Windows build. One replacement does matter for matching: farthest point sampling and nearest neighbours, rewritten in plain PyTorch. The encoder, the weights and the matcher are the authors' own, unmodified.

```
LS=third_party/LivingScenes; W=third_party/dl/LivingScenes_latest.pt; PY=third_party/ls_venv/Scripts/python
$PY repro/living_scenes/flyingshapes.py $LS $W data/flyingshapes/FlyingShapes runs/repro_flyingshapes/matches.json

uv run python repro/living_scenes/prepare.py splits/3rscan_repro.json data/3rscan/raw/repro data/3rscan/meta/3RScan.json $LS/cate_to_use.txt data/3rscan/ls_repro
$PY repro/living_scenes/match.py $LS $W data/3rscan/ls_repro runs/repro_3rscan/matches.json
uv run python repro/living_scenes/score.py $LS data/3rscan/meta/3RScan.json data/3rscan/ls_repro runs/repro_3rscan/score.json runs/repro_3rscan/matches.json
```

**Differences from the authors.** Their 3RScan preprocessing is C++ and Python linked from an issue; ours is a Python version of the same steps. We use 27 validation rooms, not all 47, because the other 20 are our held-out test. So our 3RScan recall is **not** comparable with their Table 3.

The committed 3RScan matches were made in three parallel parts (`match.py ... matches_0.json 0 3`, then `1 3` and `2 3`); `score.py` accepts several match files. Rooms where a visit has no usable object are skipped, as in the authors' code, and the scorer prints how many.
