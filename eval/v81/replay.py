"""Replay only an edition and a question through the V8 Automatic adapter, in quotes mode."""
import argparse
from collections import Counter
import time
from eval.v81.common import ROOT,CONFIG,read,write,split,runtime_id,digest
from agent.automatic8 import execute
from retrieval.contract import checked


def capture(policy,question):
    start=time.perf_counter()
    result=execute(question,policy,[policy],settings={"generator":CONFIG["generator"]})
    v=result.get("visual",{})
    primary=result["primary"]
    # Preserve both the actual ordered input and the returned candidate ranking.
    candidates=checked(policy) if result["ranking"] else {}
    raw=[dict(id=i,text=candidates[i]["text"],page=candidates[i]["page"]) for i in result["ranking"]]
    return dict(route=result["route"],status=result["status"],answer=result["message"],
        tools=result["tools"],history=result["history"],checks=result["checks"],contexts=primary,
        candidates=raw,pages=v.get("pages",[]),reader=v.get("reader"),cell=v.get("citation"),
        image_tokens=v.get("image_tokens"),ms=round((time.perf_counter()-start)*1000,2))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--split",choices=["evaluation","judge"],default="evaluation")
    parser.add_argument("--retry-errors",action="store_true")
    args=parser.parse_args()
    rows=split(args.split)
    run=runtime_id()
    counts=Counter()
    for n,row in enumerate(rows,1):
        path=ROOT/"runs"/run/args.split/(row["id"]+".json")
        if path.exists():
            data=read(path)
            if data["case_hash"]!=digest(row) or data["run"]!=run:
                raise ValueError("Stale capture")
            if not args.retry_errors or data["status"]!="error":
                counts[data["status"]]+=1
                continue
        start=time.perf_counter()
        try:
            result=capture(row["policy"],row["question"])
        except Exception as exc:
            result=dict(status="error",error=type(exc).__name__,ms=round((time.perf_counter()-start)*1000,2))
        write(path,dict(id=row["id"],run=run,case_hash=digest(row),**result))
        counts[result["status"]]+=1
        print(n,row["id"],result.get("route"),result["status"],result.get("reader"),result["ms"],flush=True)
    print(run,counts)


if __name__=="__main__":
    from eval.v81.worker import WarmWorker
    from agent import visual7
    from unittest.mock import patch
    worker=WarmWorker()
    try:
        # Only change process lifetime within this batch. No mocked inference.
        with patch.object(visual7,"worker",worker):
            main()
    finally:
        worker.close()
