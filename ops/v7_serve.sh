#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
.venv/bin/python -B - <<'PY'
from agent.visual7 import status
s=status()
print("Visual search",s["snapshot"],s["pages"],"pages,",s["indexed_pages"],"in complete ColPali editions.")
if not s["runtime"] or not s["pages"]:
    print("Visual models or pages unavailable. See docs/v7/README.md for setup.")
PY
exec bash ops/v65_serve.sh
