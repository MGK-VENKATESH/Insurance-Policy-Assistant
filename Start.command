#!/bin/bash
# Open only this development release, and wait for the prepared models on cold starts.
set -euo pipefail
cd "$(dirname "$0")"
unset POLICY_DB POLICY_REVIEW_DB POLICY_REVIEW_DIR
export POLICY_PORT=8130
url="http://127.0.0.1:$POLICY_PORT"
ready() {
    curl -fsS --max-time 3 "$url/health" 2>/dev/null |
        .venv/bin/python -B -c 'import json,sys
health=json.load(sys.stdin)
cfg=json.load(open("config/v92.json"))
sys.exit(any(health.get(k)!=cfg[k] for k in ("version","snapshot")))' 2>/dev/null
}
if ready; then
    open "$url/"
    exit 0
fi
if nc -z 127.0.0.1 "$POLICY_PORT"; then
    echo "A different service is on port $POLICY_PORT. Check that process before starting PolicyLens."
    exit 1
fi
server=$$
(
    for attempt in {1..120}; do
        kill -0 "$server" 2>/dev/null || exit 0
        if ready; then open "$url/"; exit 0; fi
        sleep 1
    done
    echo "Check startup messages before opening $url/."
) &
exec bash ops/v8_serve.sh
