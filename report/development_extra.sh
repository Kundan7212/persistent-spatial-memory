#!/usr/bin/env bash
# The other development tables of the present method, for one tier, after
# scripts/development_tables.sh. Parts that do not depend on each other run side by side.
# About 15 minutes synthetic, 20 minutes 3RScan. Usage: bash report/development_extra.sh TIER TEMP_DIR
set -euo pipefail
tier=$1 temp="$2"
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
config=configs/${tier}_dev.yaml data=data/$tier/dev facts=runs/v3_facts
run=runs/v3_${tier}_leave_one_out

$python report/extra.py tables $config $data $run runs/v3_raw_$tier > $facts/extra_$tier.txt
if [ $tier = 3rscan ]; then
  $python report/told.py $data runs/v3_not_told_3rscan
  $python scripts/compare_systems.py $config $data runs/v3_not_told_3rscan ours_not_told > $facts/not_told_3rscan.txt
  $python scripts/exchange.py real $config $data runs/v3_exchange_3rscan $facts/exchange_3rscan.txt > /dev/null
else
  $python scripts/exchange.py configs/bonus_exchange.yaml $config data/synthetic/exchange runs/v3_exchange_synthetic $facts/exchange_synthetic.txt > /dev/null
  for x in exchange dev; do
    echo "# data/synthetic/$x"
    $python scripts/find_overturned.py $config data/synthetic/$x
  done > $facts/overturned_synthetic.txt
fi
$python scripts/robustness.py $config $data "$temp/robustness_$tier" $facts/robustness_$tier.txt
