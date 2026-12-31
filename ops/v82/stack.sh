#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
mkdir -p .runtime/v82
secrets=.runtime/v82/stack.env
if [[ ! -f $secrets ]]; then
    .venv/bin/python -B - <<'PY'
from secrets import token_hex
with open(".runtime/v82/stack.env","x") as out:
    for key in "PG SALT KEY CH REDIS S3 AUTH PUBLIC SECRET LOGIN".split():
        prefix={"PUBLIC":"pk-lf-","SECRET":"sk-lf-"}.get(key,"")
        print("PL_"+key+"="+prefix+token_hex(32),file=out)
PY
fi
case "${1:-status}" in
  up) set -- up -d ;;
  status) set -- ps ;;
  stop|restart|pull) set -- "$1" ;;
  check) set -- config -q ;;
  *) echo 'Use check, pull, up, status, restart or stop.' >&2; exit 2 ;;
esac
if [[ -n "${PL_COMPOSE:-}" ]]; then
  cmd=("$PL_COMPOSE")
else
  cmd=(docker compose)
fi
exec "${cmd[@]}" --env-file "$secrets" -p policylens82 -f ops/v82/compose.yaml "$@"
