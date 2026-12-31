#!/bin/bash
# Offline by default. The isolated RAGAS interpreter never imports the dashboard.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1
export RAGAS_DO_NOT_TRACK=true LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
export PYTHONDONTWRITEBYTECODE=1
export POLICY_DB="$PWD/.runtime/v81/test.sqlite" POLICY_REVIEW_DIR="$PWD/.runtime/v81/review"
export POLICY_REVIEW_DB="$PWD/.runtime/v81/review.sqlite"
py=.venv/bin/python
metrics=.runtime/v81/venv/bin/python
case "${1:-report}" in
  setup)
    "$py" -m venv .runtime/v81/venv
    "$metrics" -m pip install -r requirements-v81.lock
    "$metrics" -m pip check ;;
  generate)
    "$py" -m eval.v81.prepare
    "$metrics" -m eval.v81.synthesize
    "$py" -m eval.v81.audit ;;
  audit|review|regression) "$py" -m "eval.v81.$1" ;;
  replay)
    "$py" -m eval.v81.audit
    "$py" -m eval.v81.replay --retry-errors
    "$py" -m eval.v81.replay --split judge --retry-errors
    "$py" -m eval.v81.review ;;
  serve-judge)
    export OLLAMA_HOST=127.0.0.1:11439 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=2 OLLAMA_NO_CLOUD=1
    exec ollama serve ;;
  smoke|calibrate|score)
    if [ "$1" = score ]; then
      "$py" -m eval.v81.audit
      "$py" -m eval.v81.report
    fi
    "$metrics" -m eval.v81.metrics --mode "$1" ;;
  report)
    "$py" -m eval.v81.audit
    "$py" -m eval.v81.report ;;
  *) echo "Use setup, generate, audit, replay, review, regression, serve-judge, smoke, calibrate, score or report." >&2
     exit 2 ;;
esac
