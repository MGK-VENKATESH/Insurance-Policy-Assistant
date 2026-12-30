#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export POLICY_BATCH65="${POLICY_BATCH65:-1}"
export POLICY_LOAD_TINY="${1:-3}" POLICY_READY=1
bash ops/v65_model.sh
exec bash ops/v64_load.sh
