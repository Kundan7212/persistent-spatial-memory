# Decision log

Newest last. "Proposed" means waiting for your approval at Gate 0.

## D1. Plan for 16 days, not 28 (2026-12-26, proposed)
- **Why:** the deadline is 2027-01-10. The brief's phases need 28 days.
- **Options:** compress every phase; or cut extras and keep the evaluation intact.
- **Choice:** cut extras. The cut list is in `docs/PLAN.md` section 7.
- **Consequence:** no viewer, HTTP API, scaling benchmark or detector test unless we finish early.

## D2. Nothing on the critical path depends on 3RScan (2026-12-26, proposed)
- **Why:** access needs an advisor's details and manual approval over a holiday; a public issue reports a token that never arrived.
- **Choice:** synthetic first, ObChange (CC-BY-4.0, no approval) as the real-data route, 3RScan if the token arrives by 3 January.
- **Consequence:** if 3RScan misses the cut-off, real evidence rests on few rooms and has no room-level interval.

## D3. The Poco M2 is not used as a depth device (2026-12-26, proposed)
- **Evidence:** not on the ARCore list; no gyroscope or time-of-flight sensor in published specs.
- **Rejected:** predicting depth from its RGB video. That is not sensor depth.
- **Consequence:** Tier B is dropped unless a device with LiDAR or structured-light depth is borrowed.

## D4. Change the reproduction diagnostic (2026-12-26, proposed)
- **Brief's version:** of the instances left unmatched, how many were never observed?
- **Problem:** the released matcher has no rejection threshold, so "unmatched" only reflects different object counts. Seen in `lib_more/matcher_new.py`, and confirmed by running it: `runs/2026-12-26_ls_install_check/output.txt`.
- **New version:** how often is an absent object matched to something else anyway, and was its old spot actually seen empty?
- **Expected use:** decides whether we need an explicit "no match" option and a visibility check.

## D5. Reproduce on FlyingShapes first (2026-12-26, proposed)
- **Why:** 100 MB, no approval, and it is the authors' own Table 2 test set.
- **Consequence:** the reproduced number is on synthetic objects. The report must say so.

## D6. Score world truth and evidence support separately (2026-12-26, proposed)
- **Why:** a lucky guess is right but unsupported. One combined score would hide that.
- **Consequence:** main accuracy uses world truth, which no labelling rule of ours can influence. Support labels feed the abstention metrics only.
