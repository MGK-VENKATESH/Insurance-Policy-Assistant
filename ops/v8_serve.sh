#!/bin/bash
# Use the development V7 visual index and V6.5 pre-warmed retrieval services.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export LANGCHAIN_TRACING_V2=false LANGSMITH_TRACING=false
.venv/bin/python -B - <<'PY'
from importlib.metadata import version
from agent.graph8 import CONFIG, LOW, HIGH
from live_corpus import snap
import json
release=json.load(open("config/v81.json"))
if snap != CONFIG["snapshot"] or snap != release["snapshot"]:
    raise SystemExit("V8 configuration and active snapshot disagree. Verify the release before serving.")
print("PolicyLens",release["version"],"LangGraph",version("langgraph"),"CRAG thresholds",LOW,HIGH)
PY
exec bash ops/v7_serve.sh
