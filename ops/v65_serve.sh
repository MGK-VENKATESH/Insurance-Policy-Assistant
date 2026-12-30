#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
source ops/co3_env.sh
bash ops/v65_model.sh
if [[ ${POLICY_BM25S65:-0} == 1 ]]; then
    export PYTHONPATH="$PWD/.runtime/v65/tools${PYTHONPATH:+:$PYTHONPATH}"
    .venv/bin/python -B -c "import bm25s; assert bm25s.__version__ == '0.2.14'"
fi
export POLICY_TINY_READY=1 POLICY_BATCH65="${POLICY_BATCH65:-1}"
exec bash ops/v64_serve.sh
