"""Aggregate private V8.1 replay files without publishing cases or individual labels."""
from collections import Counter
from math import log2
import json
import numpy as np
from eval.v81.common import CONFIG, DOC, ROOT, digest, read, write, manifest, split, runtime_id
from eval.v81.review import labels, prediction, contexts
from eval.v81.gates import gate, get_score

NAMES=("context_precision","context_recall","faithfulness","answer_relevancy","answer_correctness")


def ranking(ids,grades):
    """Each relevant passage earns credit only once, even after a retry."""
    relevant={i:g for i,g in grades.items() if g>0}
    if not relevant or not ids:
        return {}
    ids=list(dict.fromkeys(ids))[:10]
    hits=[i for i,key in enumerate(ids,1) if key in relevant]
    def dcg(values):
        return sum((2**v-1)/log2(i+2) for i,v in enumerate(values))
    ideal=dcg(sorted(relevant.values(),reverse=True)[:10])
    return dict(ndcg10=dcg([relevant.get(i,0) for i in ids])/ideal,
                mrr10=1/hits[0] if hits else 0,
                recall3=sum(i<=3 for i in hits)/len(relevant),recall10=len(hits)/len(relevant))


def interval(values,families):
    if not values:
        return None
    x=np.asarray(values,dtype=float)
    if not np.isfinite(x).all() or len(families)!=len(x):
        raise ValueError("Invalid sample")
    # Draw complete families with replacement as a sensitivity analysis.
    _,idx=np.unique(families,return_inverse=True)
    def limits(sums,counts):
        if len(sums)<2:
            return None
        rng=np.random.default_rng(CONFIG["seed"])
        samples=[]
        for start in range(0,CONFIG["bootstrap"],500):
            indices=rng.integers(len(sums),size=(min(500,CONFIG["bootstrap"]-start),len(sums)))
            samples.extend(sums[indices].sum(axis=1)/counts[indices].sum(axis=1))
        return np.quantile(samples,[.025,.975]).tolist()
    return dict(n=len(x),mean=float(x.mean()),ci=limits(x,np.ones(len(x))),
                family_ci=limits(np.bincount(idx,weights=x),np.bincount(idx)))


def decision(stat,target,approved):
    if not approved or not stat or not stat["ci"]:
        return "pending"
    return "pass" if stat["ci"][0]>target else "fail"


def valid_citation(policy,u,db):
    from retrieval.contract import checked
    key=u["id"]
    page=u["page"]
    if u["policy"]!=policy or u["pdf"]!=f"/api/pdf/{policy}#page={page}":
        return False
    if ":page:" not in key:
        source=checked(policy).get(key)
        return bool(source and source["text"]==u["text"] and source["page"]==page)
    source=db.execute("SELECT body FROM regions WHERE policy=? AND id=? AND page=?",
                      (policy,key,page)).fetchone()
    if not source:
        return False
    if u.get("row") is not None:
        source=db.execute("SELECT value FROM cells WHERE grid=? AND r=? AND c=?",
                          (key,u["row"],u["col"])).fetchone()
    return bool(source and source[0]==u["text"])


def exclusion(case,label,status):
    """Score all required mentions, counting extra claims separately."""
    if not label:
        return {"review":"missing"}
    required,mentioned=label["applicable"],label["mentioned"]
    for ids in (required,mentioned):
        if (not isinstance(ids,list) or any(not isinstance(i,str) or
            not i.startswith(case["policy"]+":") for i in ids) or len(ids)!=len(set(ids))):
            raise ValueError("Exclusions must be unique IDs in the selected edition")
    missing=sorted(set(required)-set(mentioned))
    return dict(review="applicable" if required else "empty",missing=missing,
                extra=sorted(set(mentioned)-set(required)),complete=status=="answer" and not missing)


def diagnostic(c,r,db,review,state):
    refs=c["gold_evidence"]
    answered=r["status"]=="answer"
    data=r.get("contexts",[])
    expected="answer" if c["answerable"] else c["expected_behaviour"]
    values=dict(answer_rate=int(answered),abstention=int(r["status"]=="abstain"),
                expected_action=int(r["status"]==expected))
    row=dict(id=c["id"],family=c["family"],type=c["type"],status=r["status"],
             route=r.get("route","error"),ms=r["ms"],values=values)
    if c["coverage"]:
        ex=exclusion(c,review.get(c["id"]),r["status"])
        row["exclusions"]=ex
        if ex["review"]!="missing":
            from retrieval.contract import checked
            for field in ("applicable","mentioned"):
                for key in review[c["id"]][field]:
                    if key not in checked(c["policy"]) and not db.execute(
                        "SELECT 1 FROM regions WHERE policy=? AND id=?",(c["policy"],key)).fetchone():
                        raise ValueError("Unknown reviewed exclusion ID")
        if ex["review"]=="applicable":
            values["exclusion_all"]=int(ex["complete"])
            if answered:
                values["exclusion_recall"]=int(ex["complete"])
    if not refs:
        values[expected+"_accuracy"]=values["expected_action"]
        return row
    values["false_abstention"]=int(r["status"]=="abstain")
    if c["type"]!="visual":
        values.update(ranking([u["id"] for u in r.get("candidates",[])],
                              {g["id"]:g["grade"] for g in refs}))
    def position(u):
        return u["id"],u["page"],u.get("row"),u.get("col")
    expected_refs={position(g) for g in refs}
    actual_refs={position(u) for u in data}
    values["all_sources"]=int(answered and expected_refs<=actual_refs)
    if c["type"]=="visual":
        values["page_recall5"]=int(refs[0]["page"] in r.get("pages",[])[:5])
        if c["topic"]=="table":
            cell=r.get("cell") or {}
            key=c["reference_answer"]
            values["exact_cell"]=int(answered and bool(cell) and position(cell) in expected_refs
                                     and key==cell["body"] and key in r["answer"])
    if answered:
        values["verified_links"]=int(bool(data) and all(valid_citation(c["policy"],u,db) for u in data))
        values["citation_precision"]=len(expected_refs & actual_refs)/len(actual_refs) if actual_refs else 0
        if state["approved"]:
            item=dict(id=c["id"],question=c["question"],response=r["answer"],
                      retrieved_contexts=contexts(r),reference=c["reference_answer"])
            values.update(get_score(state["model"],"score",item))
    return row


def rollup(rows):
    fields=sorted(set(NAMES).union({"exclusion_recall","exclusion_all"},*(r["values"] for r in rows)))
    results={}
    for key in fields:
        sample=[r for r in rows if key in r["values"]]
        results[key]=interval([r["values"][key] for r in sample],[r["family"] for r in sample])
    return dict(n=len(rows),counts=dict(Counter(r["status"] for r in rows)),metrics=results,
                p50_ms=float(np.median([r["ms"] for r in rows])),
                p99_ms=float(np.quantile([r["ms"] for r in rows],.99)))


def main():
    from visual.store import connect
    state=gate()
    review=labels("exclusions",["applicable","mentioned"])
    cases=split("evaluation")
    with connect() as db:
        rows=[diagnostic(c,prediction(c),db,review,state) for c in cases]
    groups={k:rollup([r for r in rows if r["type"]==k]) for k in CONFIG["splits"]["evaluation"]}
    all_rows=rollup(rows)
    metrics=all_rows["metrics"]
    eligible=sum(c["answerable"] and r["status"]=="answer" for c,r in zip(cases,rows))
    complete=bool(eligible and all(metrics[k] and metrics[k]["n"]==eligible for k in NAMES))
    decisions={k:decision(metrics[k],v,state["approved"] and complete) for k,v in CONFIG["minimum"].items()}
    coverage=[r for r in rows if "exclusions" in r]
    audit=dict(total=len(coverage),states=dict(Counter(r["exclusions"]["review"] for r in coverage)),
               outcomes=dict(Counter(r["status"] for r in coverage)),
               missed=sum(len(r["exclusions"].get("missing",[])) for r in coverage),
               extra=sum(len(r["exclusions"].get("extra",[])) for r in coverage))
    # Keep missing sets out of the denominator, including confirmed-empty ones.
    for key in ("exclusion_recall","exclusion_all"):
        sample=[r for r in coverage if key in r["values"]]
        audit[key]=dict(numerator=sum(r["values"][key] for r in sample),denominator=len(sample))
    if not review:
        audit["missed"]=audit["extra"]=None
    failures=[]
    for r in rows:
        v=r["values"]
        reason=None
        if not v["expected_action"]:
            reason="unexpected_"+r["status"]
        elif v.get("verified_links")==0:
            reason="unverified_link"
        elif v.get("all_sources")==0:
            reason="draft_source_mismatch"
        elif v.get("exact_cell")==0:
            reason="cell_value_mismatch"
        elif v.get("exclusion_recall")==0:
            reason="missing_exclusion"
        if reason:
            failures.append(dict(id=r["id"],group=r["type"],reason=reason))
    write(ROOT/"failures.jsonl",failures,True)
    m=manifest()
    summary=dict(snapshot=CONFIG["snapshot"],run=runtime_id(),release=digest(m),
        overall=all_rows,groups=groups,coverage=audit,targets=decisions,eligible=eligible,
        failures=dict(Counter(r["reason"] for r in failures)),
        judge={k:state[k] for k in ("approved","predictions","human","audit","agreement")},
        sample=dict(audit=len(m["audit"]),comparison=len(m["comparison"]),legacy=m["legacy"],
                    editions=len({c["policy"] for c in cases}),families=len({c["family"] for c in cases}),
                    insurers=dict(Counter(c["insurer"] for c in cases)),rejections=m["rejected"]),
        missing_rankings=sum(c["answerable"] and c["type"]!="visual" and "ndcg10" not in r["values"]
                             for c,r in zip(cases,rows)))
    json.dumps(summary,allow_nan=False)
    write(ROOT/"diagnostics.jsonl",rows,True)
    write(ROOT/"validation.json",state)
    write(DOC/"summary.json",summary)
    print("Targets",decisions,"judge",summary["judge"],"outcomes",all_rows["counts"])


if __name__=="__main__":
    main()
