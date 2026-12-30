#!/bin/bash
# Only the process started here is stopped. Never replace a prior measurement.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
folder=.runtime/v64
if [[ -n ${POLICY_LOAD_TINY:-} || ${POLICY_TINY_READY:-0} == 1 ]]; then folder=.runtime/v65; fi
mkdir -p "$folder"
export POLICY_LOAD_PORT="${POLICY_LOAD_PORT:-8168}"
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export POLICY_LOAD_COMPARE=1
run=$(mktemp -d "$folder"/load.XXXXXXXX)
export POLICY_LOAD_OUTPUT="$run/load.json" POLICY_REVIEW_DIR="$run/review"
export POLICY_DB="$PWD/$run/workspace.sqlite"
echo "$run"
entry=app:app
if [[ ${POLICY_READY:-0} == 1 ]]; then entry=retrieval.ready64:app; fi
if [[ $folder == .runtime/v65 && ${POLICY_READY:-0} == 1 ]]; then entry=retrieval.ready65:app; fi
.venv/bin/python -B -m uvicorn "$entry" --host 127.0.0.1 --port "$POLICY_LOAD_PORT" --no-access-log > "$run/server.log" 2>&1 &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
for i in {1..150}; do
    if ! kill -0 "$pid" 2>/dev/null; then tail -20 "$run/server.log"; exit 1; fi
    if grep -q "Uvicorn running" "$run/server.log"; then
        .runtime/v5/tools/bin/python -B ops/v62_load.py | tee "$run/load.log"
        exit 0
    fi
    sleep 1
done
echo "Timed out waiting for the test server." >&2
exit 1
