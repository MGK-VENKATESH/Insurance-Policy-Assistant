#!/bin/bash
# Optional cold-ranking load experiment using only expected edition IDs at startup.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .runtime/v62
export HF_HUB_OFFLINE=1 POLICY_DB=v62-performance.sqlite
export POLICY_WARM_EDITIONS="$(.venv/bin/python -B -c "from corpus import read; print(','.join(sorted({r['policy'] for r in read('eval/v2/lab.jsonl')})))")"
export POLICY_WARM_INFERENCE=1
export POLICY_LOAD_MISS_ONLY=1 POLICY_LOAD_PORT=8162
export POLICY_LOAD_OUTPUT=".runtime/v62/prepared-$(date +%Y%m%d-%H%M%S).json"
.venv/bin/python -m uvicorn retrieval.warm62:app --host 127.0.0.1 --port "$POLICY_LOAD_PORT" --no-access-log &
server=$!
trap 'kill -TERM "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true' EXIT
for attempt in {1..90}; do
    kill -0 "$server"
    if curl --silent --fail "http://127.0.0.1:$POLICY_LOAD_PORT/health" >/dev/null; then
        sleep 1
        kill -0 "$server"
        .runtime/v5/tools/bin/python -B ops/v62_load.py
        echo "$POLICY_LOAD_OUTPUT"
        exit 0
    fi
    sleep 1
done
echo "Server never became ready" >&2
exit 1
