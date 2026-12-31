# The robot test in counts

Written by `robot/table.py`. Do not edit.

## robot_kitchen: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 76 of 120 | 38 of 40 | 16 of 40 | 22 of 40 | 74.0% | 80 of 120 | 60 of 80 | 20 of 27 | 20 of 93 |
| Ours, one explanation | 75 of 120 | 38 of 40 | 15 of 40 | 22 of 40 | 75.0% | 42 of 120 | 38 of 42 | 23 of 27 | 55 of 93 |
| HiPer-style | 76 of 120 | 36 of 40 | 17 of 40 | 23 of 40 | 71.9% | 61 of 120 | 55 of 61 | 27 of 27 | 32 of 93 |
| ConceptGraphs-style | 73 of 120 | 33 of 40 | 15 of 40 | 25 of 40 | 71.9% | 32 of 120 | 30 of 32 | 27 of 27 | 61 of 93 |
| Last sighting | 84 of 120 | 37 of 40 | 15 of 40 | 32 of 40 | 83.3% | 49 of 120 | 47 of 49 | 27 of 27 | 44 of 93 |
| Latest view | 8 of 120 | 3 of 40 | 0 of 40 | 5 of 40 | not reached | 4 of 120 | 4 of 4 | 27 of 27 | 89 of 93 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 61 | 32 | 33 | 32 | 26 | 32 | 5 |
| gone when the question is asked | 51 | 19 | 20 | 20 | 23 | 30 | 1 |
| not there in the first visit | 56 | 33 | 34 | 37 | 28 | 35 | 5 |
| none of these three | 16 | 16 | 16 | 16 | 16 | 16 | 1 |
| not boxed in a picture that shows it | 85 | 52 | 50 | 50 | 48 | 53 | 5 |

## robot_living: 120 questions

| System | Best guess right | … same object | … left right | … last seen | Right at 80% coverage | Answered | of these right | “Unknown” when nothing settles it | Needless “unknown” |
|---|---|---|---|---|---|---|---|---|---|
| Ours | 72 of 120 | 31 of 40 | 12 of 40 | 29 of 40 | 70.8% | 83 of 120 | 66 of 83 | 24 of 30 | 13 of 90 |
| Ours, one explanation | 68 of 120 | 31 of 40 | 11 of 40 | 26 of 40 | 67.7% | 30 of 120 | 28 of 30 | 29 of 30 | 61 of 90 |
| HiPer-style | 77 of 120 | 36 of 40 | 14 of 40 | 27 of 40 | 75.0% | 60 of 120 | 56 of 60 | 30 of 30 | 30 of 90 |
| ConceptGraphs-style | 62 of 120 | 27 of 40 | 13 of 40 | 22 of 40 | 60.4% | 25 of 120 | 24 of 25 | 30 of 30 | 65 of 90 |
| Last sighting | 60 of 120 | 30 of 40 | 10 of 40 | 20 of 40 | 58.3% | 43 of 120 | 37 of 43 | 30 of 30 | 47 of 90 |
| Latest view | 3 of 120 | 1 of 40 | 0 of 40 | 2 of 40 | not reached | 1 of 120 | 1 of 1 | 30 of 30 | 89 of 90 |

Best guess right, by what happened to the things asked about:

| A or B … | Questions | Ours | Ours, one explanation | HiPer-style | ConceptGraphs-style | Last sighting | Latest view |
|---|---|---|---|---|---|---|---|
| moved | 62 | 25 | 23 | 33 | 16 | 18 | 1 |
| gone when the question is asked | 50 | 26 | 24 | 23 | 25 | 23 | 0 |
| not there in the first visit | 52 | 33 | 32 | 40 | 24 | 21 | 2 |
| none of these three | 16 | 16 | 16 | 16 | 14 | 15 | 0 |
| not boxed in a picture that shows it | 94 | 52 | 50 | 57 | 41 | 40 | 1 |
