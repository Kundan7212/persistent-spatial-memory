#!/usr/bin/env bash
# Every development number of the present method, for one tier: weights, curves, tables.
# About 5 minutes synthetic, 15 minutes 3RScan. The runs named phase4_* are the version before.
# Usage: bash scripts/development_tables.sh synthetic|3rscan
set -euo pipefail
tier=$1
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
config=configs/${tier}_dev.yaml data=data/$tier/dev facts=runs/v3_facts
weights=$facts/left_out_$tier.json raw=runs/v3_raw_$tier
tables=runs/v3_${tier}_leave_one_out
mkdir -p $facts

$python scripts/fit_identity.py $data configs/identity_$tier.json $weights > $facts/identity_$tier.txt
for part in pairs sizes_as_measured; do  # only for the ablation
  $python scripts/fit_identity.py $data $facts/unused_$tier.json ${weights%.json}_$part.json $part \
    > $facts/identity_${tier}_$part.txt
done
rm $facts/unused_$tier.json

$python scripts/leave_one_room_out.py $config $data $weights $raw > /dev/null
$python scripts/fit_decision.py $config $data $raw $tables configs/decision_$tier.json > $facts/decision_$tier.txt
$python -m psm.cli run --config $config --data $data --out runs/v3_${tier}_dev
$python -m psm.cli score --config $config --data $data --out runs/v3_${tier}_dev > /dev/null
$python scripts/ablate.py $config $data $weights $raw runs/v3_ablation_$tier
$python scripts/compare_systems.py $config $data $tables ours > $facts/compare_$tier.txt
$python scripts/compare_systems.py $config $data runs/v3_ablation_$tier ours > $facts/ablation_$tier.txt
$python scripts/gap_length.py $config $data $tables > $facts/gap_$tier.txt
$python scripts/label_sensitivity.py $config $data $tables > $facts/labels_$tier.txt
for what in disagreements failures; do
  $python -m psm.cli $what --config $config --data $data --run $tables --out runs/v3_cases/$tier > $facts/${what}_$tier.txt
done
