#!/usr/bin/env bash
# Every development number of Phase 4, for one tier. About 5 minutes synthetic, 15 minutes 3RScan.
# Usage: bash scripts/development_tables.sh synthetic|3rscan
set -euo pipefail
tier=$1
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
config=configs/${tier}_dev.yaml data=data/$tier/dev facts=runs/phase4_facts
weights=runs/phase3_facts/left_out_$tier.json raw=runs/phase4_raw_$tier
tables=runs/phase4_${tier}_leave_one_out
mkdir -p $facts

$python scripts/leave_one_room_out.py $config $data $weights $raw > /dev/null
$python scripts/fit_decision.py $config $data $raw $tables configs/decision_$tier.json > $facts/decision_$tier.txt
$python -m psm.cli run --config $config --data $data --out runs/phase4_${tier}_dev
$python -m psm.cli score --config $config --data $data --out runs/phase4_${tier}_dev > /dev/null
$python scripts/ablate.py $config $data $weights $raw runs/phase4_ablation_$tier
$python scripts/compare_systems.py $config $data $tables ours > $facts/compare_$tier.txt
$python scripts/compare_systems.py $config $data runs/phase4_ablation_$tier ours > $facts/ablation_$tier.txt
$python scripts/gap_length.py $config $data $tables > $facts/gap_$tier.txt
$python scripts/label_sensitivity.py $config $data $tables > $facts/labels_$tier.txt
for what in disagreements failures; do
  $python -m psm.cli $what --config $config --data $data --run $tables --out runs/phase4_cases/$tier > $facts/${what}_$tier.txt
done
