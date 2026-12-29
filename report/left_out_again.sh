#!/usr/bin/env bash
# Every development table that needs weights fitted without the room, with the corrected fit (D48).
# Same code as scripts/development_tables.sh, other weights. The tables made before the freeze stay
# (runs/v3_raw_*, runs/v3_*_leave_one_out), because the frozen curves and thresholds come from them.
# About 5 minutes synthetic, 15 minutes 3RScan. Usage: bash report/left_out_again.sh synthetic|3rscan
set -euo pipefail
tier=$1
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
config=configs/${tier}_dev.yaml data=data/$tier/dev facts=runs/v3_clean_facts
weights=$facts/left_out_$tier.json raw=runs/v3_clean_raw_$tier
tables=runs/v3_clean_${tier}_leave_one_out
mkdir -p $facts

if [ ! -f $weights ]; then
  $python report/left_out.py $data $weights
  $python report/left_out.py $data ${weights%.json}_sizes_as_measured.json sizes_as_measured
  cp runs/v3_facts/left_out_${tier}_pairs.json $facts/  # this simple fit starts from zero anyway
fi
$python scripts/leave_one_room_out.py $config $data $weights $raw > /dev/null
$python scripts/fit_decision.py $config $data $raw $tables $facts/unused_$tier.json > $facts/decision_$tier.txt
rm $facts/unused_$tier.json
$python scripts/ablate.py $config $data $weights $raw runs/v3_clean_ablation_$tier
$python scripts/compare_systems.py $config $data $tables ours > $facts/compare_$tier.txt
$python scripts/compare_systems.py $config $data runs/v3_clean_ablation_$tier ours > $facts/ablation_$tier.txt
$python scripts/gap_length.py $config $data $tables > $facts/gap_$tier.txt
$python scripts/label_sensitivity.py $config $data $tables > $facts/labels_$tier.txt
$python report/extra.py tables $config $data $tables $raw > $facts/extra_$tier.txt
if [ $tier = 3rscan ]; then
  $python report/told.py $data runs/v3_clean_not_told_3rscan $weights $tables
  $python scripts/compare_systems.py $config $data runs/v3_clean_not_told_3rscan ours_not_told > $facts/not_told_3rscan.txt
fi
