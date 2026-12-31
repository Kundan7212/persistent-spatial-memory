# The robot test in counts

Written by `robot/table.py`. Do not edit.

## robot_kitchen: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 94 of 120 | 40 of 40 | 20 of 40 | 34 of 40 | 92.7% | 91 of 120 | 87 of 91 | 23 of 27 | 6 of 93 |
| Ours, one explanation | 92 of 120 | 40 of 40 | 19 of 40 | 33 of 40 | 90.6% | 50 of 120 | 50 of 50 | 26 of 27 | 44 of 93 |
| HiPer-style | 94 of 120 | 38 of 40 | 20 of 40 | 36 of 40 | 87.5% | 70 of 120 | 68 of 70 | 26 of 27 | 24 of 93 |
| ConceptGraphs-style | 72 of 120 | 29 of 40 | 15 of 40 | 28 of 40 | 68.8% | 29 of 120 | 28 of 29 | 27 of 27 | 64 of 93 |
| Last sighting | 84 of 120 | 37 of 40 | 15 of 40 | 32 of 40 | 83.3% | 49 of 120 | 47 of 49 | 27 of 27 | 44 of 93 |
| Latest view | 8 of 120 | 3 of 40 | 0 of 40 | 5 of 40 | not reached | 4 of 120 | 4 of 4 | 27 of 27 | 89 of 93 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 61 | 42 | 40 | 42 | 22 | 32 | 5 |
| gone when the question is asked | 51 | 28 | 28 | 28 | 26 | 30 | 1 |
| not there in the first visit | 56 | 43 | 42 | 42 | 31 | 35 | 5 |
| none of these three | 16 | 16 | 16 | 16 | 16 | 16 | 1 |
| not boxed in a picture that shows it | 85 | 63 | 61 | 62 | 45 | 53 | 5 |

## robot_living: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 84 of 120 | 35 of 40 | 14 of 40 | 35 of 40 | 84.4% | 87 of 120 | 80 of 87 | 27 of 30 | 6 of 90 |
| Ours, one explanation | 84 of 120 | 35 of 40 | 14 of 40 | 35 of 40 | 84.4% | 38 of 120 | 33 of 38 | 30 of 30 | 52 of 90 |
| HiPer-style | 78 of 120 | 32 of 40 | 16 of 40 | 30 of 40 | 74.0% | 71 of 120 | 58 of 71 | 29 of 30 | 20 of 90 |
| ConceptGraphs-style | 59 of 120 | 26 of 40 | 13 of 40 | 20 of 40 | 57.3% | 27 of 120 | 23 of 27 | 30 of 30 | 63 of 90 |
| Last sighting | 60 of 120 | 30 of 40 | 10 of 40 | 20 of 40 | 58.3% | 43 of 120 | 37 of 43 | 30 of 30 | 47 of 90 |
| Latest view | 3 of 120 | 1 of 40 | 0 of 40 | 2 of 40 | not reached | 1 of 120 | 1 of 1 | 30 of 30 | 89 of 90 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 62 | 34 | 34 | 32 | 15 | 18 | 1 |
| gone when the question is asked | 50 | 30 | 30 | 24 | 23 | 23 | 0 |
| not there in the first visit | 52 | 36 | 36 | 30 | 23 | 21 | 2 |
| none of these three | 16 | 16 | 16 | 16 | 13 | 15 | 0 |
| not boxed in a picture that shows it | 94 | 61 | 61 | 55 | 39 | 40 | 1 |
