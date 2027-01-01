#!/bin/bash
# Only public development diagnostics. This command cannot release protected cases.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
if [[ -e config/v91.json ]]; then
    echo "V9.0 is archived at 06a3e41. Use ops/v91.sh in this development checkout." >&2
    exit 2
fi
if [[ -L .runtime || -L .runtime/v9 ]]; then exit 2; fi
mkdir -p .runtime/v9
export POLICY_DB="$PWD/.runtime/v9/bench.sqlite" POLICY_REVIEW_DB="$PWD/.runtime/v9/unused.sqlite"
export POLICY_REVIEW_DIR="$PWD/.runtime/v9/unused-review" POLICY_OBS_DB="$PWD/.runtime/v9/testing.sqlite"
export POLICY_PORT=8190 POLICY_CORRECTIVE=1 POLICY_OBSERVE=1
export OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false RAGAS_DO_NOT_TRACK=true
python_cmd=(.venv/bin/python -B -m)
case "${1:-}" in
  baseline|development|compare|manifest) "${python_cmd[@]}" "eval.v9.$1" ;;
  probes|http) "${python_cmd[@]}" eval.v9.bench "$1" ;;
  verify) "${python_cmd[@]}" ops.v9_verify ;;
  test) "${python_cmd[@]}" pytest -q tests/test_correction9.py ;;
  *) echo "Usage: bash ops/v9.sh {baseline|development|probes|http|compare|manifest|verify|test}" >&2; exit 2 ;;
esac
