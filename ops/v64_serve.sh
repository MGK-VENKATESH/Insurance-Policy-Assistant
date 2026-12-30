#!/bin/bash
# Launch from a checkout that already contains the verified corpus and models.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
port=${POLICY_PORT:-8130}
if [[ ! -x .venv/bin/python || ! -f data/active ]]; then
    echo 'This launcher requires the existing research environment and active corpus.' >&2
    exit 1
fi
.venv/bin/python -B - "$port" <<'PY'
import socket,sys
port = int(sys.argv[1])
with socket.socket() as sock:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(('127.0.0.1',port))
    except OSError as exc:
        sys.exit(f'Port {port} is unavailable. Stop the existing server or set POLICY_PORT to a different port. {exc}')
PY
# Cold readers can still use app:app without any prepared data.
.venv/bin/python -B -m retrieval.postings
export POLICY_READY=1
entry=retrieval.ready64:app
if [[ ${POLICY_TINY_READY:-0} == 1 ]]; then entry=retrieval.ready65:app; fi
exec .venv/bin/python -B -m uvicorn "$entry" --host 127.0.0.1 --port "$port" --no-access-log
