# The robot test in counts

Written by `robot/table.py`. Do not edit.

## robot_kitchen: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 87 of 120 | 40 of 40 | 18 of 40 | 29 of 40 | 84.4% | 93 of 120 | 80 of 93 | 20 of 27 | 7 of 93 |
| Ours, one explanation | 88 of 120 | 40 of 40 | 20 of 40 | 28 of 40 | 84.4% | 52 of 120 | 49 of 52 | 23 of 27 | 45 of 93 |
| HiPer-style | 78 of 120 | 36 of 40 | 16 of 40 | 26 of 40 | 75.0% | 70 of 120 | 58 of 70 | 27 of 27 | 23 of 93 |
| ConceptGraphs-style | 71 of 120 | 27 of 40 | 15 of 40 | 29 of 40 | 67.7% | 26 of 120 | 25 of 26 | 27 of 27 | 67 of 93 |
| Last sighting | 84 of 120 | 37 of 40 | 15 of 40 | 32 of 40 | 83.3% | 49 of 120 | 47 of 49 | 27 of 27 | 44 of 93 |
| Latest view | 8 of 120 | 3 of 40 | 0 of 40 | 5 of 40 | not reached | 4 of 120 | 4 of 4 | 27 of 27 | 89 of 93 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 61 | 40 | 41 | 33 | 20 | 32 | 5 |
| gone when the question is asked | 51 | 23 | 23 | 21 | 27 | 30 | 1 |
| not there in the first visit | 56 | 40 | 42 | 36 | 31 | 35 | 5 |
| none of these three | 16 | 16 | 16 | 16 | 16 | 16 | 1 |
| not boxed in a picture that shows it | 85 | 60 | 61 | 51 | 43 | 53 | 5 |

## robot_living: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 80 of 120 | 35 of 40 | 14 of 40 | 31 of 40 | 78.1% | 84 of 120 | 71 of 84 | 25 of 30 | 11 of 90 |
| Ours, one explanation | 78 of 120 | 34 of 40 | 14 of 40 | 30 of 40 | 76.0% | 29 of 120 | 29 of 29 | 30 of 30 | 61 of 90 |
| HiPer-style | 69 of 120 | 28 of 40 | 13 of 40 | 28 of 40 | 67.7% | 72 of 120 | 52 of 72 | 30 of 30 | 18 of 90 |
| ConceptGraphs-style | 64 of 120 | 27 of 40 | 14 of 40 | 23 of 40 | 61.5% | 25 of 120 | 24 of 25 | 30 of 30 | 65 of 90 |
| Last sighting | 60 of 120 | 30 of 40 | 10 of 40 | 20 of 40 | 58.3% | 43 of 120 | 37 of 43 | 30 of 30 | 47 of 90 |
| Latest view | 3 of 120 | 1 of 40 | 0 of 40 | 2 of 40 | not reached | 1 of 120 | 1 of 1 | 30 of 30 | 89 of 90 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 62 | 34 | 31 | 22 | 17 | 18 | 1 |
| gone when the question is asked | 50 | 26 | 27 | 24 | 25 | 23 | 0 |
| not there in the first visit | 52 | 36 | 35 | 28 | 24 | 21 | 2 |
| none of these three | 16 | 16 | 16 | 16 | 15 | 15 | 0 |
| not boxed in a picture that shows it | 94 | 58 | 55 | 48 | 43 | 40 | 1 |
