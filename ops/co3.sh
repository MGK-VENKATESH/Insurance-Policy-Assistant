#!/bin/bash
# Start only the local services belonging to this copy. Ctrl+C stops our children.
set -euo pipefail
cd "$(dirname "$0")/.."
source ops/co3_env.sh
mode=${1:-dashboard}
case "$mode" in dashboard|--services) ;; *) echo 'Use bash ops/co3.sh [--services]' >&2; exit 2 ;; esac
for port in 8230 11435 17688; do
    if nc -z 127.0.0.1 "$port" 2>/dev/null; then
        echo "Port $port is in use. Stop the earlier CO3 session before restarting." >&2
        exit 1
    fi
done
for tool in ollama nc curl; do command -v "$tool" >/dev/null; done
test -x .venv/bin/python && test -s .runtime/password && test -s .runtime/v65/tiny/model.safetensors || {
    echo 'Incomplete CO3 package. Check Python, graph credentials and local model files.' >&2
    exit 1
}
web=''
model=''
graph=0
cleanup() {
    trap - EXIT INT TERM
    for proc in "$web" "$model"; do
        if [[ -n "$proc" ]]; then
            kill -TERM "$proc" 2>/dev/null || true
            wait "$proc" 2>/dev/null || true
        fi
    done
    if [[ "$graph" == 1 ]]; then bash ops/graph.sh stop; fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM
bash ops/co3_ollama.sh > .runtime/co3-work/ollama.log 2>&1 &
model=$!
bash ops/graph.sh start
graph=1
for attempt in {1..90}; do
    if ! kill -0 "$model" 2>/dev/null; then
        echo 'Check .runtime/co3-work/ollama.log' >&2
        exit 1
    fi
    if nc -z 127.0.0.1 17688 2>/dev/null && curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:11435/api/tags 2>/dev/null | grep -q 'qwen2.5:3b'; then
        echo 'CO3 graph and local model service are ready.'
        if [[ "$mode" == --services ]]; then wait "$model"; exit 0; fi
        echo 'Open http://127.0.0.1:8230 after Uvicorn starts. Press Control+C to stop.'
        bash ops/v65_serve.sh &
        web=$!
        wait "$web"
        exit 0
    fi
    sleep 1
done
echo 'CO3 services did not become ready. Check .runtime/co3-work for the service logs.' >&2
exit 1
