"""Development-only evaluation. No input path, holdout option or review database."""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from statistics import mean
from unittest.mock import patch
from agent import graph9,visual7,automatic8
from eval.v8 import baseline,report
from eval.v81 import common,review
from eval.v81.report import diagnostic
from eval.v81.worker import WarmWorker
from agent.monitor82 import percentile
from visual.store import connect

ROOT=Path(".runtime/v9")
DOC=Path("docs/v9")


def run_id():
    inputs=["agent/graph9.py","agent/recovery9.py","agent/verify9.py",
            "config/v9.json","eval/v9/development.py","config/current.json"]
    return common.digest([common.runtime_id(),{p:common.sha(p) for p in inputs}])


def summarize(rows):
    values=[r["values"] for r in rows]
    out={"n":len(rows),"actions":dict(Counter(r["status"] for r in rows))}
    for name in ("expected_action","all_sources","false_abstention","verified_links",
                 "ndcg10","mrr10","recall10","page_recall5","exact_cell"):
        group=[v[name] for v in values if name in v]
        if group:
            out[name]=dict(n=len(group),mean=round(mean(group),6))
    return out


def stats(rows):
    return dict(n=len(rows),passed=sum(not r["first_failure"] for r in rows),
        failures={r["id"]:r["first_failure"] for r in rows if r["first_failure"]},
        ranked=sum(r["ndcg10"] is not None for r in rows),
        ndcg10=mean(r["ndcg10"] for r in rows if r["ndcg10"] is not None),
        p99_ms=percentile([r["ms"] for r in rows],.99))


@contextmanager
def worker():
    engine=WarmWorker()
    try:
        with patch.object(visual7,"worker",engine):
            yield
    finally:
        engine.close()


def execute(c,run):
    path=ROOT/"runs"/run/(c["id"]+".json")
    if path.is_file():
        data=common.read(path)
        if data["case"]!=common.digest(c):
            raise ValueError("Stale development prediction")
        return data["result"]
    r=automatic8.execute(c["question"],c["policy"],[c["policy"]],
                         settings={"generator":"quotes","_corrective":True})
    if "correction" not in r:
        raise RuntimeError("V9 adapter inactive")
    common.write(path,dict(case=common.digest(c),result=r))
    print(c["id"],r["status"],r["correction"]["stop"],flush=True)
    return r


def main():
    common.manifest()
    graph9.install()
    run=run_id()
    frozen=common.read(baseline.ROOT/"baseline.json")
    if frozen["manifest"]!=baseline.manifest():
        raise ValueError("Baseline inputs changed")
    by_id={r["id"]:r for r in frozen["rows"]}
    visual,reg=baseline.cases()
    old=common.read(ROOT/"baseline.json")
    if old["runtime"]!=common.runtime_id():
        raise ValueError("V8 baseline changed")
    with worker():
        results=[report.regression(c,execute(c,run),by_id[c["id"]]) for c in reg]
        common.write(DOC/"regression.json",dict(run=run,v82=stats(old["rows"]),v9=stats(results)))
        vs=[report.arm_result(c,execute(c,run)) for c in visual]
        cells=[r for r in vs if r["cell_hit"] is not None]
        common.write(DOC/"visual.json",dict(run=run,n=len(vs),page_hits=sum(r["page_hit"] for r in vs),
            correct=sum(r["correct"] for r in vs),tables=len(cells),correct_cells=sum(r["cell_hit"] for r in cells),
            image_tokens=sum(r["tokens"] or 0 for r in vs),reported=sum(r["tokens"] is not None for r in vs),
            p99_ms=percentile([r["ms"] for r in vs],.99)))
        before=[]
        after=[]
        hops=Counter()
        stops=Counter()
        for c in common.split("evaluation"):
            r=execute(c,run)
            hops[r["correction"]["hops"]]+=1
            stops[r["correction"]["stop"]]+=1
            visual_result=r.get("visual",{})
            data=dict(status=r["status"],route=r["route"],ms=r["ms"],answer=r["message"],
                      contexts=r["primary"],pages=visual_result.get("pages",[]),cell=visual_result.get("citation"),
                      candidates=[dict(id=i) for i in r["ranking"]])
            with connect() as db:
                for rows,capture in ((before,review.prediction(c)),(after,data)):
                    rows.append(diagnostic(c,capture,db,{},dict(approved=False)))
    def groups(rows):
        return {key:summarize([r for r in rows if r["type"]==key]) for key in sorted({r["type"] for r in rows})}
    pairs=[(a["id"],a["values"]["expected_action"],b["values"]["expected_action"]) for a,b in zip(before,after,strict=True)]
    summary=dict(run=run,scope="Open 220 only, quote mode, unreviewed, structural diagnostics",
        previous=summarize(before),current=summarize(after),groups=groups(after),previous_groups=groups(before),
        hops=dict(hops),stops=dict(stops),action_wins=sum(y>x for _,x,y in pairs),
        action_losses=sum(x>y for _,x,y in pairs),faithfulness="pending",exclusion_recall="pending")
    common.write(DOC/"development.json",summary)
    print(summary["current"])


if __name__=="__main__":
    main()
