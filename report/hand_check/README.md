# Blind check of labels

**Who answered: Claude, an AI model, at Kundan's request, on 27 December 2026. No person answered these questions.** Claude also wrote the code that makes the labels, so this check is blind but not independent.

| File | What it holds |
|---|---|
| `answers_synthetic.tsv` | 29 answers with reasons, synthetic development rooms |
| `answers_real.tsv` | 10 answers with reasons, real development rooms (3RScan) |
| `compare.py` | What counts as agreement, fixed before any label was opened |
| `result.txt` | Its first and only output, as it came |
| `last_picture.py`, `last_picture.txt` | Second look at the “last seen” answers, written after the labels were opened |
| `make_sheet.py`, `make_sheet.html` | Build the two sheets; the result is the same file, byte for byte |

## How it was done
- Only the two question sheets were used: the pictures, their visit numbers, the map of camera places and the sheet's instructions. The sheets hold no labels.
- Pictures were enlarged and laid side by side. For near ties in the synthetic rooms, places were measured from the outlines in the pictures.
- Labels, truth files and per-question results were not opened before the commit that added this folder. Answers are never changed after that commit.

Sheets used, by SHA-256 (made by `make_sheet.py`; not in the repository because they hold dataset pictures):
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

## What came out
Written after the labels were opened. The sections above and the answers are as committed before (`12942fd`), except for the file table and the name of the script that makes the sheets.

| | Synthetic | Real |
|---|---|---|
| Viewer and label agree on whether the pictures can settle the question | 26 of 29 | 10 of 10 |
| Both say they can, and give the same answer | 11 of 12 | 6 of 6 |

- **`result.txt` shows 9 wrong synthetic answers; 8 of them are a mistake in `compare.py`.** For “last seen” it asks whether the true last picture is the marked one. The sheet asked whether the last picture is known, and that is usually a later one. Its button “yes, I know for sure” stores the words “last seen in the marked frame” only to keep the format of an older sheet, and `compare.py` took them literally. `last_picture.py` compares the picture the viewer had named in the reason: 9 of 9 right, one of them (question 14) where the label says “cannot tell”.
- **Question 2:** the label is stricter. A's old place is half hidden behind a red box, so it does not count as seen empty.
- **Question 14:** the label is stricter. The object has no known twin and has moved, but its old place was never seen empty.
- **Question 19:** the viewer is stricter. A second identical object could have stood where no picture had looked. The label accepts that the old place is empty and only one candidate exists.
- **Question 27: the label is wrong.** When both were last seen, A's middle was only 1 cm to the left of B's, too close to call. Then A moved out of view, and the label used its new place, which no picture shows. Six more labels had the same fault. It was corrected in `freeze-v2` (D35 in `docs/DECISIONS.md`); `compare.py` run today therefore gives other numbers than `result.txt`. This label is now “cannot tell”, and agreement in the first row is 25 of 29, because the viewer had said “left”.
- **The sheet could have been clearer.** It says that objects can move between visits, not that in synthetic rooms they can also move during one, and it does not mention the 10 cm limit.
- **An older sheet was not used** (`scripts/hand_check.py`). It shows only every second picture, while the labels use all of them.
