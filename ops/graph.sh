#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
source ops/co3_env.sh
# The historical graph files in .runtime/neo4j-community-5.26.0 stay untouched.
N="$PWD/.runtime/co3-work/neo4j-community-5.26.0"
test -x "$N/bin/neo4j" && grep -Fxq 'server.bolt.listen_address=127.0.0.1:17688' "$N/conf/neo4j.conf" || {
    echo 'The local CO3 graph or its private Bolt configuration is missing.' >&2
    exit 1
}
exec "$N/bin/neo4j" "${1:-start}"
