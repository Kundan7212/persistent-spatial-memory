#!/usr/bin/env bash
# The third version differs from the second only in when it says "unknown" (D46). So its development
# numbers come from the raw answers already saved in runs/v3_raw_*. Under a minute per tier.
# Usage: bash scripts/limits_tables.sh synthetic|3rscan
set -euo pipefail
tier=$1
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
config=configs/${tier}_dev.yaml data=data/$tier/dev facts=runs/v4_facts
tables=runs/v4_${tier}_leave_one_out before=runs/v3_${tier}_leave_one_out
mkdir -p $facts

$python scripts/fit_decision.py $config $data runs/v3_raw_$tier $tables configs/decision_$tier.json > $facts/decision_$tier.txt
$python scripts/compare_versions.py $config $data $before $tables > $facts/limits_$tier.txt
$python scripts/compare_systems.py $config $data $tables ours > $facts/compare_$tier.txt
