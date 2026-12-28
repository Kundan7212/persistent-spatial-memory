#!/usr/bin/env bash
# The detector test on development rooms, after report/detector_boxes.py has read all frames (D43).
# Usage: bash report/detector_run.sh data/detector/boxes.jsonl
set -euo pipefail
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
config=configs/3rscan_dev.yaml runs=runs/v3_detector_3rscan facts=runs/v3_facts
[ "$(wc -l < "$1")" -eq "$(wc -l < data/detector/frames.txt)" ] || { echo "frames are missing"; exit 1; }
$python report/detector.py build "$1"
for boxes in usual detector single; do  # a finished part is not run again
  [ -e $runs/$boxes/run.json ] && continue
  $python -m psm.cli run --config $config --data data/3rscan/${boxes}_boxes --out $runs/$boxes
done
for boxes in detector single; do
  echo "Boxes: $boxes"
  $python scripts/compare_systems.py $config data/3rscan/${boxes}_boxes $runs/$boxes ours
done > $facts/detector_compare.txt
$python report/detector.py table > $facts/detector_3rscan.txt
