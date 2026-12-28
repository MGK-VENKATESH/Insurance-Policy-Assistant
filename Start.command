#!/bin/bash
set -eu
cd "$(dirname "$0")"
if curl -fsS http://127.0.0.1:8130/health | grep -q '"snapshot"'; then
 open http://127.0.0.1:8130
 exit 0
fi
( for attempt in {1..30}; do
  if curl -fsS http://127.0.0.1:8130/health 2>/dev/null | grep -q '"snapshot"'; then open http://127.0.0.1:8130; exit 0; fi
  sleep 1
done ) &
exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8130 --no-access-log
