"""Checkpoint real, label-blind V8 invocations under the ignored local runtime."""
import argparse
import hashlib
import json
from pathlib import Path
from eval.v8.baseline import cases, manifest, ROOT
from agent.graph8 import run

SOURCES = ["agent/graph8.py","agent/tools8.py","config/v8.json","agent/visual7.py","visual/vision.py","visual/schedule8.py"]


def fingerprint():
    key = hashlib.sha256(json.dumps(manifest(),sort_keys=True).encode())
    for filename in SOURCES:
        key.update(Path(filename).read_bytes())
    return key.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=["all","text","automatic","regression"],default="all")
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    if json.loads((ROOT/"baseline.json").read_text())["manifest"] != manifest():
        raise ValueError("The recorded reference inputs changed")
    identity = fingerprint()
    out = ROOT/"predictions"
    out.mkdir(exist_ok=True)
    visual, regression = cases()
    # Counterbalance order within pairs. No reference labels are supplied to run().
    queue = [(row,arm) for i,row in enumerate(visual)
             for arm in (["text","automatic"] if i%2==0 else ["automatic","text"])]
    queue.extend((row,"regression") for row in regression)
    for row,arm in queue:
        if args.arm not in ("all",arm):
            continue
        path = out/f"{row['id']}-{arm}.json"
        if not args.fresh and path.exists() and json.loads(path.read_text())["fingerprint"]==identity:
            continue
        r = run(row["question"],row["policy"],text_only=arm=="text")
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(id=row["id"],arm=arm,fingerprint=identity,result=r)))
        temp.replace(path)
        print(path.stem,r["route"],r["status"],r["ms"],r.get("visual",{}).get("image_tokens"),flush=True)


if __name__=="__main__":
    main()
