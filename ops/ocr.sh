#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p .runtime/tessdata
dest=.runtime/tessdata/eng.traineddata
check() { echo "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2  $1" | shasum -a 256 -c -; }
if test -f "$dest" && check "$dest"; then exit 0; fi
curl -fsSL --max-time 90 https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/eng.traineddata -o "$dest.part"
check "$dest.part"
mv "$dest.part" "$dest"
