# Limitations

- Everything measured so far is on **synthetic** rooms. It says nothing about real rooms.
- Synthetic rooms are plain: single-colour objects on a grey floor, nothing stacked, no people.
- The reported position is the centre of the *visible surface*, not of the object. Error is largest for open racks (`runs/phase1_synthetic_dev/perception_check.txt`). To be improved in Phase 3; both baselines share it.
- The colour descriptor is weak: about a quarter of same-object pairs fall outside the matching gate.
- The synthetic development set happens to contain no silent swap; only a unit test covers it. Its 9 undetectable queries all come from one room where a bin was removed and an identical one appeared.
- Labels rest on rules we wrote. A hand check by a person is prepared but not yet done.
