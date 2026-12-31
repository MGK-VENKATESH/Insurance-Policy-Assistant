"""Validate independent decisions. Missing evidence always leaves acceptance pending."""
from eval.v81.common import ROOT, CONFIG, digest, read, sha, runtime_id, manifest
from eval.v81.review import labels, calibration, main as verify_forms


def fingerprint(identity):
    return digest([runtime_id(),identity,CONFIG["ragas"],sha("requirements-v81.lock"),
        sha("eval/v81/metrics.py"),sha("eval/v81/review.py"),sha("eval/v81/gates.py")])


def result_path(fp,mode,item):
    return ROOT/"judgments"/fp/mode/(item["id"]+".json")


def get_score(fp,mode,item):
    path=result_path(fp,mode,item)
    if path.exists():
        r=read(path)
        if r["item"]!=digest(item) or r["model"]!=fp:
            raise ValueError("Stale judge prediction")
        return r["scores"]
    return {}


def agreement(pairs):
    if any(type(x) is not bool for pair in pairs for x in pair):
        raise ValueError("Human and machine labels must be boolean")
    tp=sum(a and b for a,b in pairs)
    tn=sum(not a and not b for a,b in pairs)
    fp=sum(not a and b for a,b in pairs)
    fn=sum(a and not b for a,b in pairs)
    n=len(pairs)
    expected=(tp+fn)*(tp+fp)+(tn+fp)*(tn+fn)
    return dict(tp=tp,tn=tn,fp=fp,fn=fn,n=n,human_failures=fp+tn,
        false_pass=fp/(fp+tn) if fp+tn else None,
        kappa=(n*(tp+tn)-expected)/(n*n-expected) if n*n!=expected else None)


def gate():
    verify_forms()
    meta=ROOT/"judge-runtime.json"
    fp=fingerprint(read(meta)) if meta.exists() else ""
    human=labels("judge",["faithful"])
    audit=labels("audit",["approved"])
    if any(type(x["approved"]) is not bool for x in audit.values()):
        raise ValueError("Approval must be boolean")
    predictions={}
    for item in calibration():
        score=get_score(fp,"calibrate",item).get("faithfulness") if fp else None
        if score is not None:
            if not 0<=score<=1:
                raise ValueError("Invalid faithfulness")
            predictions[item["id"]]=score
    # Require support for every extracted claim. A partial score fails.
    pairs=[(v["faithful"],predictions[k]==1) for k,v in human.items() if k in predictions]
    stats=agreement(pairs)
    ready=(40<=len(pairs)==len(human)<=60 and len(predictions)==50
           and 0<stats["human_failures"]<len(pairs) and stats["kappa"] is not None
           and set(audit)==set(manifest()["audit"]) and all(a["approved"] for a in audit.values()))
    decision=digest([fp,human,audit,predictions])
    approval=ROOT/"review"/"approval.json"
    record=read(approval) if approval.exists() else {}
    approved=(ready and record.get("decision")==decision and record.get("approved") is True
              and bool(str(record.get("rationale") or "").strip()))
    return dict(approved=approved,ready=ready,decision=decision,model=fp,
                predictions=len(predictions),human=len(human),audit=len(audit),agreement=stats)
