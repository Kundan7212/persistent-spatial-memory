# Blind check of labels

**Who answered: Claude, an AI model, at Kundan's request, on 27 December 2026. No person answered these questions.** Claude also wrote the code that makes the labels, so this check is blind but not independent.

| File | What it holds |
|---|---|
| `answers_synthetic.tsv` | 29 answers with reasons, synthetic development rooms |
| `answers_real.tsv` | 10 answers with reasons, real development rooms (3RScan) |
| `compare.py` | What counts as agreement, fixed before any label was opened |

## How it was done
- Only the two question sheets were used: the pictures, their visit numbers, the map of camera places and the sheet's instructions. The sheets hold no labels.
- Pictures were enlarged and laid side by side. For near ties in the synthetic rooms, places were measured from the outlines in the pictures.
- Labels, truth files and per-question results were not opened before the commit that added this folder. Answers are never changed after that commit.

Sheets used, by SHA-256 (made by `scripts/hand_check_easy.py`, not in the repository because they hold dataset pictures):
- synthetic `409edb6c6ceeff2da9affc65955d8d8c10e6b7180afed92a2681b724907b5993`
- real `d023081430ef76c9dbd54b3273416dd79ee3679289bb1cbf3833dc82bfe5f682`

## Rule used for "cannot tell"
Written down after 19 of the 29 synthetic answers and before all real ones:
- Nothing moves within a visit. Anything may move, come or go between visits.
- "Cannot tell" when a second story explains the same pictures without an odd coincidence. A place not looked at in the current visit is not known. An identical twin counts as possible when it could have stood where no picture looked.
- An object at nearly its old place is the same object, unless identical twins are known and all of them have shifted.
- When all known twins are seen again and the others stand where they were, the one in a new place is the missing one.

## What weakens it
- Question 1 of the synthetic sheet (`syn_dev_11_q019`) is left out: its answer had been shown before.
- Synthetic question 27 is close to a coin toss: the two objects are about 4 cm apart in the left-right direction. Question 8 has a gap of about 12 cm.
- After every answer was written, and before this commit, the label code was opened for its field names. One line there concerns near ties. No answer was changed after that.
