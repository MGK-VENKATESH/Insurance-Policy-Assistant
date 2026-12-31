"""Create blind private worksheets. No submissions, generated labels or reviewer DB access."""
from random import Random
from eval.v81.common import CONFIG,ROOT,read,write,records,manifest,split,runtime_id,digest

def prediction(case):
    run=runtime_id()
    path=ROOT/"runs"/run/case["split"]/(case["id"]+".json")
    if not path.is_file():
        raise ValueError("Replay incomplete for "+case["id"])
    result=read(path)
    if (result["run"],result["case_hash"],result["id"])!=(run,digest(case),case["id"]):
        raise ValueError("Mismatched prediction")
    return result


def contexts(result):
    # Include table axes and extracted units when presenting a cell to the judge.
    return [" | ".join(str(v) for v in [u.get("clause"),u.get("section"),u["text"]] if v)
            if u.get("row") is not None else u["text"] for u in result.get("contexts",[])]


def calibration():
    rows=split("judge")
    rng=Random(CONFIG["seed"])
    rng.shuffle(rows)
    for i,case in enumerate(rows):
        result=prediction(case)
        # Abstaining responses have no assessable claims. Cover gaps with controlled
        # passages from this split only. No human decision is implied by construction.
        genuine=result["status"]=="answer" and contexts(result)
        if genuine:
            answer=result["answer"]
            evidence=contexts(result)
            origin="automatic"
        else:
            answer=case["reference_answer"]
            evidence=[c["text"] for c in case["gold_evidence"]]
            origin="controlled"
        if i%2:
            evidence=[rows[(i+1)%len(rows)]["reference_answer"]]
            origin="contrast"
        yield dict(id=case["id"],question=case["question"],response=answer,
                   retrieved_contexts=evidence,origin=origin)


def form(name,items):
    file=ROOT/"review"/(name+"-blank.jsonl")
    if file.exists():
        if records(file)!=items:
            raise ValueError("Existing worksheet differs. Archive prior release before changing inputs.")
    else:
        write(file,items,True)


def labels(name,fields):
    file=ROOT/"review"/(name+"-reviewed.jsonl")
    if not file.exists():
        return {}
    original={r["id"]:r for r in records(ROOT/"review"/(name+"-blank.jsonl"))}
    result={}
    for item in records(file):
        key=item["id"]
        if key in result or key not in original:
            raise ValueError("Unknown or duplicate human label")
        if set(item)!=set(original[key]) or any(v!=item[k] for k,v in original[key].items()
                                              if k not in fields and k!="notes"):
            raise ValueError("Question or evidence changed during review")
        if any(item[k] is not None for k in fields):
            if any(item[k] is None for k in fields):
                raise ValueError("Incomplete decision")
            result[key]=item
    return result


def main():
    m=manifest()
    audit=[]
    exclusions=[]
    for case in split("evaluation"):
        r=prediction(case)
        if case["id"] in m["audit"]:
            audit.append(dict(**case,approved=None,notes=""))
        if case["coverage"]:
            exclusions.append(dict(id=case["id"],policy=case["policy"],question=case["question"],
                response=r.get("answer",""),displayed=[u["id"] for c in r.get("checks",[])
                 for u in c.get("exclusions",[])],applicable=None,mentioned=None,notes=""))
    # Shuffle after constructing pairs so row order cannot disclose a contrast.
    blind=[dict(id=c["id"],question=c["question"],response=c["response"],
                retrieved_contexts=c["retrieved_contexts"],faithful=None,notes="") for c in calibration()]
    Random(CONFIG["seed"]+1).shuffle(blind)
    form("judge",blind)
    form("audit",audit)
    form("exclusions",exclusions)
    print("Blank items",dict(audit=len(audit),judge=len(blind),exclusions=len(exclusions)))


if __name__=="__main__":
    main()
