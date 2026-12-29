#!/bin/bash
# Resume from trusted files. None of these commands supplies a review decision.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export HF_HUB_OFFLINE=1
export MPLCONFIGDIR="$PWD/.runtime/v62/mpl"
py=.venv/bin/python
case "${1:-status}" in
  status) "$py" -m ops.v62_status ;;
  prepare)
    "$py" -m eval.v62_dataset
    "$py" -m eval.v62_export
    "$py" -m agent.review
    "$py" -m eval.v6_review
    ;;
  capture) "$py" -m eval.v6_capture ;;
  draft|gold|benchmark)
    if [ "$1" = gold ]; then "$py" -m eval.v62_export --adjudicated; fi
    "$py" -m eval.v62_rank "$1"
    "$py" -m eval.v62_rank "$1" --repeat
    .runtime/v5/tools/bin/python -m eval.v62_score "$1"
    if [ "$1" = draft ]; then bash ops/v62_ci.sh draft; fi
    ;;
  report) "$py" -m eval.v6_review ;;
  *) echo 'Use status, prepare, capture, draft, gold, benchmark or report.' >&2; exit 2 ;;
esac
