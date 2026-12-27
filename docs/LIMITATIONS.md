# Limitations

- On real rooms the boxes and their identities within a frame come from 3RScan's labels, with noise added. No detector has been tested.
- 3RScan does not record what happened to many objects missing from a later scan. We ask no "left or right now" question about them, so the hardest real cases are partly left out (D15).
- "Seen empty" is wrong for 3 of 966 places where the object had not moved, and finds 51 of 189 places an object had left (`runs/phase2_3rscan_facts/seen_empty.txt`).
- The 3RScan reproduction covers 27 of the 47 validation rooms, 19 of them with usable objects, and uses our Python version of the authors' preprocessing. It does not reproduce Table 3. Only Table 2 is reproduced.
- The forced-match rate rests on 143 objects in few rooms, so its interval is wide (19 to 45%).
- On real rooms, 7.8% of boxes give no position, mostly because the depth image has holes there.
- "Last seen" positions on real rooms are limited by partial views, not only by memory (D19).
- Our method rarely recognises a real object that moved to a new place: without class names or learned features, looks are too weak. It then says "unknown" (D24).
- On real rooms, 108 of 582 frames in which our method calls a trusted place empty are wrong (`runs/phase3_facts/memory_3rscan.txt`).
- The method knows that nothing moves during a 3RScan visit; the baselines are not told. The confidence levels are partly set by hand and not yet calibrated.
- Development results come from the rooms the method was built on. Only the held-out run can confirm them.
- `greedy_map` and `persistence_map` follow published rules but are not the original systems: they use colour instead of CLIP or DINOv2 features. Learned features might help them, and our method too (D26).
- On synthetic rooms our method is not clearly better than `persistence_map`.
- Synthetic rooms are plain: single-colour objects on a grey floor, nothing stacked, no people.
- The reported position is the centre of the *visible surface*, not of the object. Error is largest for open racks (`runs/phase1_synthetic_dev/perception_check.txt`). To be improved in Phase 3; both baselines share it.
- The colour descriptor is weak: about a quarter of same-object pairs fall outside the matching gate.
- The synthetic development set happens to contain no silent swap; only a unit test covers it. Its 9 undetectable queries all come from one room where a bin was removed and an identical one appeared.
- Labels rest on rules we wrote. A hand check by a person is prepared but not yet done.
