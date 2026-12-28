#!/bin/bash
set -eu
export MPLBACKEND=Agg
.venv/bin/python -m eval.failures
.venv/bin/python -m eval.notebooks 2 3
while [ ! -s data/$(cat data/snapshot)/Q140.json ]; do sleep 5; done
.venv/bin/python -u - <<'PY'
from eval.benchmark import *
methods=['fixed','overlap','dense','bm25','hybrid']
with connect() as db:
    for method in ['bge5','bge3','bge','graph']:
        print(method)
        run(method,db)
        methods.append(method);report(methods)
PY
.venv/bin/python -m eval.notebooks 4 5 6
