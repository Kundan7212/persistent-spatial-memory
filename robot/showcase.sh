#!/usr/bin/env bash
# Makes showcase/ and data_robot/ from the converted recordings and the saved runs (D52). Needs
# Chrome for the videos; about 25 minutes, no GPU. The mug and the can were chosen before any run.
# Usage: bash robot/showcase.sh
set -euo pipefail
export PYTHONIOENCODING=utf-8
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
rooms=data/robot/rooms frozen=robot/synthetic_set.yaml again=runs/robot_refit
mkdir -p data/robot/clips

show() {  # CONFIG ROOM THING NAME [picture]
  $python robot/show.py $1 $rooms $2 $3 showcase/$4 ${5:-} | tee data/robot/clips/$4.txt
}

show $frozen robot_kitchen 025_mug robot_mug
show $frozen robot_living 001_chips_can robot_can
show $frozen robot_living 065-j_cups robot_cup picture
$python robot/decide.py $frozen $rooms robot_kitchen 025_mug showcase/robot_mug
$python robot/decide.py $frozen $rooms robot_living 001_chips_can showcase/robot_can

# All places of the kitchen by their colours, and how often the best match is the same thing
# (first, in the environment with torch: report/box_features.py MODEL_DIR robot_kitchen robot_living)
$python robot/matching.py $frozen $rooms robot_kitchen $again showcase/robot_space.jpg \
  runs/robot_facts/matching.txt

# The same questions with weights from the other room, after the run (robot/refit.py)
show $again/robot_kitchen.yaml robot_kitchen 025_mug robot_mug_refit picture
show $again/robot_living.yaml robot_living 001_chips_can robot_can_refit picture

# What was answered in each of them, in numbers
for name in robot_mug robot_can robot_cup robot_mug_refit robot_can_refit; do
  echo "$name: $(head -n 1 data/robot/clips/$name.txt)"
done > runs/robot_facts/clips.txt

# The small clip that can be replayed, the pages to step through, with a picture of each, the page
# on which one can ask, and the match that new pictures overturn
$python robot/replay.py cut $frozen $rooms robot_kitchen
$python report/viewer.py showcase
$python report/screen.py replays
$python report/screen.py data_robot robot_kitchen_q053 showcase/robot_ask.jpg
$python report/animate.py
$python report/readme.py banner results alike  # the three pictures of README.md

$python report/film.py  # also writes the buttons in showcase/index.html that jump to its parts
