#!/bin/bash
# Keep the two candidate budgets separate and leave the normal server untouched.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p .runtime/v64
out=$(mktemp -d .runtime/v64/depth.XXXXXXXX)
echo "$out"
# No cache, prepared-server or pacing settings may leak from another experiment.
export POLICY_LOAD_STAGGER=0 POLICY_READY=0 POLICY_LOAD_WIDE=0
for depth in 10 3; do
    POLICY_LOAD_BGE_DEPTH="$depth" bash ops/v64_load.sh | tee "$out/$depth.log"
done
full=$(head -1 "$out/10.log")
short=$(head -1 "$out/3.log")
.venv/bin/python -B -m eval.v64_depth "$full/load.json" "$short/load.json" --output "$out/report.json"
