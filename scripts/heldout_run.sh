#!/usr/bin/env bash
# The one held-out run of the second version (EVAL_PROTOCOL section 12). Written before the freeze;
# not to be edited after. That of the first version is at the tag freeze-v2.
# Refuses to run without the tag, with changed code or settings, or a second time.
# Real rooms first need: python scripts/download_3rscan.py heldout_v3 --heldout-archives
# Usage: bash scripts/heldout_run.sh synthetic|3rscan
set -euo pipefail
tier=$1
python=.venv/Scripts/python; [ -x $python ] || python=.venv/bin/python
config=configs/${tier}_heldout.yaml data=data/$tier/heldout_v3 out=runs/heldout_v3_$tier
git rev-parse -q --verify refs/tags/freeze-v3 > /dev/null || { echo "no tag freeze-v3"; exit 1; }
git diff --quiet freeze-v3 -- src configs scripts splits uv.lock || { echo "changed since the freeze"; exit 1; }
[ ! -e $out ] || { echo "$out exists: the held-out rooms are run once"; exit 1; }
mkdir -p $out
{ date -u +%FT%TZ; git rev-parse HEAD freeze-v3; } > $out/started.txt

$python -m psm.cli all --config $config --data $data --out $out
$python scripts/compare_systems.py $config $data $out ours > $out/compare.txt
$python scripts/gap_length.py $config $data $out > $out/gap.txt
$python scripts/label_sensitivity.py $config $data $out > $out/labels.txt
for what in disagreements failures; do
  $python -m psm.cli $what --config $config --data $data --run $out --out $out/cases > $out/$what.txt
done
if [ $tier = 3rscan ]; then
  $python scripts/exchange.py real $config $data $out/exchange $out/exchange.txt
fi
