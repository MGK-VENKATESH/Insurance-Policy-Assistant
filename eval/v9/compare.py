"""Compare the identical probe sets and isolate correction on open nonvisual questions."""
from collections import Counter,defaultdict
import json
import sqlite3
from statistics import mean
from agent import automatic8,graph9
from eval.v81 import common
from eval.v81.report import ranking
from eval.v82.probes import cases
from eval.v9.bench import summarize
from eval.v9.development import run_id,ROOT,DOC,percentile


def workload(path,version):
    latest={}
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as db:
        for payload, in db.execute("SELECT payload FROM events WHERE traffic='synthetic' ORDER BY started"):
            row=json.loads(payload)
            if row["version"]==version and row["snapshot"]==graph9.CONFIG["snapshot"]:
                latest[row["probe"]]=row
    if set(latest)!={c["id"] for c in cases()}:
        raise ValueError("Incomplete probe spool")
    groups=defaultdict(list)
    for r in latest.values():
        groups[r["route"]].append(r)
    return dict(overall=summarize(list(latest.values())),routes={k:summarize(v) for k,v in groups.items()})


def stats(rows):
    ranked=[r["ndcg10"] for r in rows if "ndcg10" in r]
    return dict(n=len(rows),expected=sum(r["expected"] for r in rows),
                actions=dict(Counter(r["status"] for r in rows)),ranked=len(ranked),ndcg10=mean(ranked),
                rounds=sum(r["rounds"] for r in rows),p50_ms=percentile([r["ms"] for r in rows],.5),
                p99_ms=percentile([r["ms"] for r in rows],.99))


def main():
    graph9.install()
    run=run_id()
    first=[]
    final=[]
    for case in common.split("evaluation"):
        if case["type"]=="visual":
            continue
        p=case["policy"]
        gold={r["id"]:r["grade"] for r in case["gold_evidence"]}
        expected="answer" if case["answerable"] else case["expected_behaviour"]
        before=automatic8.execute(case["question"],p,[p],single=True,text_only=False,
                                  settings={"generator":"quotes","_corrective":True})
        after=common.read(ROOT/"runs"/run/(case["id"]+".json"))
        if after["case"]!=common.digest(case) or before["correction"]["hops"]>1:
            raise ValueError("Invalid paired control")
        for dest,r in ((first,before),(final,after["result"])):
            dest.append(dict(status=r["status"],expected=r["status"]==expected,ms=r["ms"],
                rounds=r["correction"]["hops"],**ranking(r["ranking"],gold)))
    output=dict(run=run,scope="Open nonvisual cases. Separate runs, descriptive timings only.",
                single=stats(first),corrective=stats(final),
                gains=sum(b["expected"]>a["expected"] for a,b in zip(first,final,strict=True)),
                losses=sum(b["expected"]<a["expected"] for a,b in zip(first,final,strict=True)))
    print(output,flush=True)
    output["v82_probes"]=workload(ROOT.parent/"v82/live.sqlite","8.2.0")
    output["v9_probes"]=workload(ROOT/"live.sqlite","9.0.0")
    common.write(DOC/"comparison.json",output)


if __name__=="__main__":
    main()
