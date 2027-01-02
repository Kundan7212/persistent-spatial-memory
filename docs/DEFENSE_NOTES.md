# Defense notes

Plain-language answers you should be able to give yourself. Updated at every gate.

**Start with the parts "The method at a whiteboard" and "The second version".** That is the submitted method (tag `freeze-v3`). The parts before it grew with the first version (tag `freeze-v2`); where a number belongs only to the first version, the answer says so.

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

## Phase 1

**How do you guarantee an answer never uses the future?**
The reasoning code is handed a `View` that physically contains only frames up to the query time. Tests then change, shuffle and delete the later frames on disk and require the earlier answers to be identical byte for byte. A separate check fails the run if any cited frame is later than the query.

**How do you decide that a question cannot be answered?**
We ask whether two different stories would give the same pictures. A blue bin is lost and a similar bin turns up elsewhere: one bin that moved, or two bins? Until the first spot is seen again, both fit, so the right answer is "unknown". Bin still there: two bins. Spot empty: it moved.

**What can still fool you?**
Someone swaps two identical bins, or takes one away and puts an identical one elsewhere. No camera could notice. We count those cases and leave them in the scores.

**Are your baselines weak on purpose?**
No. They get the same boxes, positions and colours as our method will. When I found one giving full confidence to every colour mismatch, I made its score graded, because that would have made its 80% coverage number arbitrary.

**What did the baselines show?**
On synthetic rooms the last-sighting baseline answers most unanswerable identity questions anyway. The latest-view baseline is cautious but cannot reach 80% coverage. That gap is what our method has to close. These are provisional development numbers.

### Questions to try without looking
5. A bin's old spot is empty and a similar bin stands elsewhere. Why is one empty frame not enough for us?
6. Why is "accuracy 71%" meaningless without "answered 59%"?
7. The baseline did better on rooms *with* look-alikes. Why was that not a sign that look-alikes are easy? (Hint: racks.)

## Phase 2

**What does the literature already do, and what is left for you?**
Keeping "looked and it was empty" apart from "did not look" is published (Khronos, HiPer, SafeVantage). So is declining to answer. I use both and claim neither. What I add is the test: for every question, a label saying whether the frames could settle it, and proof that no answer used the future.

**Did you reproduce a published number?**
Yes. Living Scenes, Table 2: 88.75% in the paper, 88.75% here, with their weights and matcher on the full test set, on a CPU. The match is exact because nothing is trained or sampled at random. I recounted it from the saved matches using the dataset's own object IDs.

**Did you find anything the paper does not say?**
Two things. The table comes from a greedy matcher, while the text describes Hungarian matching; real Hungarian matching is about 2 points better. And swapping two identical shapes is counted as an error, although nobody could tell them apart. Neither is a mistake in their conclusion.

**What assumption breaks when objects can move out of sight?**
That whatever has no partner was removed. In the paper's words, unmatched instances are treated "as removed or added". On 27 real validation rooms their matcher left 137 objects unmatched. 53 (39%) were still in the later scan, and for another 61 (45%) the camera never had a proper view of the old place. So "removed" was wrong for the first group and unsupported for the second.

**What does the matcher do with an object that is not there?**
It often pairs it with something else: 38 of 143 times (27%, interval 19 to 45%). The published recall cannot show this, because it only counts objects present in both visits. A similarity threshold does not solve it: keeping 80% of the true matches still lets 42% of the forced ones through.

**Did you reproduce Table 3 as well?**
No, and I do not claim it. I used 27 of the 47 validation rooms, because the other 20 are my held-out test, and I rewrote their preprocessing in Python. My 72.55% and their 71.77% are close, but they are measured on different rooms.

**Why is your baseline so much worse on real rooms?**
Two measured reasons. Colour barely separates real objects: across visits, 18% of same-object pairs pass the matching gate and so do 13% of different ones. And the camera often sees only part of an object, so its position is off by 0.3 m (median).

**Did you tune the baseline fairly?**
Yes. I wrote the rule first, then tried seven settings. The original ones won. I had expected a looser gate to help, and it did not.

**How do you know what really happened to an object in 3RScan?**
Sometimes nobody knows. The dataset lists annotated moves and removals, but many objects missing from a later scan have no explanation. I ask no "left or right now" question about those instead of guessing.

**How often is "seen empty" wrong?**
For 3 of 966 places where the object had not moved. It finds 51 of the 189 places an object had left; at the others the camera did not look well enough. That is the safe direction to fail in.

### Questions to try without looking
8. A scan has no chair where one stood before. Give three explanations. Which ones may a memory call "gone"?
9. With perfect identity, only 37% of positions are within 0.25 m. Is that a memory problem? How did we find out?
10. Why does Living Scenes' recall not show its forced matches?
11. Why was the tuning rule written down before the sweep?
12. HiPer already checks visibility. What is your contribution, in one sentence?

## Phase 3

**How does your method work, in four sentences?**
Boxes are grouped into "stays": one object at one place in one visit. Each pair of stays gets a score for being the same object, and the 100 best ways of grouping them are kept (30 in the first version). A remembered place counts as empty only if later frames looked through it. If something seen later could be the same object and nothing rules it out, the answer is "unknown".

**What decides whether two stays are the same object?**
Mostly place. If the same place holds a similar surface in the next visit, and it was not seen empty in between, it is the same object. For something at a new place only looks and size are left, and on real rooms those are weak.

**Is this machine learning?**
Only a little: three logistic models with five to seven inputs, one with two, and one cost for "a new object". That is 25 numbers, and I can read every one. No images are used for training and no network is involved.

**How do you know the weights did not just memorise your rooms?**
On the development rooms, every room is answered with weights fitted on the others. I found an error in exactly this step, late, and repaired it (see "What was wrong with your development tables?"). But I also chose rules by hand while looking at these rooms, so only the held-out runs are a real test. Their rooms were in no fit.

**Is the comparison with the baselines fair?**
They get the same frames, boxes, positions and colours. My method uses more of the depth data, was fitted on development rooms, and knows that a 3RScan visit is still. That is the point of a method, but I say it openly.

**What changed your design most?**
Two measurements. Colour hardly helps on real rooms, so I moved to 3D place. And when a later look-alike existed, my "last seen" answers were right only 25% of the time, so that case now gives "unknown".

### Questions to try without looking
13. Why is a place seen empty only believed for objects seen in three or more boxes?
14. A box has no depth at all. What can the system still learn from it, and what not?
15. How can a new frame overturn an old match without changing yesterday's answer?
16. Why does your method answer only about half of the questions? Is that good or bad?

**Did you compare with anything stronger than the required baselines?**
Yes, two methods built from the rules of ConceptGraphs and HiPer. In the second test mine is ahead of them at 80% coverage by 13.0 and 3.4 points on real rooms, and by 6.4 and 6.9 on synthetic ones. In the first test the HiPer-style one was level with mine on synthetic rooms.

**So you beat HiPer?**
No. I used its matching and belief rules with colour features and one fixed survival rate. The real system uses DINOv2 and learns survival per object. I later gave my HiPer-style map DINOv2 features too, and it did not gain measurably. But it is still my map and not their system. My claim is only about the rules, on the same inputs.

**Why were you level on synthetic rooms in the first test?**
The first version says "unknown" more often there. That makes its given answers more reliable (94% right against 84%), but it does not gain when everyone must answer 80% of the questions.

## Phase 4

**What does your confidence of 0.85 mean?**
That about 85% of answers with that confidence were right on development rooms. Each system's own confidence goes through a small fitted curve. I check it on rooms the curve never saw: on the held-out rooms of the second test the average gap between confidence and truth (ECE) is 0.06, on real and on synthetic ones.

**How did you choose when to say "unknown"?**
I wrote the rule first: the lowest threshold at which at least 90% of the given answers are right, on rooms left out of the fit. Every system gets its own threshold by the same rule. In real rooms two systems reach 90% at no threshold, the ConceptGraphs-style map and latest view. For this case the protocol names a second rule, also written first: the threshold with the most right answers after taking off twice the wrong ones. That is why the ConceptGraphs-style map answers 52.9% there with only 76.2% right.

**Your method answers only 55% of the real questions. Is that useful?**
It is the price of being right about 90% of the time. 35% of the real test questions cannot be settled from the frames at all. It still leaves a third of the answerable ones unanswered, which I report as a weakness. (The first version answered 37% and left half of them.)

**Which parts of your design actually matter?**
In the submitted version, in points at 80% coverage on development rooms. Real rooms: keeping several explanations (+3.6), knowing that a visit is still (+3.0), and placing boxes without depth by their outline (+1.9). Synthetic rooms: fitting the weights on the real choice (+8.1), several explanations (+4.3), the look-alike rule (+3.1), and the second step of the search (+2.5). Calibration (+3.6 real, +1.3 synthetic), the check for empty places and the care with cut-off sizes have intervals that touch zero, so I do not claim that they help. In the first version it was different: there calibration and the look-alike rule helped on real rooms, and several explanations did not.

**Your statement about several explanations changed twice. Why?**
First I measured +4.7 points without calibration. With calibration only +0.9 was left in the first version, so I took the claim back. In the second version the weights are fitted on the real choice, and now several explanations help again: +3.6 on real rooms (0.5 to 6.1) and +4.3 on synthetic ones (1.7 to 7.8). Each time I wrote what the current tables say.

**Why keep parts that did not help?**
Removing them because of these numbers would be tuning on the development rooms. Calibration also gives the confidence its meaning, and without the check for empty places the system could not say that a place is no longer valid. I say openly that these parts are not shown to improve accuracy.

**What is a "turned guess"?**
If calibration says a "same" is more likely wrong than right, the better guess is "different". It counts only when every system is forced to answer 80% of the questions. It is never given as an answer, because no frame supports it.

**Show me a mind change.**
`psm overturn`. A red rack seen from very close, with a green rack visible through it, was first matched to the green rack at 0.97. Frames that show both apart turn the answer to "different". Asking the old question at its old time still gives the old answer.

## Phase 5

**Your method knows that nothing moves during a visit. Do the others?**
No. On real development rooms that knowledge is worth 3.0 points. In the second test the lead over the HiPer-style map is 3.4 points with it and 3.1 (1.0 to 5.6) without it, and I report both next to each other. In the first test it mattered more: without it only 0.5 points were left, which could be nothing.

**Why does calibration help?**
It makes confidences comparable between question types. "Last seen" questions are hard, and with calibration they are left out first. Within one type the answers do not get better. In the submitted version its gain at 80% coverage is not certain (+3.6 on real rooms, -0.9 to 6.4). It is needed anyway: without it the threshold would have no meaning.

**Where is your method worse than a simpler one?**
The submitted version: on real questions about objects that were removed, 40.7% against 44.8% for the HiPer-style map (the interval includes zero). The first version: on synthetic questions about objects that moved. That is what the second version repaired.

**Did anyone else check this work?**
An AI reviewer without my context, after the freeze. It found these points. No setting was changed because of them.

**Did a person check your labels?**
No. Claude, which also wrote the label code, answered 39 questions from the pictures before it opened any label. On whether the pictures can settle the question it agreed with 26 of 29 synthetic labels and all 10 real ones. I say in the report that this was done by an AI.

**What did that check find?**
One wrong rule. "Too close to call" was measured between the true places, even when something had changed unseen after the last picture. Nobody could know that from the pictures. It affected 7 of 960 synthetic questions and no real one, and it had made my method look slightly better.

**You changed the evaluation after the freeze. Is that allowed?**
Before the test rooms are opened, yes, if it is done in the open. The rule was corrected for all systems, every development run was made again, and a new tag was set. No answer and no threshold changed, and my own number got worse. After seeing held-out results I could not have done it cleanly.

**How do you know no other label has this fault?**
A test changes everything the camera did not see and requires the same label. It runs on all 1,680 development questions and fails on the old rule. It does not prove that the rules are the right ones, only that they never use unseen facts.

### Questions to try without looking
17. Why does each system get its own threshold? What would be unfair about one threshold for all?
18. Why were the thresholds chosen on left-out rooms, and what small leak remains?
19. In the overturned match, which single frame proves the two racks are different objects?
20. After the tag, you find a bug in the labels. What must you do, and what must you not do?

## Held-out synthetic rooms

**What did the synthetic test show?**
With 80% of the questions answered, my method is right 74.6% of the time. That is 12.5 points above last-sighting and exactly level with the HiPer-style map. I do not claim a win there. On moved objects mine is worse by 7.9 points, as on the development rooms.

**Your threshold promised 90% right answers. Did it hold?**
No, 86.3%. These rooms have shapes, colours and textures the curves were not fitted on, and all systems were too sure of themselves. That is what a separate test set is for. I did not refit anything afterwards.

**Show me an error that is really your method's fault.**
A chair was sliding out of the bottom of the image, so at most 43 cm of its height was seen. Later 75 cm was seen in another place. The method compared the two as if both were whole and said "different" with confidence 0.98. A better version would lower the weight of size when the box touches the edge of the image.

**And one that is nobody's fault?**
A stool moved to exactly the place where an identical one had stood. The pictures look as if nothing had moved there. I count it as an error for every system instead of removing it.

## Held-out real rooms, first version (`freeze-v2`)

**What is your main result, in two sentences?**
On 20 real rooms never used before, with 80% of the questions answered, my method is right 79.1% of the time and the required last-sighting baseline 53.1%. A stronger map built from HiPer's published rules reaches 76.0%, and I do not claim to beat it as a method.

**Why not? Your interval for those 3 points does not include zero.**
Because the comparison is not equal. My method is told that nothing moves during a visit, the other one is not. When I take that away, 0.5 points remain, with an interval from -2.8 to 3.7.

**Then what is your method good for?**
At its own threshold it answers 37% of the real questions with 89.5% right, close to the 90% it was set for. The HiPer-style map is about as accurate but answers 25%. Part of this also comes from the knowledge about visits: without it mine answers 33% with 88.1% right.

**What changed between development and held-out?**
The lead over the HiPer-style map shrank from 6.9 to 3.0 points. Two smaller findings were not confirmed: being better on moved real objects and on removed synthetic ones. I report both numbers.

**What is the typical mistake on real rooms?**
Another object stands where the old one was. A kettle was taken for a toaster, one blanket for another, one chair for its twin. Only the twin could not have been noticed. I only use size and colour. Better looks would mostly help "last seen" questions (see below).

**Is your data clean?**
Not fully. Boxes are drawn from the scanned model. If a door the scan does not contain hides a toilet, the toilet still gets a box. This affects 2.9% of the boxes and 31 of 1,200 questions, the same for all systems. I found it after the run, so I report it and changed nothing.

**Why no DINOv2 or CLIP? The assignment allows frozen features.**
I tested it, on the real development rooms: frozen DINOv2 features for my method and for both maps, everything fitted and tuned again, the rules written down first. The features do tell objects apart much better than colour. Still nobody gained measurably: mine +0.2 points, the HiPer-style map +0.9, the ConceptGraphs-style map -0.5, all intervals include zero. So I left them out: simpler, no network, nothing lost that I could measure. Even knowing the true kind of every object would add only 2.8 points (0.2 to 5.7).
That holds for 3RScan, where most things stay. On the robot's recordings, which came after the freeze, a learned look would have helped a lot (see "Would a learned look have helped there?"). A next version should have one.

**Is your lead then only there because the maps had no learned features?**
That was my worry too, and I expected the lead to shrink. It hardly does: against the HiPer-style map with DINOv2 it is 6.9 points (2.3 to 10.1) on development rooms, before 7.8. But if I also take away what only my method is told, that a visit is still, 4.0 points are left (-1.0 to 8.7), and that may be nothing. With DINOv2 in my method too it is 6.9 again (2.8 to 10.2). It says nothing about the original systems.

**Was there anything where learned features did help?**
Yes, one thing I had not planned to look at. If my method is not told that a visit is still, features bring it from 79.3% to 82.3%, as far as that knowledge does. So with learned features it may not need to be told.

**How do you tell a remembered place from a current one?**
Each place has a state. "In view now": the newest frame shows it. "Remembered": it was seen before, and since then it was out of view, hidden, or missed by the detector. "Seen empty": at least two later frames looked through the spot. In the second test the object really was there in 80% of the real places "in view now", in 65% of the remembered ones, and in none of the 4 "seen empty" ones (synthetic: none of 16). After "seen empty" I never say left or right. In the first test "seen empty" was right in 14 of 17 real and all 48 synthetic cases.

**Is "in view now" always right?**
No, in 80% of the real cases of the second test (74% in the first). Of its 14 misses, my method took another object for it in 6, and in 8 it was the right object but the place was off.

**Does it scale?**
Storing a frame costs a little less than reading it, about 3 against 4 ms. The search for explanations grows with the number of remembered places: 2 ms with 34 of them, 40 ms with 93, at worst 292 ms. A whole building would need a limit on which places are compared. I have not built that.

## The method at a whiteboard

Draw two rows: *who* on top (see, places, matching, explanations), *where* below (look again, seen empty, state), and both meeting in the answer. Report section 4 has the same picture.

**Where is your embedding space for re-identification?**
There is no learned one, on purpose. A network turns a picture into a vector and tells how alike two things look. Two identical bins look the same, so it cannot decide between them. I describe each place by what can be measured: surface, size, height above the floor, 29 colour shares, and whether it was seen empty later. Two places are compared by their differences, and a weighted sum gives the log-odds that both show one object. Every match can be explained by its sum.
The colour part is a true space, and I can show it: the square roots of the 29 shares make a point, and the distance between two points is, up to a fixed factor, the colour distance the method uses. `showcase/robot_space.jpg` shows the real things of the kitchen in it, on the plane that keeps 76% of their spread. The red mug, bowl and plate lie together, the blue pitcher lies alone.

**Can you show that this is better than an embedding?**
On the 12 real development rooms I compared 55,718 pairs of places. A pair of one object beats a pair of two look-alikes in 65% of cases by colours, in 70% by DINOv2 features, and in 89% by all my evidence. A coin gives 50%. For things of different kinds the learned features are clearly better than colours (90% against 77%), and I tested them inside the whole method too: no measurable gain in the answers.
Not everywhere, though. In the robot's rooms no two things are identical and most are carried around. There a learned look alone picks the right earlier thing in 19 of 20 and 24 of 29 cases, and my submitted score in only 7 and 10.

**Why three sums and not one?**
Two places can belong to one object in three ways: two views of it in one visit, it is still there in a later visit, or it was moved. Overlap means a lot if it stayed and nothing if it was moved.

**Take me through one match.**
Page 1, bin B in visit 2. Colours and size fit three bins of visit 1 equally well, and all three are about equally far. What puts bin C first is that its old place was seen empty: +0.8. That is still not proof, so the answer is "unknown".

**And then?**
3.7 seconds later the camera sees a bin standing where A stood. Nothing about B has changed. But if that one is A, B is not. The share of the explanations that take B for A falls from 24% to 0.3%, and the answer becomes "different". That is spatial reasoning settling an identity.

**What is an explanation, and why 100?**
A way to sort all places that matter into objects. Pairs alone can contradict each other. I keep the 100 best and weigh them. With only the best one the method is 3.6 points worse on real development rooms and 4.3 on synthetic ones.

**Do explanations find the right match more often?**
No: 80.7% against 82.0% for the best single pair. They help the answers: with only the best one, accuracy at 80% coverage is lower (see above). And they help most where two things look alike. With only the best one, the method links at least one of two look-alikes wrongly in 29.6% of the synthetic pairs, with 100 in 11.3% (18.3 points fewer, 11.7 to 24.2). On real rooms it is 6.4% against 1.4%, but that difference may be chance (-1.8 to 8.2). My reading is that they keep a second story open until something settles it, as in the example on page 1.

**Write the method on the board as formulas.**
In words, what the section "Method" of the paper and Table 6 of the report write as formulas:
1. *Match score:* a weighted sum of the differences between two places, plus a constant. There are three such sums: same visit, still there, moved. Each gives the log-odds that both places show one object in that way. Between two visits it may have stayed or moved, so these two odds are added.
2. *How the weights are learned:* for every place, one choice among all earlier objects and "a new one". The chance of a choice is its score, exponentiated, divided by the sum over all choices. The weights make the true choices as likely as possible.
3. *Explanations:* one explanation sorts the places that matter into objects: those asked about, what could be the same, and what else those could be. Its weight is the exponential of the sum of its scores. I keep the 100 best and divide by their sum.
4. *Same object:* add up the weights of all explanations in which A and B are one object.
5. *Left or right:* take the likeliest pair of last places. The distance along x, divided by the error of both positions, gives the chance that A is left (the normal distribution).
6. *Answer or not:* a fitted curve turns this into the chance of being right. Below the threshold the answer is "unknown".

**When do you call a place empty?**
When at least two later depth pictures pass through it: most of the old surface is in the picture, and more than 80% of the readings there lie 10 cm or more behind it. Hidden, out of the picture, or no depth: that says nothing. A missing box says nothing either.

**How do you decide left or right?**
Both last places are in one frame, that of the first visit, and its x-axis counts, not the camera's view. I take the distance along x and the error of both positions, and that gives the chance that A is left. If a place was not looked at in this visit, confidence is cut to 40%, and if it was seen empty to 10%.

**In the first answer 76% speak for "different". Why "unknown"?**
Because the proof rests on links that may be wrong. On development rooms, with this kind of proof and this confidence, "different" was right in only 46% of the cases by the fitted curve. So it is not given.

**Which numbers did you set by hand, and which are fitted?**
Fitted on development rooms: 25 matching weights, the confidence curves, the threshold. Set by hand, also on development rooms: the 10 cm and two frames for "empty", the cuts to 10, 40 and 45%, the number of explanations. All were frozen before the test.

**How exact are the positions?**
Half of the "last seen" answers are within 13 cm of the true centre on real held-out rooms, 90% within half a metre. The large errors on synthetic rooms are mostly the place of another object, not bad measurements.

## The second version (`freeze-v3`)

**Why is there a second version?**
The first test showed that my method was worse than a simpler map on objects that were moved. I found the cause on the development rooms, changed the method there, froze it again, and tested it once on rooms neither version had used. Both test results are in the report.

**What was the cause?**
The matching weights were fitted on single pairs: "are these two sightings one object?" Almost all pairs are not, so the model found almost every move unlikely. But the method has to choose: which earlier object is this, or is it a new one? "A new one" cost nothing and won too often. In 21 synthetic questions my own memory had already seen the old place empty and still gave the old place as the answer.

**What did you change?**
The weights are now fitted on that choice, with a cost for "a new one". On synthetic development rooms this is by far the largest gain: without it the accuracy at 80% coverage is 78.8%, with it 86.8%.

**Is this not tuning on the test set?**
No, but it is a fair question. The first test told me *where* to look, not what to change. The rooms of that test were never opened for the new version, and it is not run on them. That is why it needed new rooms: a third family of synthetic looks, and 20 real rooms from a part of 3RScan I had not used.

**What is your main result, in two sentences?**
On 20 real rooms never used before, when every system must answer 80% of the questions, mine is right in 81.1%, a map built from HiPer's published rules in 77.7%, and the required last-sighting baseline in 53.0%. The lead over the HiPer-style map is 3.4 points (1.2 to 5.9), and 3.1 (1.0 to 5.6) if I take away the one thing only my method is told.

**Why may you claim that lead now, and not after the first test?**
I had written the rule down before the test: only if the interval stays above zero without the knowledge that a visit is still. In the first test it did not (0.5, -2.8 to 3.7), in the second it did.

**Three points. Is that much?**
No, it is a small lead over a strong map, and a large one (28 points) over the required baseline. The bigger difference is how much gets answered at the same 90% rule: mine answers 55% of the questions with 89% right, the HiPer-style map 26% with 86% right.

**Where does it still fail on real rooms?**
When an object was removed: 40.7% at 80% coverage, and the HiPer-style map 44.8%. The typical mistake is a thing of another kind standing near the old place: a kitchen cabinet taken for a chair that was gone. The method knows only size and colour.

**Two identical chairs, a new visit: how often do you mix them up?**
Among the surest half of 801 real pairs, mine gets a link wrong in 1.4%, the HiPer-style map in 24.6%. To be fair: at its own threshold the HiPer-style map makes hardly any of these mistakes, but it then links fewer pairs (25% against 36%). And part of my advantage is knowing that a visit is still; on development rooms, without it, my rate goes from 0.6% to 2.4%, against 19.4%.

**Did you beat HiPer?**
No, and I do not say that. I beat a map that I built from its published rules. The real system might do better.

**Your boxes come from the dataset's labels. Does it work with a real detector?**
Not well yet, and I tested it. With OWLv2's boxes on the development rooms my accuracy at 80% coverage falls from 82.1% to 64.2%. The HiPer-style map falls too, from 72.6% to 60.4%, and I cannot say any more that mine is better (3.8 points, -1.4 to 8.3). Keeping several explanations brings nothing with such boxes: with one it is 64.9%.

**Why does it fall so much?**
The detector boxes things and their parts: a cabinet and its drawers, a bed and its pillows, a desk twice. Two thirds of its boxes lie inside another box. My method believes that two boxes in one frame are two things. With clean boxes that is good evidence, with these it is wrong. One object is called two in 76 of 240 questions instead of 30.

**Did you try to repair it?**
One simple thing, once: of two boxes that share most of the smaller one, keep only the surer one. That gives 71.7%, 5.2 points above the HiPer-style map (1.2 to 9.9). I chose it after seeing the first result, so the first result stays the main one. The proper repair is in the method: a box inside another box proves nothing. That is a new version and would need new test rooms.

**What did the second test show on synthetic rooms?**
When every system must answer 80% of the questions, mine is right in 81.8%, the map built from HiPer's rules in 74.9%, last sighting in 65.9%. The lead over the HiPer-style map is 6.9 points, and the interval (1.3 to 11.6) does not include zero. On moved objects I am no longer behind (72.5% against 65.3%), but that interval includes zero, so I do not say "better" there.

**What did not go well in it?**
I asked for 90% right answers and got 85.2%. New shapes and colours made the method 3 points too sure of itself. "Left or right now?" is the weakest: 72.4% right, and 38 of 156 such answers came from a place that was out of date, 30 of them wrong.

**May I subtract the two test results to see how much better the new version is?**
No, they come from different rooms. The fair comparison is on the development rooms, where both versions answered the same questions.

**What got worse?**
It says "unknown" less often when the pictures cannot settle the question: on real development rooms in 66% of these questions, the first version in 86%. Two reasons. The threshold asks for 90% right answers, and a better method reaches that with more answers. But also at an equal number of answers it declines fewer of them on real rooms (77% against 86%); on synthetic rooms the two are about level. My confidence says how likely an answer is right, not whether the pictures prove it, and the second version guesses better. If only unsettled questions mattered, I would add a second limit, as the third version did.

**Show me a case where your method and the alternative give opposite answers.**
The alternative keeps only the single best explanation. On the held-out synthetic rooms both answered 279 questions, 15 times with opposite answers: mine was right in 12, the alternative in 2, neither in 1. The report shows the first case each way. In one, a barrel appears in visit 2 and the best explanation is that A moved there. The alternative settles on that. Mine keeps the other explanation, and when an identical barrel shows up at A's old place it changes to it: "different", which is right. In the other I am wrong: before visit 3 barrel B was moved away and an identical one put exactly in its place. Nobody could have seen that, and the alternative was right by luck. On real rooms the two never contradict each other. I counted this after the test, and I say so.

**You tried a third version. Why do you not submit it?**
I had written down what it must reach before I built it, and it needed both parts. One was reached: it says "unknown" to 80% of the unanswerable real questions instead of 66%, but it answers fewer questions, and about half of that gain is only a stricter setting. The other was not: with a detector's boxes it got 85% of its answers right, and I had asked for 88%. So I kept the version that had passed its test and wrote down what failed.

**What was wrong with your development tables?**
On development rooms I fit the weights once for every room, without that room. To save time each fit started from the weights of all rooms. For three of the 28 rooms the search stopped right at the start, so these rooms had not been left out at all. I noticed it because three rooms had exactly the same weights in a later experiment. I wrote a fit that never sees the room, a test that changes the left-out room and requires the same weights, and made all development tables again. Accuracy at 80% coverage hardly changed (real 82.1% to 82.3%, synthetic 86.7% to 86.8%); on real rooms the order of the answers had looked a bit better than it is (AURC 0.119 to 0.130). The two held-out tests are not affected: their rooms were in no fit.

**Why did you not repair the frozen thresholds after finding that error?**
They were fitted on the first answers, and the test was run with them. Changing them now would be another version, and it would need new test rooms. The corrected ones differ little: 0.76 instead of 0.77 on real rooms, 0.65 for both on synthetic ones.

**Your main weakness is one threshold for all types. Why not one per type?**
I measured it on development rooms. On synthetic rooms it would decline 79% of the unanswerable questions instead of 63%, but answer 58% of all questions instead of 72%, and "left or right" would be right in 85% instead of 83%. On real rooms hardly anything changes. So it is not a simple cure. Most of these mistakes come from a place that was out of date, and there the method needs a better estimate of whether something still stands where it was.

**What would you do next?**
First, outlines instead of boxes, and the idea that one box can be part of another thing: that is what a real detector needs. Second, the chance that a remembered place is still right, depending on the kind of object and the time. Third, learned features where nobody can say when the room stands still. Each of these is a new version and needs rooms that no version has seen.

**What is a "hop" in your search?**
First the method collects everything that could be the asked object. Then it asks for each of these what *else* it could be. Without the second step, a bottle standing where the laptop was could be taken for the laptop, because nobody noticed that the bottle matches another bottle much better.

**How did you find the two contradictions in the left/right answer?**
By looking at my own viewer. The map showed A and B at the same spot, which cannot be. The places had been chosen one by one. Now they are chosen as a pair. It hardly changes the numbers, but an answer must not contradict itself.

### Questions to try without looking
21. Why does "a new object" need a cost only in later visits, and not in the first one?
22. An object whose boxes always touch the picture's edge looks smaller than it is. What does the method do with that?
23. Why may an asked box without depth be placed for the question but not kept in the memory?
24. With one box per thing the detector finds only 41.5% of the visible objects instead of 69.0%, and still the answers get better. How can that be?

## The robot recordings (D52)

**Why a second real data set, so late?**
All my real evidence came from 3RScan: furniture, camera positions computed afterwards over the whole recording, no clock, and pictures I may not show. The robot recordings differ in all four points: small things on tables, positions as the robot knew them at that moment, a real clock, and a free licence. The method was already frozen, so nothing could be fitted on them.

**What exactly is in them?**
A Toyota robot with a depth camera passes the same furniture five times. I took two rooms: a kitchen counter, 50 seconds a visit, five visits in 17 minutes; and a living area, 100 seconds a visit, four of them within 20 minutes and the fifth 42 hours later. Between visits somebody moves cans, boxes, cups and balls. No two things are alike (the cups differ in colour and size), so they cannot test look-alikes.

**What came out?**
Mine is not better there than the simple methods. Best guesses right of 120, kitchen and living area: mine 76 and 72, last sighting 84 and 60, HiPer-style 76 and 77. No one is best in both rooms. It is also too sure: 75% and 80% of its answers are right, not 90%. I ran it once, and it is in the report as it came out.

**Why is it not better there?**
I measured it afterwards. Of everything found on a later visit, 77% had been moved. In the rooms where the 25 weights were learned it was 31% and 13%. There, "it stands close to the old place" is good evidence. In this kitchen it says nothing: a coin would do as well (AUC 0.52). Colour is the best cue here (0.86), but the weights still let nearness count. So a mug is taken for the plate that lay nearby.

**So the method is wrong?**
What it learned does not fit; the way it works seems to hold. To see that, I answered each room with weights learned in the other room of the same robot, and gave the two maps the best settings from there as well. Mine then gets 87 and 80, HiPer-style 78 and 69, last sighting 84 and 60. Say at once: I did that because the test had gone badly, it uses labels of the same robot, and two rooms prove little. It explains, it is not a test.

**Would a learned look have helped there?**
Yes, a lot, and I say so openly. With DINOv2 as one more input, and weights from the other room, mine gets 94 and 84, and 87 of 91 and 80 of 87 of its answers are right. The HiPer-style map gains even more: 94 in the kitchen, level with mine, and 78 in the living area. I had decided against learned features on 3RScan, where nobody gained. That was right for those rooms and is wrong for rooms like these. It was tried after the test, so it too explains and is not a test.

**And with a real detector on these pictures?**
Worse, as on 3RScan. Mine falls from 76 and 72 to 72 and 52, the HiPer-style map to 69 and 60, last sighting to 72 and 55. The detector finds 87% and 83% of the things in view, but 36% and 49% of its boxes lie inside another box, and mine takes a thing and its part for two things. It does not notice either: 66 of 92 and 50 of 82 of its answers are right.

**What would you do about it?**
Two things. Add the learned look as one more input. And let the method estimate how much is carried around in *this* room. After two visits it has seen how many things stayed. That number could set the starting odds for "stayed" and "moved" instead of a number learned elsewhere. It would be a new version and needs new rooms.

**Why show a clip in which it is wrong?**
The mug and the can were chosen before the run, as the things with the most places. In the mug clip it is wrong for 66 of 636 pictures, in the can clip for 590 of 1,444, and both clips mark every wrong answer in red. Choosing a nicer one afterwards would have been cheating.

**Did you need 16 GB for it?**
No. The recordings are zipped, and normally one must read a zipped file from its start. I enter it in the middle: look for the end of a block, try every possible starting bit, and accept only text and lengths that fit together. That gives single moments for about 1 MB each. Bytes that are not certain are never used (`robot/midstream.py`).

**Which settings did you use? You have two frozen sets.**
The synthetic one, and I wrote that down before the run. There, too, things are carried about between visits and the pictures are a video with a clock. The 3RScan set was fitted on furniture, where a move over two metres is very unlikely. I ran it as well, as the second result. Choosing after the run would have been tuning.

**You changed a label rule for this data. Is that allowed?**
It was changed before any system had answered, and it changes neither the questions nor whether an answer is right. It only says whether the pictures can settle a question. The old rule calls a place empty if the depth lies 10 cm behind the old surface. When a mug is gone, the counter is only a few centimetres behind its place. So the label said "nobody can know" where every picture shows an empty counter. Now the label asks what a viewer sees: the place is in view, nothing hides it, and the thing is not there. The old labels are kept.

**You also corrected names in the data set. How do you know that you are right?**
Two of the five visits to the living area call the four stacking cups a, b, c, d, the others h, i, j. I noticed it when I looked at trial questions: a green cup "c" and a green cup "i" with the same two marks. The set has ten cups with published widths from 55 to 100 mm, no two alike. Read in the order of the letters, a to d would be 55 to 70 mm wide. In the pictures they are 14 to 43 mm wider than that, and about as wide as g to j should be. So I read them as one set of cups. With the original names "same" would have counted as wrong for one and the same cup. It was corrected before any system had answered; `robot/cups.py` measures it again.

**Then your method has the same weakness?**
Yes. It uses the 10 cm too, and I left it as it is. A mug that is gone from a counter is hardly ever "seen empty" for it. That is a real limit for small things, and repairing it would be a new version.

**How exact is the robot's own position?**
Not very. Against the authors' reconstruction, a point one metre ahead is off by 1.1 cm in the kitchen (median) and by 6 cm at most, in the living area by 2.8 and 20 cm. I do not correct that for the systems, because a robot would not have a correction either. Only the boxes are placed with a corrected position; otherwise they would lie beside the things.

## The report, page by page (15 pages, D53 and D54)
One sentence for each page. If you can say these, you can lead somebody through the report.

1. The task, the idea, and the main result: 81.1% right on real rooms where the required baseline gets 53.0%.
2. Why boxes in single pictures are not enough, one real question of each type, and the work in the order it was done.
3. What others do. One paper reproduced to the last digit. Its assumption "not matched means gone" fails out of sight: of 137 unmatched objects only 12 were shown to be gone. Three rules follow.
4. The rooms, the two scores (right, and could anybody know?), what keeps the test honest, and the proof that no answer uses the future.
5. The six systems with identical input, and the whole method in one picture.
6. How two places are compared, why looks alone are not enough, and how whole stories are weighed.
7. Where a thing is now: in view, remembered, or seen empty. How a chance becomes an answer or "unknown". The whole method in formulas.
8. What is remembered and what changes it. The first version, what was missing, the repair, and what each part is worth.
9. The final test: first on real and on synthetic rooms, and what became of all questions.
10. The same by type of question, by what happened to the object, and by time. How exact the positions are, and how often one is out of date.
11. Worse input, learned features, and the boxes of a real detector.
12. A robot's rooms, where most things are carried around: why the weights did not fit, and what helps.
13. Three questions with the answers of four systems, one case where ours and the alternative disagree, and four failures.
14. The bonus: look-alikes exchanged, a match overturned. The cost, and the page to click on.
15. How to check the numbers, the limits and what would come next, and the 25 fitted numbers.

**"Where are the weaknesses?"**
On page 15 in one table, each with what was measured and what I would do next, and on page 13 in four failures. Results that change what a claim means stand beside the claim, for example that no system was best in both robot rooms (page 12).

**"Is it ahead everywhere?"**
At 80% coverage it is ahead of last sighting and both maps on every type of question and after every length of time. Not everywhere: on removed objects one of the two maps is ahead in both tests. On synthetic rooms the ConceptGraphs-style map is also ahead on new objects (89% against 84%) and by less than a point where something looks alike, and the HiPer-style map is level with mine when about 60% must be answered. And my own variant with one explanation is ahead after two or more visits on synthetic rooms (59% against 54%), where only a third of the questions can be settled at all, by 0.3 points within a visit on real ones, on new objects in real rooms (89% against 87%, only 59 questions), and by 0.4 and 1.3 points on removed ones. The report says so under Figures 22 and 23.

**"Where do the numbers in the README come from?"**
From the saved answers. A script (`report/readme.py`) writes the 14 tables and the words of the banner, and a test (`tests/test_readme.py`) fails if one of them differs from the saved outputs, if a link leads nowhere, or if a command named there is not run on GitHub as well.

**"Is the page to ask on the same system, or something made for the show?"**
The same. It is the page of `psm serve` in a better look with six example questions. The server behind it and its answers are unchanged, and a test compares the six answers with the saved ones, byte for byte except for the sentence in words.

**"There is a paper too. Is it published?"**
No. It is the same work in the form of an IEEE conference paper, 10 pages, and nobody has reviewed it. Its numbers come from the same saved results, and a test compares them. The acknowledgment says how AI was used, because IEEE asks for that.

**"How is the paper different from the report?"**
The report follows the work in time and answers the assignment point by point. The paper argues one idea: "not matched" is not "gone", so a memory has to keep several explanations and say when it cannot know. It has the formulas and the algorithm in full.
