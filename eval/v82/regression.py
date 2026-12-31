"""Paired checks on the existing 30 draft cases. Do not rewrite any V8.1 artifacts."""
from statistics import mean
from unittest.mock import patch
import time
import os

from agent import graph8,visual7,observe82 as obs,monitor82 as monitor
from eval.v8.baseline import ROOT as V8,cases,manifest
from eval.v8.report import regression
from eval.v81 import common
from eval.v81.worker import WarmWorker


def compare():
    common.manifest()
    base=common.read(V8/"baseline.json")
    if base["manifest"]!=manifest():
        raise ValueError("Baseline changed")
    previous=common.read(common.ROOT/"runs"/common.runtime_id()/"regression.json")
    by_id={b["id"]:b for b in base["rows"]}
    rows=[]
    worker=WarmWorker()
    with patch.object(visual7,"worker",worker):
        obs.install_tools()
        try:
            for index,c in enumerate(cases()[1]):
                times={}
                pairs=[]
                for enabled in ([False,True] if index%2==0 else [True,False]):
                    start=time.perf_counter()
                    trace=obs.Trace("/ask") if enabled else None
                    token=obs.CURRENT.set(trace)
                    try:
                        r=graph8.run(c["question"],c["policy"])
                        if trace:
                            trace.row["traffic"]="regression"
                            monitor.submit(trace.complete())
                    finally:
                        obs.CURRENT.reset(token)
                    times["on" if enabled else "off"]=(time.perf_counter()-start)*1000
                    pairs.append(common.digest([r["message"],r["status"],r["route"],
                                               [x["id"] for x in r["primary"]],r["ranking"]]))
                row=regression(c,r,by_id[c["id"]])
                rows.append(dict(row,parity=pairs[0]==pairs[1],**times))
                print(row["id"],row["first_failure"],rows[-1]["parity"],flush=True)
        finally:
            worker.close()
    monitor.work.join()
    def summary(items,key):
        ndcg=[x["ndcg10"] for x in items if x["ndcg10"] is not None]
        return dict(ndcg10=mean(ndcg) if ndcg else None,ranked=len(ndcg),
                    p99_ms=monitor.percentile([r[key] for r in items],.99))
    report=dict(count=len(rows),paired_equal=sum(x["parity"] for x in rows),
        failed={r["id"]:r["first_failure"] for r in rows if r["first_failure"]},
        prior=summary(previous,"ms"),off=summary(rows,"off"),on=summary(rows,"on"),
        scope="Draft workflow comparison, alternating first arm, shared model caches, no HTTP")
    common.write(obs.ROOT/"regression.json",report)
    print(report)
    if report["paired_equal"]!=30 or len(rows)!=30:
        raise SystemExit("Investigate changed output")

if __name__=="__main__":
    os.environ["POLICY_OBS_DB"]=str(obs.ROOT/"regression.sqlite")
    compare()
