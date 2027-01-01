#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
[[ ! -L .runtime && ! -L .runtime/v91 ]] || exit 2
mkdir -p .runtime/v91
export POLICY_PORT=8191 POLICY_OBSERVE=1 POLICY_CORRECTIVE=1 HF_HUB_OFFLINE=1
export POLICY_DB="$PWD/.runtime/v91/test.sqlite" POLICY_REVIEW_DB="$PWD/.runtime/v91/unused.sqlite"
export POLICY_OBS_DB="$PWD/.runtime/v91/testing.sqlite" POLICY_REVIEW_DIR="$PWD/.runtime/v91/unused-review"
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false RAGAS_DO_NOT_TRACK=true
export OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
py=(.venv/bin/python -B -m)
case ${1:-} in
 replay) "${py[@]}" eval.v91.replay ;;
 prepare|blind|score) "${py[@]}" eval.v91.compare "$1" ;;
 probes|repeat|verify|manifest|private) "${py[@]}" eval.v91.release "$1" ;;
 preview) bash ops/v91_preview.sh ;;
 test) "${py[@]}" pytest -q tests/test_release91.py tests/test_correction9.py ;;
 *) echo "Use replay, prepare, probes, repeat, manifest, verify, private, test or preview"; exit 2 ;;
esac
