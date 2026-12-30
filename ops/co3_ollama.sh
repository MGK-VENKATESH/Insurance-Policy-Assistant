#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
source ops/co3_env.sh
test -d "$OLLAMA_MODELS/manifests" || { echo 'CO3 local models missing' >&2; exit 1; }
# Keep server keys, logs and model updates separate from the user's Ollama app.
export HOME="$PWD/.runtime/co3-work/ollama-home"
mkdir -p "$HOME"
exec ollama serve
