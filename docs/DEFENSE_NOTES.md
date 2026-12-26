# Defense notes

Plain-language answers you should be able to give yourself. Updated at every gate.

## Phase 0

**Why 3RScan as the main dataset, and what is wrong with it?**
Real rooms, revisited, with labels that follow each object between visits. Its weak points: the frames are spaced-out stills with no clock, visits are aligned to a few centimetres and not exactly, and the poses were refined offline using the whole recording.

**Why 20 held-out rooms?**
Before writing any method we took every eligible validation room with a look-alike that moved or with a removal, plus four ordinary ones chosen by a hash. More rooms means a narrower interval. The mix is deliberately hard, so it is not an average over 3RScan.

**How did you know the alignment was in metres when the documentation says millimetres?**
We tried both on real geometry. Unchanged walls and furniture line up to about 4 cm in metres and are about 28 cm apart in millimetres.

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
4. A cushion moved, but depth at its old spot still shows a surface 5 cm behind. What can the system say, and why not "still there"?
