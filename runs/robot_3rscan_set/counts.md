# The robot test in counts

Written by `robot/table.py`. Do not edit.

## robot_kitchen: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 74 of 120 | 37 of 40 | 15 of 40 | 22 of 40 | 68.8% | 70 of 120 | 58 of 70 | 22 of 27 | 28 of 93 |
| Ours, one explanation | 69 of 120 | 34 of 40 | 15 of 40 | 20 of 40 | 63.5% | 14 of 120 | 14 of 14 | 27 of 27 | 79 of 93 |
| HiPer-style | 73 of 120 | 33 of 40 | 17 of 40 | 23 of 40 | 70.8% | 45 of 120 | 36 of 45 | 20 of 27 | 55 of 93 |
| ConceptGraphs-style | 73 of 120 | 33 of 40 | 15 of 40 | 25 of 40 | 61.5% | 78 of 120 | 48 of 78 | 4 of 27 | 38 of 93 |
| Last sighting | 82 of 120 | 35 of 40 | 15 of 40 | 32 of 40 | 67.7% | 1 of 120 | 1 of 1 | 27 of 27 | 92 of 93 |
| Latest view | 7 of 120 | 2 of 40 | 0 of 40 | 5 of 40 | not reached | 1 of 120 | 1 of 1 | 27 of 27 | 92 of 93 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 61 | 30 | 28 | 29 | 26 | 31 | 5 |
| gone when the question is asked | 51 | 19 | 20 | 17 | 23 | 28 | 0 |
| not there in the first visit | 56 | 32 | 28 | 37 | 28 | 35 | 4 |
| none of these three | 16 | 16 | 16 | 16 | 16 | 16 | 1 |
| not boxed in a picture that shows it | 85 | 50 | 44 | 48 | 48 | 51 | 4 |

## robot_living: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 70 of 120 | 32 of 40 | 11 of 40 | 27 of 40 | 66.7% | 67 of 120 | 55 of 67 | 25 of 30 | 28 of 90 |
| Ours, one explanation | 71 of 120 | 32 of 40 | 12 of 40 | 27 of 40 | 60.4% | 10 of 120 | 10 of 10 | 30 of 30 | 80 of 90 |
| HiPer-style | 77 of 120 | 36 of 40 | 14 of 40 | 27 of 40 | 70.8% | 42 of 120 | 35 of 42 | 22 of 30 | 56 of 90 |
| ConceptGraphs-style | 62 of 120 | 27 of 40 | 13 of 40 | 22 of 40 | 49.0% | 79 of 120 | 40 of 79 | 2 of 30 | 39 of 90 |
| Last sighting | 63 of 120 | 33 of 40 | 10 of 40 | 20 of 40 | 58.3% | 0 of 120 | 0 of 0 | 30 of 30 | 90 of 90 |
| Latest view | 3 of 120 | 1 of 40 | 0 of 40 | 2 of 40 | not reached | 1 of 120 | 1 of 1 | 30 of 30 | 89 of 90 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 62 | 22 | 23 | 34 | 16 | 23 | 1 |
| gone when the question is asked | 50 | 27 | 27 | 22 | 25 | 22 | 0 |
| not there in the first visit | 52 | 30 | 31 | 40 | 24 | 24 | 2 |
| none of these three | 16 | 16 | 16 | 16 | 14 | 14 | 0 |
| not boxed in a picture that shows it | 94 | 47 | 48 | 57 | 41 | 42 | 1 |
