#!/bin/bash
# Offline model execution. The optional collector is always on loopback.
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
mkdir -p .runtime/v82
export LANGCHAIN_TRACING_V2=false LANGSMITH_TRACING=false HF_HUB_OFFLINE=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 RAGAS_DO_NOT_TRACK=true
export POLICY_DB="$PWD/.runtime/v82/probe-chat.sqlite"
export POLICY_REVIEW_DB="$PWD/.runtime/v82/unused-review.sqlite"
export POLICY_REVIEW_DIR="$PWD/.runtime/v82/unused-review"
# Keep the historical V8.2 commands on their original workflow and spool.
export POLICY_CORRECTIVE=0 POLICY_OBS_DB="$PWD/.runtime/v82/live.sqlite"
export POLICY_PORT=8182 POLICY_OBSERVE=1
python_cmd=(.venv/bin/python -B -m)
action=${1:-status}
if (( $# )); then shift; fi
case "$action" in
  probes|alerts|http|manifest|regression|privacy) "${python_cmd[@]}" "eval.v82.$action" "$@" ;;
  export) "${python_cmd[@]}" ops.v82.export "$@" ;;
  daily)
    # Restart-safe. Each invocation skips today's completed probe IDs.
    while true; do
      "${python_cmd[@]}" eval.v82.probes || echo "Probe batch incomplete, will retry."
      if [[ -f .runtime/v82/stack.env ]]; then
        "${python_cmd[@]}" ops.v82.export || echo "Local export deferred."
      fi
      sleep 3600
    done ;;
  status)
    .venv/bin/python -B - <<'PY'
from agent.monitor82 import overview
for traffic in ("live","synthetic"):
    info=overview(traffic)
    if info["available"]:
        print(traffic,info["metrics"]["n"],"traces,",info["pending"],"pending")
    else:
        print(traffic,"spool unavailable")
PY
    ;;
  *) echo "Use status, probes, daily, export, alerts, http, regression, manifest or privacy" >&2; exit 2 ;;
esac
