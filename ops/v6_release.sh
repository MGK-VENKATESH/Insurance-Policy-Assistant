#!/bin/bash
# Run on the corpus Mac with the current app on port 8230 before merging.
set -eu
cd "$(dirname "$0")/.."
export HF_HUB_OFFLINE=1
py=.venv/bin/python
"$py" -m eval.v6_review --strict
"$py" -m eval.v6_adjudicated
"$py" -m eval.v6_bench
"$py" -m eval.v6_gate
mkdir -p .runtime/v6
for flag in 0 1; do
  BGE=$flag .runtime/v5/tools/bin/locust -f ops/v6_load.py --headless \
    --host http://127.0.0.1:8230 -u 3 -r 3 -t 60s --csv ".runtime/v6/run$flag"
done
"$py" - <<'PY'
import csv
failed=[]
for flag in (0,1):
    with open(f'.runtime/v6/run{flag}_stats.csv') as stream:
        row=next(r for r in csv.DictReader(stream) if r['Name']=='Aggregated')
    print(flag,row)
    if int(row['Failure Count']) or float(row['Requests/s'])<4.9 or float(row['99%'])>=100:
        failed.append(flag)
if failed:raise SystemExit(f'Latency or throughput target missed for modes {failed}')
PY
