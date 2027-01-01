"""Run only the open development sets. Cache predictions privately by input and source digest."""
import inspect
from collections import Counter
from pathlib import Path
from statistics import mean

from agent import graph9, automatic8, verify9
from eval.v8 import baseline, report
from eval.v81 import common
from eval.v81.report import diagnostic, ranking
from eval.v9.development import stats, summarize, worker, run_id
from visual.store import connect

ROOT=Path(".runtime/v92")
DOC=Path("docs/v9.2")
SETTINGS=dict(generator="quotes",_corrective=True,_v91=True,_v92=True)


def revision():
    return common.digest([run_id(),common.sha("config/v92.json"),common.sha("agent/evidence92.py"),inspect.getsource(execute),SETTINGS])


def execute(case,run):
    path=ROOT/"runs"/run/(case["id"]+".json")
    if path.is_file():
        stored=common.read(path)
        if stored["case"]!=common.digest(case):
            raise ValueError("Mismatched case")
        return stored["result"]
    p=case["policy"]
    result=automatic8.execute(case["question"],p,[p],settings=SETTINGS)
    if "rank_rounds" not in result:
        raise RuntimeError("Inactive V9.2 graph")
    common.write(path,dict(case=common.digest(case),result=result))
    print(case["id"],result["status"],flush=True)
    return result


def audit(c,r,counts):
    records=r["sentence_citations"]
    if r["status"]=="answer":
        counts["answers"]+=1
        counts["cited_answers"]+=bool(records)
    if c["coverage"] and r["rank_rounds"] and not r["coverage"]:
        raise ValueError("Coverage case entered retrieval without a restriction search")
    if r["coverage"] and r["rank_rounds"]:
        counts["coverage"]+=1
        counts["searched"]+=bool(r["checks"]) and all(x["searched"] for x in r["checks"])
        if r["status"]=="answer":
            counts["coverage_answers_pending_labels"]+=1
    refs=r["primary"]+r["related"]["exclusion"]
    scope=graph9.t.Access(allowed=frozenset([c["policy"]]))
    for item in records:
        counts["records"]+=1
        if (item["text"]==r["message"][item["start"]:item["end"]] and
            any(all(ref.get(k)==item.get(k) for k in ("id","policy","page","pdf","row","col"))
                and verify9.valid(ref,scope) for ref in refs)):
            counts["located"]+=1


def main():
    graph9.install()
    run=revision()
    frozen=common.read(baseline.ROOT/"baseline.json")
    if frozen["manifest"]!=baseline.manifest():
        raise ValueError("Baseline inputs changed")
    by_id={r["id"]:r for r in frozen["rows"]}
    visual,reg=baseline.cases()
    cases=common.split("evaluation")
    if (len(reg),len(visual),len(cases))!=(30,40,220):
        raise ValueError("Unexpected set size")
    rows=[]
    counts=Counter()
    ranks=[]
    with worker():
        results=[report.regression(c,execute(c,run),by_id[c["id"]]) for c in reg]
        common.write(DOC/"regression.json",dict(run=run,current=stats(results),
                     previous=common.read("docs/v9.1/regression.json")["current"]))
        vs=[report.arm_result(c,execute(c,run)) for c in visual]
        cells=[r for r in vs if r["cell_hit"] is not None]
        for c in cases:
            r=execute(c,run)
            audit(c,r,counts)
            v=r.get("visual",{})
            data=dict(status=r["status"],route=r["route"],ms=r["ms"],answer=r["message"],
                      contexts=r["primary"],pages=v.get("pages",[]),cell=v.get("citation"),
                      candidates=[dict(id=i) for i in r["ranking"]])
            with connect() as db:
                rows.append(diagnostic(c,data,db,{},dict(approved=False)))
            gold={g["id"]:g["grade"] for g in c["gold_evidence"]}
            if c["type"] in ("exact","fact") and any(x>0 for x in gold.values()):
                ranks.append({k:ranking(r[k],gold).get("ndcg10",0)
                              for k in ("first_ranking","final_ranking","ranking")})
                if not r["final_ranking"] and r["ranking"]:
                    counts["retained_text"]+=1
                    if r["status"]=="answer":
                        raise ValueError("Empty final search promoted to answer")
    if len(ranks)!=90:
        raise ValueError("Unexpected fixed denominator")
    summary=dict(run=run,open=summarize(rows),audit=dict(counts),fixed_n=len(ranks),
        ndcg10={k:mean(r[k] for r in ranks) for k in ranks[0]},
        visual=dict(n=len(vs),page_hits=sum(r["page_hit"] for r in vs),correct=sum(r["correct"] for r in vs),
                    tables=len(cells),cell_hits=sum(r["cell_hit"] for r in cells)),
        faithfulness=None,exclusion_recall=None,claim_support=None)
    common.write(DOC/"development.json",summary)
    print(summary)
    if counts["records"]!=counts["located"] or counts["answers"]!=counts["cited_answers"]:
        raise ValueError("Citation audit failed")


if __name__=="__main__":
    main()
