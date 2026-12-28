#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
N=.runtime/neo4j-community-5.26.0
if [ ! -d "$N" ]; then
 mkdir -p .runtime
 curl -fsSL https://dist.neo4j.org/neo4j-community-5.26.0-unix.tar.gz -o .runtime/neo.tar.gz
 tar -xzf .runtime/neo.tar.gz -C .runtime
fi
if [ ! -e .runtime/password ]; then
 (umask 077; openssl rand -hex 20 > .runtime/password)
 sed -i.bak "/^server.http.enabled=true/d" "$N/conf/neo4j.conf"
 cat >> "$N/conf/neo4j.conf" <<CONF
server.bolt.listen_address=127.0.0.1:17687
server.http.enabled=false
server.memory.heap.initial_size=256m
server.memory.heap.max_size=512m
server.memory.pagecache.size=128m
CONF
 "$N/bin/neo4j-admin" dbms set-initial-password "$(cat .runtime/password)"
fi
"$N/bin/neo4j" "${1:-start}"
