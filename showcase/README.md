# Clips and pictures

Everything here is made by scripts from recorded data (`bash robot/showcase.sh`). No scene was staged. The answers shown are the method's own, right or wrong. Which thing is followed was fixed before the method had answered anything: the one with the most different places in each room (`docs/DECISIONS.md`, D52).

**In a hurry?** [The film](film.mp4) shows the project in a bit over two minutes, without sound: a real robot, how a decision is taken, look-alikes, the method, results and limits.

## A robot, a kitchen, five visits

A robot passes the same counter five times in 17 minutes. In between somebody moves things. After every picture the same question is asked, *where was the mug last seen?*, and the memory may use only the pictures up to then.

![Short clip: the camera picture, the answer and its reason, and the counter from above](robot_mug.webp)

Full length: [robot_mug.mp4](robot_mug.mp4). Of 636 answers 165 are right, 66 are wrong and 405 are "unknown". It finds the mug again in the sink. On the third visit it does not recognise it and says "unknown". On the fourth it takes a red bowl for the mug, which the clip marks as wrong. At the end it has the mug again.

### How the pictures come in over time

What the method makes of every box is written on it: a number of its own for every thing, and A for the thing the question is about. The five visits side by side, without answers: [robot_mug_visits.mp4](robot_mug_visits.mp4).

![Six pictures of each visit, in the order of time](robot_mug_frames.jpg)

### What has to be recognised again

![Every thing of the kitchen, once per visit](robot_mug_things.jpg)

### How alike they are to the method: its matching space

Every place where something stood becomes a point: the shares of 29 colours on its surface, as square roots. The nearer two points, the more alike the colours. The red mug, bowl and plate lie close together, so colour alone cannot settle who is who; size and place have to help. On the right: how often the best match is the same thing. As submitted that is rare, because nearness counts and misleads here. A learned look (DINOv2), which the method does not use, would find most.

![Every place of the kitchen as a small picture; places with similar colours lie close together](robot_space.jpg)

### What the method gets at a moment, and nothing else

![Colour picture, distances, time, camera, and boxes without names](robot_mug_given.jpg)

### How a decision is taken

Something stands in a new place. Is it one of the earlier things, or a new one? What speaks for and against each is added up, as log-odds, and 100 explanations of all places together are weighed. One explanation can take two of the earlier things for one, so the last column may add up to more than 100%.

![Every earlier thing it was compared with, and what speaks for and against each](robot_mug_decisions.jpg)

### The whole story in one picture

![The mug in every visit, its way over the counter, and all answers in the order of time](robot_mug.jpg)

The counter after every visit: [robot_mug_above.jpg](robot_mug_above.jpg). The answers and comparisons as data: [robot_mug.json](robot_mug.json), [robot_mug_decisions.json](robot_mug_decisions.json).

## The same robot in a living area

The harder room: every visit takes twice as long and passes armchairs, sofas, tables and a television, with things on the floor too, and the fifth visit comes almost two days after the others. The question is where the chips can was last seen. Here the method does badly: of 1,444 answers 462 are right, 590 are wrong and 392 are "unknown".

![The chips can in every visit, its way through the room, and all answers](robot_can.jpg)

Clip: [robot_can.mp4](robot_can.mp4). How each decision was taken: [robot_can_decisions.jpg](robot_can_decisions.jpg). Everything else as for the mug: `robot_can_*`. Two things stood at five places in this room. The other one is the yellow cup, [robot_cup.jpg](robot_cup.jpg): 361 answers, all right, and "unknown" for the rest, from the second visit on.

## Why it does badly there, and what helps

The method had learned how much colour, size and distance count in rooms where most things stay. Here three quarters of the places found in a later visit belong to something that was moved, so distance says nothing. With weights learned in the *other* room of this robot, and nothing else changed, the can is found again on the last two visits: 572 answers right, 3 wrong, 869 "unknown".

![The same question about the chips can, with the weights from the other room](robot_can_refit.jpg)

For the mug the picture is mixed, [robot_mug_refit.jpg](robot_mug_refit.jpg): 282 right, 106 wrong, 248 "unknown". It now finds the mug on the third and fourth visit, then takes the red bowl for it and stays with that.

A learned look helps as well. Over all questions of both rooms, 76 and 72 of 120 best guesses are right as submitted, 87 and 80 with weights from the other room, and 94 and 84 with a learned look (DINOv2) on top.

All this was tried after the test. It explains the result and is not one. The counts for all questions are in the [report](../report/report.pdf) (section 7), in [`runs/robot_synthetic_set/counts.md`](../runs/robot_synthetic_set/counts.md) (the test), and in `runs/robot_refit/` and `runs/robot_refit_looks/` (tried after it).

## Try it

- [robot_replay.html](robot_replay.html): one question to step through with a slider: every picture, the answer after it, its evidence, and the map. Download it and open it in a browser. It uses the small clip in `data_robot/`, which has fewer pictures, so its answers can differ from the video.
- `uv run python robot/replay.py` answers all questions about that clip again and compares every line.
- `uv run psm serve --config data_robot/config.yaml --data data_robot` opens this page. Choose a moment, click two boxes, ask:

![The page on which one can ask one's own questions](robot_ask.jpg)

## Source of the robot pictures

Edith Langer, *ObChange*, TU Wien, [doi 10.48436/y3ggy-hxp10](https://doi.org/10.48436/y3ggy-hxp10), licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed: three pictures per second, boxes, numbers and texts drawn, views from above put together from the depth pictures. "Mug" and the other names are those of the data set; the method sees nameless boxes only.
