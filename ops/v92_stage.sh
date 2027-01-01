#!/bin/bash
# A temporary authenticated host worker with an optional loopback-only Linux proxy.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
[[ ! -L .runtime && ! -L .runtime/v92 ]] || exit 2
mkdir -p .runtime/v92
export POLICY_STAGE92=1
export OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false POLICY_OBSERVE=0
py=.venv/bin/python
[[ -f .runtime/v92/keys.json ]] || "$py" -B -m agent.serve91 init
for port in 8192 8194 8195; do
    if nc -z 127.0.0.1 "$port"; then echo "Port $port in use"; exit 2; fi
done
if [[ ${1:-} == serve ]]; then
    exec "$py" -B -m uvicorn agent.serve91:app --host 127.0.0.1 --port 8192 --no-access-log
fi
cleanup(){
    if [[ -n ${container:-} ]]; then limactl shell pl82 sudo docker stop "$container" || true; fi
    if [[ -n ${tunnel:-} ]]; then kill "$tunnel" || true; fi
    if [[ -n ${server:-} ]]; then kill -TERM "$server" || true; wait "$server" || true; fi
}
trap cleanup EXIT
worker_port=8192
export POLICY_LOAD_PORT=8192
if [[ ${1:-} == gateway ]]; then
    export PATH="$PWD/.runtime/v82/portable/bin:$PATH"
    LIMA_HOME=$(cat .runtime/v82/lima-path)
    [[ "$LIMA_HOME" == /private/tmp/pl82.*/work && -O "$LIMA_HOME" ]] || exit 2
    export LIMA_HOME LIMA_CACHE_DIR="$PWD/.runtime/v82/cache"
    ssh -N -F "$LIMA_HOME/pl82/ssh.config" -o ExitOnForwardFailure=yes -o ControlPath=none \
        -R 127.0.0.1:8192:127.0.0.1:8195 -L 127.0.0.1:8194:127.0.0.1:8193 lima-pl82 &
    tunnel=$!
    sleep 2
    kill -0 "$tunnel"
    container=$(limactl shell pl82 sudo docker run -d --network host --read-only --cap-drop ALL \
      --tmpfs /tmp:size=8m,noexec,nosuid,nodev --security-opt=no-new-privileges --memory=64m \
      --pids-limit 32 --rm --name policylens92-test policylens-gateway:9.1)
    worker_port=8195
    export POLICY_LOAD_PORT=8194
elif [[ ${1:-} != direct ]]; then
    echo "Use serve, direct or gateway"; exit 2
fi
"$py" -B -m uvicorn agent.serve91:app --host 127.0.0.1 --port "$worker_port" --no-access-log >.runtime/v92/server.log 2>&1 &
server=$!
for i in {1..90}; do
    kill -0 "$server"
    if curl -fsS --max-time 2 "http://127.0.0.1:$POLICY_LOAD_PORT/health" 2>/dev/null | grep -q '9.2.0'; then
        .runtime/v5/tools/bin/python -B ops/v92_load.py
        exit 0
    fi
    sleep 1
done
exit 1
