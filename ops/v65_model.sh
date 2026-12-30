#!/bin/bash
# Only model files leave the download server. No policy data is submitted.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
base=.runtime/v65
mkdir -p "$base"
sums="$PWD/config/tiny65.sha256"
verify() { (cd "$1" && shasum -a 256 -c "$sums"); }
if [[ -e "$base/tiny" ]]; then verify "$base/tiny"; exit 0; fi
dir=$(mktemp -d "$base/stage.XXXXXXXX")
rev=81d1926f67cb8eee2c2be17ca9f793c7c3bd20cc
for file in config.json model.safetensors special_tokens_map.json tokenizer.json tokenizer_config.json vocab.txt; do
    curl -fLsS --retry 2 --max-time 120 "https://huggingface.co/cross-encoder/ms-marco-TinyBERT-L2-v2/resolve/$rev/$file" -o "$dir/$file"
done
verify "$dir"
mv "$dir" "$base/tiny"
