<div align="center">

<a href="film.webp"><img src="film.jpg" width="100%" alt="First picture of the film: one mug in five visits of a real robot"></a>

**[Play the film](film.webp)** (2 min 38 s, no sound) &nbsp;•&nbsp; [The mug](#a-robot-a-kitchen-five-visits) &nbsp;•&nbsp; [How a decision is taken](#how-a-decision-is-taken) &nbsp;•&nbsp; [The living area](#the-same-robot-in-a-living-area) &nbsp;•&nbsp; [What helps where it fails](#why-it-does-badly-there-and-what-helps) &nbsp;•&nbsp; [Replays and your own questions](#try-it)

</div>

Everything here is made by scripts (`bash robot/showcase.sh`): from the recorded pictures of a robot and, for two of the replays and parts of the film, from rendered rooms. No scene was staged for a clip. The answers are the method's own, right or wrong. Which thing is followed was fixed before the method had answered anything: the one with the most different places in each room ([`docs/DECISIONS.md`](../docs/DECISIONS.md), D52).

**After cloning, open [`index.html`](index.html) in a browser.** It has the film with a button for each part, the clips, the replays and the pictures on one page, and needs no network. The sharper MP4 versions are beside the clips; GitHub does not play them, so download them: [film](film.mp4?raw=true), [mug](robot_mug.mp4?raw=true), [chips can](robot_can.mp4?raw=true).

## A robot, a kitchen, five visits

A robot passes the same counter five times in 17 minutes. In between somebody moves things. After every picture the same question is asked, *where was the mug last seen?*, and the memory may use only the pictures up to then.

![Short clip: the camera picture, the answer and its reason, and the counter from above](robot_mug.webp)

Of 636 answers 165 are right, 66 are wrong and 405 are "unknown". It finds the mug again in the sink. On the third visit it does not recognise it and says "unknown". On the fourth it takes a red bowl for the mug, which the clip marks as wrong. At the end it has the mug again.

![The mug in every visit, its way over the counter, and all answers in the order of time](robot_mug.jpg)

### What the method gets at a moment, and nothing else

![Colour picture, distances, time, camera, and boxes without names](robot_mug_given.jpg)

### What has to be recognised again

![Every thing of the kitchen, once per visit](robot_mug_things.jpg)

### How alike they are to the method: its matching space

Every place where something stood becomes a point: the shares of 29 colours on its surface, as square roots. The nearer two points, the more alike the colours. The red mug, bowl and plate lie close together, so colour alone cannot settle who is who; size and place have to help. On the right: how often the best match is the same thing. As submitted that is rare, because nearness counts and misleads here. A learned look (DINOv2), which the method does not use, would find most.

![Every place of the kitchen as a small picture; places with similar colours lie close together](robot_space.jpg)

### How a decision is taken

Something stands in a new place. Is it one of the earlier things, or a new one? What speaks for and against each is added up, as log-odds, and up to 100 explanations of what belongs together are weighed. One explanation can take two of the earlier things for one, so the last column may add up to more than 100%.

![Every earlier thing it was compared with, and what speaks for and against each](robot_mug_decisions.jpg)

More of the kitchen: [six pictures of each visit](robot_mug_frames.jpg), [the counter after every visit, from above](robot_mug_above.jpg), [the five visits side by side](robot_mug_visits.mp4?raw=true) (download), and the answers and comparisons as data, [robot_mug.json](robot_mug.json) and [robot_mug_decisions.json](robot_mug_decisions.json).

## The same robot in a living area

The harder room: every visit takes twice as long and passes armchairs, sofas, tables and a television, with things on the floor too, and the fifth visit comes almost two days after the others. The question is where the chips can was last seen. Here the method does badly: of 1,444 answers 462 are right, 590 are wrong and 392 are "unknown".

![Short clip of the living area](robot_can.webp)

![The chips can in every visit, its way through the room, and all answers](robot_can.jpg)

How each decision was taken: [robot_can_decisions.jpg](robot_can_decisions.jpg). Everything else as for the mug: `robot_can_*`. Two things stood at five places in this room. The other one is the yellow cup, [robot_cup.jpg](robot_cup.jpg): 361 answers, all right, and "unknown" for the rest, from the second visit on.

## Why it does badly there, and what helps

The method had learned how much colour, size and distance count in rooms where most things stay. Here three quarters of the places found in a later visit belong to something that was moved, so distance says next to nothing. With weights learned in the *other* room of this robot, and nothing else changed, the can is found again on the last two visits: 572 answers right, 3 wrong, 869 "unknown".

![The same question about the chips can, with the weights from the other room](robot_can_refit.jpg)

For the mug the picture is mixed, [robot_mug_refit.jpg](robot_mug_refit.jpg): 282 right, 106 wrong, 248 "unknown". It now finds the mug on the third and fourth visit, then takes the red bowl for it and stays with that.

A learned look helps as well. Over all questions of both rooms, 76 and 72 of 120 best guesses are right as submitted, 87 and 80 with weights from the other room, and 94 and 84 with a learned look (DINOv2) on top.

All this was tried after the test. It explains the result and is not one. The counts for all questions are in the [report](../report/report.pdf) (section 7), in [`runs/robot_synthetic_set/counts.md`](../runs/robot_synthetic_set/counts.md) (the test), and in `runs/robot_refit/` and `runs/robot_refit_looks/` (tried after it).

## Try it

**Replays.** One question to step through with a slider: every picture, the answer after it, its evidence, and what is remembered, seen from above. Open the files in a browser after cloning.

| [`replay_overturned.html`](replay_overturned.html) | [`replay_seen_empty.html`](replay_seen_empty.html) | [`robot_replay.html`](robot_replay.html) |
|---|---|---|
| ![Replay of an overturned match](replay_overturned.jpg) | ![Replay of a place that is seen empty](replay_seen_empty.jpg) | ![Replay in the real kitchen](robot_replay.jpg) |
| New pictures overturn a match the method was 98% sure of (rendered room) | An old place is looked through, and counts as empty (rendered room) | The mug in the real kitchen. It uses the small clip in `data_robot/`, which has fewer pictures, so its answers can differ from the film |

**Your own questions.** `uv run python report/ask.py`, then http://127.0.0.1:8000. Choose a moment, click two boxes, ask:

![The page on which one can ask one's own questions](robot_ask.jpg)

**All answers again.** `uv run python robot/replay.py` answers all questions about the small kitchen clip again and compares every line.

## Source of the robot pictures

Edith Langer, *ObChange*, TU Wien, [doi 10.48436/y3ggy-hxp10](https://doi.org/10.48436/y3ggy-hxp10), licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed: three pictures per second, boxes, numbers and texts drawn, views from above put together from the depth pictures. "Mug" and the other names are those of the data set; the method sees nameless boxes only. The racks, bins and barrels are from synthetic rooms made by this code.
