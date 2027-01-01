"""Bind the existing local RAGAS evaluator to immutable V9.2 input packets."""
from importlib.metadata import version
from pathlib import Path
import sys
from eval.v81 import common as c, gates, review

ROOT=Path(".runtime/v92")
DOC=Path("docs/v9.2")


def packet():
    manifest=c.read(DOC/"review.json")
    run=manifest["run"]
    if run!=c.read(DOC/"development.json")["run"] or len(run)!=64 or not run.isalnum():
        raise ValueError("Invalid evaluation release")
    folder=ROOT/"review-inputs"/run
    if folder.resolve()!=folder.absolute():
        raise ValueError("Unexpected private directory")
    forms={}
    for name in ("judge","audit","metrics","claims"):
        forms[name]=c.records(folder/(name+".jsonl"))
        if c.digest(forms[name])!=manifest["digests"][name]:
            raise ValueError("Changed "+name+" inputs")
    return run,folder,forms


def decisions(folder,name,items,field):
    path=folder/(name+"-reviewed.jsonl")
    if not path.exists():
        return {}
    expected={r["id"]:r for r in items}
    result={}
    for row in c.records(path):
        uid=row["id"]
        if uid in result or uid not in expected or dict(row,**{field:None,"notes":""})!=expected[uid]:
            raise ValueError("Duplicate or changed review item")
        if type(row[field]) is not bool:
            raise ValueError("Only completed decisions may be imported")
        result[uid]=row[field]
    return result


def gate():
    run,folder,forms=packet()
    # Reuse only machine scores whose exact calibration stimuli and rubric still agree.
    fp=gates.fingerprint(c.read(c.ROOT/"judge-runtime.json"))
    stimuli={i["id"]:i for i in review.calibration()}
    predictions={}
    for item in forms["judge"]:
        original=stimuli[item["id"]]
        if any(original[k]!=item[k] for k in ("question","response","retrieved_contexts")):
            raise ValueError("Calibration stimulus changed")
        score=gates.get_score(fp,"calibrate",original).get("faithfulness")
        if score is not None:
            if not 0<=score<=1:
                raise ValueError("Invalid calibration score")
            predictions[item["id"]]=score
    labels=decisions(folder,"judge",forms["judge"],"faithful")
    audit=decisions(folder,"audit",forms["audit"],"approved")
    agreement=gates.agreement([(labels[k],predictions[k]==1) for k in labels if k in predictions])
    decision=c.digest([run,fp,labels,audit,predictions,c.read(DOC/"review.json")["digests"]])
    approval=folder/"approval.json"
    sign=c.read(approval) if approval.exists() else {}
    ready=(len(predictions)==50 and 40<=agreement["n"]==len(labels)<=50
           and 0<agreement["human_failures"]<len(labels) and agreement["kappa"] is not None
           and set(audit)==set(c.manifest()["audit"]) and all(audit.values()))
    approved=ready and sign.get("decision")==decision and sign.get("approved") is True and bool(str(sign.get("rationale") or "").strip())
    return dict(approved=approved,ready=ready,run=run,decision=decision,judge=fp,
                calibration=len(predictions),agreement=agreement,audited=len(audit))


def score():
    status=gate()
    if not status["approved"]:
        raise SystemExit("Scoring locked pending audit and independent judge approval")
    from eval.v81 import metrics
    if version("ragas")!=c.CONFIG["ragas"]:
        raise ValueError("RAGAS release changed")
    models={r["name"]:r["digest"] for r in metrics.request("tags")["models"]}
    identity={c.CONFIG[key]:models[c.CONFIG[key]] for key in ("judge","embeddings")}
    identity["ollama"]=metrics.request("version")["version"]
    if gates.fingerprint(identity)!=status["judge"]:
        raise ValueError("Judge runtime changed")
    run,folder,forms=packet()
    for item in forms["metrics"]:
        fingerprint=c.digest([status["decision"],item,c.sha("eval/v92/judge.py")])
        path=folder/"scores"/(fingerprint+".json")
        if not path.exists():
            c.write(path,dict(id=item["id"],digest=fingerprint,scores=metrics.measure(item)))
    print("Scored",len(forms["metrics"]))


def report():
    from eval.v81.report import NAMES,decision,interval
    status=gate()
    run,folder,forms=packet()
    families={r["id"]:r["family"] for r in c.split("evaluation")}
    results=[]
    for item in forms["metrics"]:
        fp=c.digest([status["decision"],item,c.sha("eval/v92/judge.py")])
        path=folder/"scores"/(fp+".json")
        if path.exists():
            row=c.read(path)
            if row["id"]!=item["id"] or row["digest"]!=fp:
                raise ValueError("Stale score")
            results.append(row)
    eligible=status["approved"] and len(results)==len(forms["metrics"])
    stats={k:interval([r["scores"][k] for r in results],[families[r["id"]] for r in results]) if eligible else None for k in NAMES}
    output=dict(**status,scored=len(results),metrics=stats,
        thresholds={k:decision(stats[k],v,eligible) for k,v in (("context_precision",.70),("faithfulness",.85))})
    c.write(folder/"validation.json",output)
    print("Calibration",status["calibration"],"approved",status["approved"],output["thresholds"])


if __name__=="__main__":
    {"report":report,"score":score}[sys.argv[1]]()
