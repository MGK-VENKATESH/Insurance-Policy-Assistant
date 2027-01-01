#!/bin/bash
# Run Playwright against a disposable dashboard and the latest synthetic traces only.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
if [[ -L .runtime || -L .runtime/v91 ]]; then exit 2; fi
if nc -z 127.0.0.1 8191; then echo "Port 8191 is busy"; exit 2; fi
export POLICY_PORT=8191 POLICY_CORRECTIVE=1 POLICY_OBSERVE=1
export OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false RAGAS_DO_NOT_TRACK=true
preview=$(mktemp -d "$PWD/.runtime/v91/preview.XXXXXXXX")
export POLICY_DB="$preview/chat.sqlite" POLICY_OBS_DB="$preview/traces.sqlite"
export POLICY_REVIEW_DB="$preview/unused.sqlite" POLICY_REVIEW_DIR="$preview/review"
.venv/bin/python -B - <<'PY'
import json,sqlite3
from agent import monitor82
latest={}
with sqlite3.connect("file:.runtime/v91/live.sqlite?mode=ro",uri=True) as db:
    for payload, in db.execute("SELECT payload FROM events WHERE traffic='synthetic' ORDER BY started"):
        item=json.loads(payload)
        latest[item["probe"]]=item
if len(latest)!=60:
    raise ValueError("Run bash ops/v91.sh probes first")
with monitor82.database() as db:
    for row in latest.values():
        monitor82.store(db,row)
PY
.venv/bin/python -B -m uvicorn app:app --host 127.0.0.1 --port 8191 --no-access-log >"$preview/ui.log" 2>&1 &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for i in {1..45}; do
    kill -0 "$pid" || exit 1
    if curl -fsS http://127.0.0.1:8191/ >/dev/null 2>&1; then break; fi
    sleep 1
done
node tests/correction9.cjs
