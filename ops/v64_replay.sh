#!/bin/bash
# Run with an existing private trial directory to resume an interrupted replay.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p .runtime/v64
folder=${1:-$(mktemp -d .runtime/v64/replay.XXXXXXXX)}
[[ "$folder" =~ ^\.runtime/v64/replay\.[a-zA-Z0-9]+$ && -d "$folder" ]] || exit 2
echo "$folder"
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
for run in first repeat; do
    .venv/bin/python -B -m eval.v64_replay "$run" "$folder"
done
.runtime/v5/tools/bin/python -B -m eval.v64_replay score "$folder"
