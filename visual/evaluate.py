"""Run fixed, edition-scoped visual queries and score them only after prediction."""
import argparse
import csv
import json
import time
from pathlib import Path

from .store import SNAP,POLICIES,connect,source,clean,ROOT,digest,image_path
from .index import encoder,rank
from .search import evidence

QUESTIONS=Path("eval/v7/questions.csv")
OUT=Path("docs/v7")

def read_cases(db,filename=QUESTIONS):
    with filename.open() as handle:
        cases=list(csv.DictReader(handle))
    if len(cases)!=40 or len({r["id"] for r in cases})!=40 or len({r["question"] for r in cases})!=40:
        raise ValueError("Need 40 unique question IDs and questions")
    for c in cases:
        key=c["policy"]+":page:"+c["page"]+":"+c["region"]
        rec=db.execute("SELECT policy,page FROM regions WHERE id=?",(key,)).fetchone()
        if not rec or rec[0]!=c["policy"] or str(rec[1])!=c["page"]:
            raise ValueError("Missing page or region "+c["id"])
        if c["evidence"]=="table" and not (c["row"] and c["col"] and c["value"]):
            raise ValueError("Missing reference cell "+c["id"])
        if c["evidence"]=="table":
            cell=db.execute("SELECT value FROM cells WHERE grid=? AND r=? AND c=?",
                            (key,int(c["row"]),int(c["col"]))).fetchone()
            if filename==QUESTIONS and (not cell or clean(cell[0])!=clean(c["value"])):
                raise ValueError("Reference needs source review "+c["id"])
    return cases

def measure(c,pred):
    hit=int(c["page"]) in pred["pages"]
    cell=None
    if c["evidence"]=="table":
        expected=f"{c['policy']}:page:{c['page']}:{c['region']}"
        cell=bool(hit and pred.get("region")==expected and pred.get("row")==int(c["row"])
             and pred.get("col")==int(c["col"]) and clean(pred.get("value")).casefold()==clean(c["value"]).casefold())
    return dict(id=c["id"],type=c["evidence"],hit=hit,correct_cell=cell,**{k:v for k,v in pred.items() if k!="value"})

def predict(db,model,p,query,backend):
    t=time.perf_counter()
    pages=rank(db,model,p,query,backend)
    latency=time.perf_counter()-t
    hit=evidence(db,p,query,pages)
    result=dict(pages=[n for n,_ in pages],seconds=round(latency,4))
    if hit:
        result.update(region=hit["id"],row=hit.get("row"),col=hit.get("col"),value=hit["body"])
    return result

def report(results,backend,question_hash,dest):
    if len(results)!=40:
        raise ValueError("No aggregate score for incomplete predictions")
    cells=[r for r in results if r["correct_cell"] is not None]
    summary=dict(snapshot=SNAP,model="vidore/colpali-v1.3-merged",backend=backend,
                 label_status="Draft, pending independent human verification",question_sha256=question_hash,
                 questions=len(results),table_questions=len(cells),page_hits=sum(r["hit"] for r in results),
                 correct_cells=sum(r["correct_cell"] for r in cells))
    summary.update(recall_at_5=summary["page_hits"]/len(results),
                   cell_accuracy=summary["correct_cells"]/len(cells) if cells else None)
    summary["by_type"]={}
    for typ in sorted(set(r["type"] for r in results)):
        group=[r for r in results if r["type"]==typ]
        summary["by_type"][typ]=dict(count=len(group),hits=sum(r["hit"] for r in group))
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(summary=summary,predictions=results),indent=2)+"\n")
    tmp.replace(dest)
    print(json.dumps(summary,indent=2))

def run(backend,questions):
    # Preserve the measured development results when scoring another reference set.
    dest = OUT/"results.json" if questions==QUESTIONS and backend=="metal" else ROOT/f"results-{backend}-{digest(questions)[:12]}.json"
    with connect() as db:
        cases=read_cases(db,questions)
        for p in sorted({c["policy"] for c in cases}):
            source(p)
            for n,sha in db.execute("SELECT page,image_sha FROM pages WHERE policy=?",(p,)):
                if digest(image_path(p,n))!=sha:
                    raise ValueError("Page image hash mismatch")
        model=encoder(backend,query_only=True)
        results=[]
        for case in cases:
            prediction=predict(db,model,case["policy"],case["question"],backend)
            results.append(measure(case,prediction))
            print(case["id"],prediction["pages"],flush=True)
        report(results,backend,digest(questions),dest)
        print("Saved",dest)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--backend",choices=["metal","torch"],default="metal")
    parser.add_argument("--questions",type=Path,default=QUESTIONS)
    a=parser.parse_args()
    run(a.backend,a.questions)
