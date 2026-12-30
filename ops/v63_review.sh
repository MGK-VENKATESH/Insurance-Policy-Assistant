#!/bin/bash
# Open the existing workspace or start a local-only server. Never echo keys.
set -eu
cd "$(dirname "$0")/.."
case "${1:-A}" in A|B|Lead) role="${1:-A}" ;; *) echo 'Use A, B or Lead.' >&2; exit 2 ;; esac
export HF_HUB_OFFLINE=1
source ops/co3_env.sh
py=.venv/bin/python
"$py" -m ops.v63 status
base=http://127.0.0.1:8230
file=".runtime/co3-work/reviews/$(cat data/active)/$role.key"
test -s "$file" || { echo 'Restore your original reviewer key first.' >&2; exit 1; }
ready(){
  curl --noproxy '*' -fsS --max-time 3 "$base/openapi.json" 2>/dev/null |
    "$py" -c 'import json,sys; d=json.load(sys.stdin); sys.exit(d["info"]["version"]!=json.load(open("config/v65.json"))["version"] or "/api/v6/drafts/gold/{key}" not in d["paths"])' 2>/dev/null
}
pid=''
if ! ready; then
  if nc -z 127.0.0.1 8230; then
    echo 'A different service is using port 8230. Check it before starting PolicyLens.' >&2
    exit 1
  fi
  "$py" -m uvicorn app:app --host 127.0.0.1 --port 8230 --no-access-log &
  pid=$!
  trap 'kill -TERM "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
  for attempt in {1..45}; do
    kill -0 "$pid" || exit 1
    if ready; then break; fi
    sleep 1
  done
  ready || { echo 'Dashboard did not become ready.' >&2; exit 1; }
fi
pbcopy < "$file"
echo "Copied the private $role key. Paste into Reviewer key with Command+V. Clear the clipboard after signing in."
echo "$base/review"
open "$base/review" || echo 'Open the link above manually.'
if [ -n "$pid" ]; then
  echo 'Leave this terminal running. Control+C stops this server.'
  wait "$pid"
fi
