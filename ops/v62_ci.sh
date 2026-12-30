#!/bin/bash
# Local execution only. A maintainer checks out and reviews the exact PR revision.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
# Keep diagnostic trials out of the fixed, private release workload.
unset POLICY_BM25S65 POLICY_BATCH65 POLICY_LOAD_TINY POLICY_LOAD_BGE_DEPTH POLICY_LOAD_WIDE POLICY_LOAD_SKIP_REPEAT POLICY_LOAD_STAGGER
py=.venv/bin/python
if [ "${1:-audit}" != run ]; then
    exec "$py" -m eval.v62_regression "${@:-audit}"
fi

"$py" -m eval.v62_regression preflight
run_id="$("$py" -c 'import time; print(time.time_ns())')"
export POLICY_DB="v62-ci-$run_id.sqlite"
echo "Private run $run_id"
"$py" -m pytest -q
"$py" -m eval.v62_regression capture "$run_id"
# Fresh server, no connection to the user's interactive session.
"$py" -m uvicorn app:app --host 127.0.0.1 --port 8164 --no-access-log &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
"$py" -m eval.v62_regression load "$run_id" "$pid"
echo "Validate exact answer judgments with bash ops/v62_ci.sh score $run_id"
