# The robot test in counts

Written by `robot/table.py`. Do not edit.

## robot_kitchen: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 72 of 120 | 31 of 40 | 17 of 40 | 24 of 40 | 69.8% | 92 of 120 | 66 of 92 | 22 of 25 | 6 of 95 |
| Ours, one explanation | 68 of 120 | 31 of 40 | 15 of 40 | 22 of 40 | 66.7% | 27 of 120 | 26 of 27 | 25 of 25 | 68 of 95 |
| HiPer-style | 69 of 120 | 30 of 40 | 19 of 40 | 20 of 40 | 64.6% | 52 of 120 | 41 of 52 | 25 of 25 | 43 of 95 |
| ConceptGraphs-style | 57 of 120 | 35 of 40 | 12 of 40 | 10 of 40 | 55.2% | 34 of 120 | 31 of 34 | 25 of 25 | 61 of 95 |
| Last sighting | 72 of 120 | 36 of 40 | 18 of 40 | 18 of 40 | 71.9% | 35 of 120 | 35 of 35 | 25 of 25 | 60 of 95 |
| Latest view | 13 of 120 | 4 of 40 | 3 of 40 | 6 of 40 | not reached | 3 of 120 | 3 of 3 | 25 of 25 | 92 of 95 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 61 | 26 | 24 | 27 | 25 | 31 | 6 |
| gone when the question is asked | 51 | 21 | 22 | 16 | 21 | 20 | 1 |
| not there in the first visit | 56 | 36 | 34 | 36 | 29 | 33 | 7 |
| none of these three | 16 | 15 | 12 | 15 | 6 | 14 | 4 |
| not boxed in a picture that shows it | 85 | 48 | 46 | 46 | 42 | 47 | 9 |

## robot_living: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 52 of 120 | 27 of 40 | 11 of 40 | 14 of 40 | 52.1% | 82 of 120 | 50 of 82 | 22 of 30 | 16 of 90 |
| Ours, one explanation | 51 of 120 | 27 of 40 | 12 of 40 | 12 of 40 | 49.0% | 24 of 120 | 23 of 24 | 30 of 30 | 66 of 90 |
| HiPer-style | 60 of 120 | 27 of 40 | 13 of 40 | 20 of 40 | 57.3% | 59 of 120 | 40 of 59 | 30 of 30 | 31 of 90 |
| ConceptGraphs-style | 45 of 120 | 30 of 40 | 7 of 40 | 8 of 40 | 45.8% | 23 of 120 | 21 of 23 | 30 of 30 | 67 of 90 |
| Last sighting | 55 of 120 | 30 of 40 | 12 of 40 | 13 of 40 | 56.2% | 36 of 120 | 31 of 36 | 30 of 30 | 54 of 90 |
| Latest view | 3 of 120 | 1 of 40 | 0 of 40 | 2 of 40 | not reached | 2 of 120 | 2 of 2 | 30 of 30 | 88 of 90 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 62 | 19 | 18 | 24 | 16 | 18 | 1 |
| gone when the question is asked | 50 | 15 | 14 | 16 | 21 | 22 | 0 |
| not there in the first visit | 52 | 26 | 22 | 31 | 17 | 23 | 2 |
| none of these three | 16 | 13 | 14 | 14 | 6 | 10 | 0 |
| not boxed in a picture that shows it | 94 | 41 | 39 | 44 | 32 | 40 | 1 |
