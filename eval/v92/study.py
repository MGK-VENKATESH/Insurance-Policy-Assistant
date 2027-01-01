"""Private paired diagnostics, source audit and independent review inputs."""
from collections import Counter
from random import Random
from pathlib import Path
from eval.v81 import common,review
from eval.v81.report import diagnostic
from eval.v8 import report,baseline,calibrate
from eval.v92.replay import DOC,ROOT,SETTINGS,revision
from agent import graph9,automatic8
from visual.store import connect,ROOT as INDEX


def saved(c,version="v92"):
    run=revision() if version=="v92" else common.read("docs/v9.1/development.json")["run"]
    row=common.read(Path(".runtime")/version/"runs"/run/(c["id"]+".json"))
    if row["case"]!=common.digest(c) or row["result"]["snapshot"]!=graph9.t.live.snap:
        raise ValueError("Changed source or question")
    return row["result"]


def values(c,r,db):
    v=r.get("visual",{})
    row=dict(status=r["status"],route=r["route"],ms=r["ms"],answer=r["message"],
             contexts=r["primary"],pages=v.get("pages",[]),cell=v.get("citation"),
             candidates=[dict(id=i) for i in r["ranking"]])
    return diagnostic(c,row,db,{},dict(approved=False))["values"]


def changes():
    wins,losses,errors=Counter(),Counter(),Counter()
    rows=[]
    with connect() as db:
        for c in common.split("evaluation"):
            prev,now=saved(c,"v91"),saved(c)
            before,after=values(c,prev,db),values(c,now,db)
            for metric in ("all_sources","expected_action","exact_cell","page_recall5"):
                if after.get(metric,0)>before.get(metric,0):
                    wins[metric]+=1
                if after.get(metric,0)<before.get(metric,0):
                    losses[metric]+=1
            if not c["answerable"] and prev["status"]!="answer" and now["status"]=="answer":
                raise ValueError("New answer on a negative case")
            failure=None
            if after.get("exact_cell")==0:
                hit=now.get("visual",{}).get("citation") or {}
                ref=c["gold_evidence"][0]
                failure=("no region" if not hit else "wrong page" if hit["page"]!=ref["page"]
                    else "different grid" if hit["id"]!=ref["id"] else "row" if hit.get("row")!=ref["row"]
                    else "column" if hit.get("col")!=ref["col"] else "value or abstention")
                if not hit:
                    # Inspect the original grid to distinguish an unspecified tier from a retrieval miss.
                    grid=db.execute("SELECT original FROM grids WHERE id=?",(ref["id"],)).fetchone()
                    if grid:
                        import json
                        raw=json.loads(grid[0])
                        if len(raw)>1 and any(not cell for cell in raw[0]) and not raw[1][0]:
                            failure="multi-level header, verify subcolumn"
                        else:
                            failure="unresolved row or repeated heading"
                errors[failure]+=1
            rows.append(dict(id=c["id"],previous=before,current=after,failure=failure,
                        before=prev["status"],after=now["status"],reason=now["correction"]["stop"]))
    common.write(ROOT/"changes.jsonl",rows,lines=True)
    delta=dict(run=revision(),n=len(rows),wins=wins,losses=losses,cell_misses=errors)
    for key in ("probes","regression"):
        def failed(doc):
            d=common.read(Path(doc)/(key+".json"))
            return set(d["failed"] if key=="probes" else d["current"]["failures"])
        a,b=failed("docs/v9.1"),failed(DOC)
        delta[key]=dict(wins=sorted(a-b),losses=sorted(b-a),remaining=sorted(a&b))
    common.write(DOC/"changes.json",delta)


def controls():
    routes=[]
    for label,questions in calibrate.ROUTES.items():
        for i,q in enumerate(questions):
            p="" if label=="aggregate" or label=="clarify" and i>=2 else calibrate.ROOM
            t=graph9.t
            req=t.Request(policy=p,question=q) if p else None
            result=graph9.route(dict(q=q,request=req,visual=False,text_only=False,settings=SETTINGS,
                scope=t.Access(allowed=frozenset([calibrate.ROOM]))))
            routes.append(dict(expected=label,observed=result["route"],question=q))
    grades=[dict(c,observed=graph9.old.decision(c["score"])) for c in calibrate.examples()]
    if len(routes)!=40 or len(grades)!=40 or len({r["question"] for r in routes+grades})!=80:
        raise ValueError("Calibration set changed")
    common.write(DOC/"controls.json",dict(run=revision(),routing=calibrate.matrix(routes),
        grader=calibrate.matrix(grades),thresholds=[graph9.old.LOW,graph9.old.HIGH]))


def visual():
    graph9.install()
    rows=[]
    for c in baseline.cases()[0]:
        r=automatic8.execute(c["question"],c["policy"],[c["policy"]],text_only=True,settings=SETTINGS)
        rows.append(dict(id=c["id"],type=report.TYPES[c["evidence"]],
            text=report.arm_result(c,r),automatic=report.arm_result(c,saved(c))))
    common.write(ROOT/"visual.jsonl",rows,lines=True)
    groups={k:report.paired([r for r in rows if r["type"]==k]) for k in sorted({r["type"] for r in rows})}
    groups["Overall"]=report.paired(rows)
    storage={p.name:sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir()
             else p.stat().st_size for p in (INDEX/"images",INDEX/"colpali-v13-metal",INDEX/"visual.sqlite")}
    common.write(DOC/"visual.json",dict(run=revision(),pairs=groups,storage_bytes=storage,
        totals={arm:report.summary(arm,rows) for arm in ("text","automatic")},charts=None))


def visual_candidates():
    # Identify page locations for later review. A figure can be a logo, photograph or chart.
    from visual.search import check_image
    seen={(x["policy"],int(x["page"])) for x in baseline.cases()[0]}
    seen.update((x["policy"],g["page"]) for x in common.split("evaluation")
                if x["type"]=="visual" for g in x["gold_evidence"])
    rows=[]
    with connect() as db:
        for kind in ("figure","scan","waiting_period_table","benefit_table","unresolved_table"):
            selected=set()
            for p,page,uid in db.execute("SELECT policy,page,id FROM regions WHERE kind=? ORDER BY policy,page,id",(kind,)):
                if (p,page) in seen or p in selected:
                    continue
                check_image(db,p,page)
                selected.add(p)
                seen.add((p,page))
                rows.append(dict(policy=p,page=page,region=uid,parser_type=kind,
                                 confirmed_type=None,question=None,answer=None))
                if len(selected)==8:
                    break
    common.write(ROOT/"visual-candidates.jsonl",rows,lines=True)
    common.write(DOC/"candidates.json",dict(run=revision(),proposed=Counter(i["parser_type"] for i in rows),
        verified=0,scored=0))


def packets():
    """Produce fresh review material without loading any submissions or protected cases."""
    run=revision()
    folder=ROOT/"review-inputs"/run
    audit=set(common.manifest()["audit"])
    if len(audit)!=33 or len(common.split("judge"))!=50:
        raise ValueError("Review splits changed")
    forms={"audit":[],"claims":[],"metrics":[],"judge":[]}
    for c in common.split("evaluation"):
        r=saved(c)
        if c["id"] in audit:
            forms["audit"].append(dict(**c,approved=None,notes=""))
        if r["status"]!="answer":
            continue
        context=review.contexts(dict(contexts=r["primary"]))
        context.extend(x["text"] for x in r["related"]["exclusion"] if x["text"] in r["message"])
        item=dict(id=c["id"],question=c["question"],response=r["message"],retrieved_contexts=context)
        forms["claims"].append(dict(**item,sources=r["sentence_citations"],coverage=r["coverage"],
            applicable=None,verified_mentions=None,supported=None,notes=""))
        if c["answerable"]:
            forms["metrics"].append(dict(**item,reference=c["reference_answer"]))
    # Preserve the same independent calibration stimuli. Never import any past grades.
    for item in review.calibration():
        forms["judge"].append(dict(id=item["id"],question=item["question"],response=item["response"],
                            retrieved_contexts=item["retrieved_contexts"],faithful=None,notes=""))
    Random(common.CONFIG["seed"]+1).shuffle(forms["judge"])
    for name,items in forms.items():
        path=folder/(name+".jsonl")
        if path.exists() and common.records(path)!=items:
            raise ValueError("Existing packet differs")
        if not path.exists():
            common.write(path,items,lines=True)
    common.write(DOC/"review.json",dict(run=run,counts={k:len(v) for k,v in forms.items()},
        digests={k:common.digest(v) for k,v in forms.items()},labels_imported=0,approved=False))


if __name__=="__main__":
    controls()
    changes()
    packets()
    visual_candidates()
    visual()
