#!/bin/bash
set -eu
cd "$(dirname "$0")"
exec bash ops/co3.sh
