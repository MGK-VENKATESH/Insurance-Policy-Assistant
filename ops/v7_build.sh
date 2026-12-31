#!/bin/bash
# Run from this development tree only. Keep the V6 Python environment unchanged.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
py=.venv/bin/python
dir=.runtime/v7
vpy="$dir/venv/bin/python"
mkdir -p "$dir"
backend=$(printenv POLICY_VISUAL_BACKEND || echo metal)
case "$backend" in metal|torch) ;; *) echo "Use metal or torch"; exit 2 ;; esac
export HF_HOME="$PWD/$dir/cache" TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH
case "${1:-}" in
  setup)
    if [[ ! -x "$vpy" ]]; then "$py" -m venv "$dir/venv"; fi
    "$vpy" -m pip install -r requirements-v7.txt
    "$vpy" -m pip check
    "$vpy" ops/v7_models.py
    if [[ "$backend" == metal ]]; then "$vpy" -m visual.metal; fi
    exit ;;
  audit) exec "$py" -m visual.audit --verify --backend "$backend" ;;
  status) exec "$py" -m visual.audit --backend "$backend" ;;
  pause) touch "$dir/pause"; echo 'Pause requested at the next page or edition boundary.'; exit ;;
  pilot|all|expand|vectors|evaluate) ;;
  *) echo 'Usage: bash ops/v7_build.sh setup|pilot|expand|vectors|all|pause|status|audit|evaluate'; exit 2 ;;
esac
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
"$vpy" -m pip check
if [[ "$1" == evaluate ]]; then
    shift
    exec "$vpy" -u -m visual.evaluate --backend "$backend" "$@"
fi
# A crashed process leaves no stale lock. Keep the lock descriptor across exec.
if [[ -z "$(printenv POLICY_V7_CHILD || true)" ]]; then
    exec "$py" - "$1" <<'PY'
import fcntl,os,sys
from pathlib import Path
base=Path(".runtime/v7")
f=(base/"build.lock").open("a")
try:
    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:
    sys.exit("A visual build is already running in this folder.")
os.set_inheritable(f.fileno(), True)
(base/"pause").unlink(missing_ok=True)
os.environ["POLICY_V7_CHILD"]="1"
os.execvp("bash",["bash","ops/v7_build.sh",sys.argv[1]])
PY
fi
echo "Visual build $1 · $backend · PID $$"
if [[ "$1" != expand && "$1" != vectors ]]; then
    "$py" -u -m visual.build --all
    "$py" -u -m visual.enrich
fi
# Docling and the encoder must not compete for memory on an 8 GB Mac.
failed=0
if [[ "$1" == pilot ]]; then
    "$vpy" -u -m visual.layout
    "$py" -u -m visual.recover
    "$vpy" -u -m visual.index --backend "$backend"
    "$vpy" -u -m visual.evaluate --backend "$backend"
else
    if [[ "$1" != vectors ]]; then
        "$vpy" -u -m visual.layout --all || failed=1
        if [[ -f "$dir/pause" ]]; then echo 'Paused at an edition boundary.'; exit 0; fi
        "$py" -u -m visual.recover
    fi
    "$vpy" -u -m visual.index --all --backend "$backend" || failed=1
    if [[ -f "$dir/pause" ]]; then echo 'Paused at a page boundary.'; exit 0; fi
    "$py" -m visual.audit --verify --backend "$backend" > "$dir/audit-full.tmp"
    mv "$dir/audit-full.tmp" "$dir/audit-full.json"
    cat "$dir/audit-full.json"
    "$py" - <<'PY'
import json
r=json.load(open(".runtime/v7/audit-full.json"))
counts=r["totals"]
if any(counts.get(k)!=r["expected_pages"] for k in ("page_images","docling_pages","indexed_pages")) or counts["out_of_bounds_cells"] or counts["cell_text_mismatches"]:
    raise SystemExit("Incomplete coverage or rejected cells. Check audit-full.json and the build log.")
PY
    if [[ "$1" == all ]]; then "$vpy" -u -m visual.evaluate --backend "$backend"; fi
fi
exit "$failed"
