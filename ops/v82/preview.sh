#!/bin/bash
# Optional Mac preview using only the provisioned V8.2 test VM.
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
runtime=$PWD/.runtime/v82
if [[ ! -s "$runtime/lima-path" || ! -x "$runtime/portable/bin/limactl" ]]; then
  echo "Local VM unavailable. See docs/v8.2/README.md for Docker setup." >&2
  exit 1
fi
LIMA_HOME=$(cat "$runtime/lima-path")
if [[ "$LIMA_HOME" != /private/tmp/pl82.*/work || ! -O "$LIMA_HOME" || ! -d "$LIMA_HOME/pl82" ]]; then
  echo "Temporary VM no longer available. Use the Docker setup." >&2
  exit 1
fi
export LIMA_HOME LIMA_CACHE_DIR="$runtime/cache" PATH="$runtime/portable/bin:$PATH"
export DOCKER_HOST="unix://$LIMA_HOME/pl82/sock/docker.sock" DOCKER_CONFIG="$runtime/docker-config"
export PL_COMPOSE="$runtime/portable/docker-compose-darwin-aarch64"
case "${1:-status}" in
  up)
    limactl start --tty=false pl82
    limactl shell pl82 sh -c 'sudo chown "$(id -un)" /var/run/docker.sock'
    bash ops/v82/stack.sh up ;;
  stop)
    bash ops/v82/stack.sh stop
    limactl stop pl82 ;;
  status) limactl list pl82 ;;
  *) exit 2 ;;
esac
