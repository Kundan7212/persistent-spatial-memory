# A match that later frames overturn (bonus B2)

`uv run psm overturn` replays it. Room 74 of `configs/bonus_exchange.yaml`, cut at t=1009.

- **Question:** is the green rack boxed in the first visit (A) the object boxed at t=1000 in the second visit (B)?
- **First match, wrong:** "same", confidence 0.98 at t=1001.67. B is a red rack seen from very close. The green rack is visible through it, so its box and depth cover both.
- **What the new frames show:** by t=1006.33 the camera has seen both racks apart, in separate boxes. The red one stands where the red rack stood in the first visit.
- **Revised match, right:** "different", confidence 0.66 at t=1007.33, rising to 0.92 by t=1009. In between the answer is "unknown". The proof is that both racks were boxed together in the first visit (`syn_dev_74_v0_0047`).
- **The old question at its old time still gives the old answer,** byte for byte.

Found by `scripts/find_overturned.py`, not staged. The same search also lists right matches that were dropped by mistake; see D30.
