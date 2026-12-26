# Status

Last updated: 2026-12-26, Phase 0 revised for 3RScan access and the 30 January deadline. **Waiting at Gate 0 for your approval.**

## Done, with evidence
| Item | Evidence |
|---|---|
| Assignment read (3 pages), requirements traced | `docs/REQUIREMENTS.md` |
| Private repository | https://github.com/Kundan7212/persistent-spatial-memory (anonymous request returns 404) |
| Machine checked | `docs/PLAN.md` section 1 |
| Brief checked against sources | `docs/SOURCES.md` |
| Living Scenes install check | `docs/SOURCES.md` section 2, script in `repro/living_scenes/install_check.py` |
| 3RScan download, labels, poses, depth and alignment checked on two development visits | `runs/2026-12-26_3rscan_probe/`, scripts in `repro/threerscan_probe/` |
| Plan and evaluation protocol, version 2 | `docs/PLAN.md`, `docs/EVAL_PROTOCOL.md`, `docs/DECISIONS.md` D7 to D11 |

No method code exists. No method result has been measured. No validation or test file has been downloaded.

## Open problems
- 3RScan frames are sparse stills without timestamps. Protocol changed; effect on matching not yet known.
- The data check covers one room only.
- No depth device.
- ObChange: poses and label projection not yet verified.
- Living Scenes 3RScan preprocessing scripts: seen in the author's Drive listing, not yet opened.

## What only you can do

| # | Task | By |
|---|---|---|
| 1 | Approve or change the four decisions in `docs/PLAN.md` section 8 | **27 Dec** |
| 2 | Ask Big Vision: exact time on 30 January; reviewers' GitHub usernames; whether using Claude is fine alongside Codex | 28 Dec |
| 3 | Leave the laptop on and awake overnight: 2 nights for development rooms, 2 nights around 3-6 Jan, 2 nights around 16-19 Jan | From 27 Dec |
| 4 | Check 30 query labels with me, about 45 minutes | 2 Jan |
| 5 | Say whether you can borrow a real depth device (iPhone or iPad Pro with LiDAR, RealSense, Kinect) | 9 Jan |
| 6 | Approve tolerance, threshold and the freeze tag | 21 Jan |
| 7 | Decide whether any 3RScan image goes in the report, after we reread the terms together | 24 Jan |
| 8 | Read the report draft; answer the practice questions | 25-27 Jan |
| 9 | Invite reviewers, submit | 28 Jan (deadline 30 Jan) |

## Next step
After approval: Phase 1, starting with the environment, frame schema, `AsOfStore` and causality tests, and the development download overnight.
