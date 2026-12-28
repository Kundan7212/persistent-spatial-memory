#!/usr/bin/env bash
# The extra tables for the held-out rooms, declared before the run (docs/DECISIONS.md D33, D42).
# Reads the finished held-out run and changes nothing in it. Refuses to run twice.
# Usage: bash report/heldout_extra.sh synthetic|3rscan        (after scripts/heldout_run.sh)
set -euo pipefail
tier=$1
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
config=configs/${tier}_heldout.yaml data=data/$tier/heldout_v3 run=runs/heldout_v3_$tier
out=runs/heldout_v3_${tier}_extra
[ -e $run/failures.txt ] || { echo "$run is not finished"; exit 1; }
[ ! -e $out ] || { echo "$out exists: run once"; exit 1; }
git diff --quiet HEAD -- report src configs || { echo "commit first"; exit 1; }
mkdir -p $out
$python report/records.py export $config $data $run
$python report/records.py check $run
$python report/extra.py answers raw $config $data $out/raw
$python report/extra.py tables $config $data $run $out/raw > $out/extra.txt
if [ $tier = 3rscan ]; then
  $python report/extra.py answers not_told $config $data $out/not_told
  for s in ours persistence_map greedy_map last_sighting; do cp $run/predictions_$s.jsonl $out/not_told/; done
  $python scripts/compare_systems.py $config $data $out/not_told ours_not_told > $out/compare_not_told.txt
fi
