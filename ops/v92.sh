#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
[[ ! -L .runtime && ! -L .runtime/v92 ]] || exit 2
mkdir -p .runtime/v92
export POLICY_PORT=8196 POLICY_OBSERVE=1 POLICY_CORRECTIVE=1 HF_HUB_OFFLINE=1
export POLICY_DB="$PWD/.runtime/v92/test.sqlite" POLICY_REVIEW_DB="$PWD/.runtime/v92/unused.sqlite"
export POLICY_OBS_DB="$PWD/.runtime/v92/testing.sqlite" POLICY_REVIEW_DIR="$PWD/.runtime/v92/unused-review"
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false RAGAS_DO_NOT_TRACK=true
export OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
py=(.venv/bin/python -B -m)
case ${1:-} in
 replay|study|pairs) "${py[@]}" "eval.v92.$1" ;;
 judge) "${py[@]}" eval.v92.judge report ;;
 ragas) .runtime/v81/venv/bin/python -B -m eval.v92.judge score ;;
 prepare|blind|score) "${py[@]}" eval.v92.compare "$1" ;;
 probes|repeat|verify|manifest|private) "${py[@]}" eval.v92.release "$1" ;;
 preview) bash ops/v92_preview.sh ;;
 test) "${py[@]}" pytest -q tests/test_release92.py tests/test_correction9.py ;;
 *) echo "Use replay, study, pairs, judge, ragas, prepare, probes, repeat, manifest, verify, private, test or preview"; exit 2 ;;
esac
