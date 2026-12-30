#!/usr/bin/env bash
# The test on robot recordings (docs/DECISIONS.md D52): the frozen method, every question, once.
# Refuses changed code or settings, and a second run.
# Before it, about 2.5 GB of traffic and 1 GB of disk, no GPU:
#   python robot/fetch.py ROOM --labels scene2 scene3 scene4 scene5 scene6    ROOM: kitchen, living
#   python robot/fetch.py ROOM scene2 scene3 scene4 scene5 scene6
# Usage: bash robot/run.sh rooms                     writes the rooms and their truth
#        bash robot/run.sh labels                    boxes from labels, with noise; both frozen sets
#        bash robot/run.sh detector DETECTED.jsonl   boxes from a detector (robot/detected.py)
set -euo pipefail
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
rooms=data/robot/rooms
git rev-parse -q --verify refs/tags/freeze-v3 > /dev/null || { echo "no tag freeze-v3"; exit 1; }
git diff --quiet freeze-v3 -- src configs scripts splits uv.lock || { echo "changed since the freeze"; exit 1; }

once() {  # CONFIG DATA OUT
  [ ! -e $3 ] || { echo "$3 exists: this test is run once"; exit 1; }
  mkdir -p $3
  { date -u +%FT%TZ; git rev-parse HEAD freeze-v3; } > $3/started.txt
  $python -m psm.cli run --config $1 --data $2 --out $3
  $python report/records.py export $1 $2 $3
  $python robot/table.py $2 $3
  for what in disagreements failures; do
    $python -m psm.cli $what --config $1 --data $2 --run $3 --out $3/cases > $3/$what.txt
  done
  $python report/places.py $1 $2 $3 > $3/places.txt
}

case $1 in
rooms)
  mkdir -p runs/robot_facts
  $python robot/convert.py kitchen living | tee runs/robot_facts/rooms.txt
  $python robot/cups.py $rooms runs/robot_facts/cups ;;
labels)
  $python -m psm.cli make-queries --config robot/synthetic_set.yaml --data $rooms
  mkdir -p runs/robot_facts
  $python robot/labels.py check $rooms > runs/robot_facts/empty.txt
  $python robot/labels.py $rooms > runs/robot_facts/labels.txt
  once robot/synthetic_set.yaml $rooms runs/robot_synthetic_set
  once robot/3rscan_set.yaml $rooms runs/robot_3rscan_set ;;
detector)
  $python robot/detected.py build $rooms $2 data/robot/detector
  once robot/synthetic_set.yaml data/robot/detector runs/robot_detector
  cp data/robot/detector/boxes.json runs/robot_detector/boxes.json ;;
esac
