# Defense notes

Plain-language answers you should be able to give yourself. Updated at every gate.

## Phase 0

**Why not simply use 3RScan?**
It is the best public match for this problem, but access needs approval we do not control. We planned so that a missing token weakens the evidence without stopping the work.

**What assumption changes when objects can move out of sight?**
Many matching methods assume that everything seen in visit 1 is somewhere in visit 2, or else was removed. Once objects can move out of sight there is a third case: it is still there and we did not look. A method that cannot say "not seen" will either match it to a wrong object or call it removed.

**What did you find in the released Living Scenes code?**
The matcher keeps pairing objects until one list runs out. It never says "this has no match". Its reported recall only counts objects present in both visits, so this behaviour does not show up in the score. That is a limit of the metric for our use, not an error in the paper.

**Why two scores, world truth and support?**
If I guess that a bin has not moved and I am lucky, the answer is right but I had no evidence. One score would reward the guess. Two scores show it.

**Why is 80% coverage awkward?**
If 30% of questions cannot be answered, answering 80% forces at least 12.5% of the answers to be unsupported, for any method. So we also show the operating point we would actually use.

**Does passing the causality test prove there is no future leakage?**
No. It proves our code does not read future frames. 3RScan's camera poses were optimised offline using the whole recording, so some future information is already in the data.

**Is visibility reasoning your new idea?**
No. HiPer, SafeVantage and EvolvingNav (all 2026) use related ideas. Our contribution is the causal, per-query evaluation and the forced-match diagnostic.

## Questions to try without looking
1. A box is missing from a frame. Name three different reasons, and what each should do to the memory.
2. Two identical bins are found exactly where they were yesterday. Can you be certain they were not swapped? What do we assume?
3. Why is the position tolerance chosen using true identities?
