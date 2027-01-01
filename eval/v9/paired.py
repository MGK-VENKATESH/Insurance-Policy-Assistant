"""Paired Step 13 protocol. No holdout reader or release switch in this module."""
from collections import Counter
from hashlib import sha256
import json
from math import comb
from secrets import SystemRandom,token_hex
from agent import automatic8,graph9
from eval.v81 import common
from eval.v8.report import interval
from eval.v9.development import ROOT,run_id,worker

ARMS=("single","v82","corrective")
ACTIONS={"answer","refuse","clarify","abstain","insufficient"}


def mcnemar(fixed,new):
    """Two-sided exact binomial probability conditional on discordant pairs."""
    if any(type(x) is not int or x<0 for x in (fixed,new)):
        raise ValueError("Expected two non-negative counts")
    n=fixed+new
    tail=sum(comb(n,k) for k in range(min(fixed,new)+1))
    return min(1.0,2*tail/2**n)


def predict(case,arm):
    if arm not in ARMS:
        raise ValueError("Unknown arm")
    p=case["policy"]
    settings={"generator":graph9.CONFIG["generator"],"_corrective":arm!="v82"}
    options={"single":True} if arm=="single" else {}
    r=automatic8.execute(case["question"],p,[p],settings=settings,**options)
    if (r["status"] not in ACTIONS or r["snapshot"]!=graph9.CONFIG["snapshot"] or
        not r["message"].strip() or any(x["policy"]!=p for x in r["primary"])):
        raise ValueError("Failed prediction")
    return dict(action=r["status"],message=r["message"],sources=r["primary"],checks=r["checks"])


def blind(cases,engine):
    """Never send expected labels, arm names or the answer key to the reviewer."""
    keys=[]
    queue=[]
    seen=set()
    rng=SystemRandom()
    for c in cases:
        if c["id"] in seen:
            raise ValueError("Duplicate case ID")
        seen.add(c["id"])
        for arm in ARMS:
            result=engine(c,arm)
            if result["action"] not in ACTIONS or not result["message"].strip():
                raise ValueError("An error or missing answer invalidates the run")
            ticket=token_hex(16)
            queue.append(dict(ticket=ticket,question=c["question"],policy=c["policy"],**result))
            keys.append(dict(ticket=ticket,arm=arm,id=c["id"],type=c["type"],answerable=c["answerable"],
                             expected=c["expected_behaviour"],action=result["action"]))
    rng.shuffle(queue)
    return queue,keys


def prepare(cases,approval):
    """A custodian must separately supply the original ordered rows after approval."""
    if not approval.get("approved") is True or not approval.get("protocol_id"):
        raise PermissionError("Signed protocol approval required")
    manifest=common.manifest()
    from eval.v9.manifest import weights
    frozen=common.read("docs/v9/manifest.json")
    if (approval.get("candidate")!=common.digest(frozen) or frozen["run"]!=run_id() or weights()!=frozen["models"] or
        any(common.sha(p)!=h for p,h in frozen["files"].items())):
        raise ValueError("Candidate changed")
    stream="".join(json.dumps(c,ensure_ascii=False)+"\n" for c in cases)
    if (sha256(stream.encode()).hexdigest()!=manifest["sets"]["holdout"] or
            len(cases)!=graph9.CONFIG["held_out_pairs"] or
            Counter(c["type"] for c in cases)!=common.CONFIG["splits"]["holdout"]):
        raise ValueError("Input release mismatch")
    folder=ROOT/"paired"/run_id()
    if folder.resolve()!=folder.absolute():
        raise ValueError("Nonlocal paired path")
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    common.write(folder/"protocol.json",approval)
    graph9.install()
    with worker():
        queue,key=blind(cases,predict)
    common.write(folder/"private-key.json",key)
    common.write(folder/"review.json",queue)
    common.write(folder/"seal.json",dict(queue=common.digest(queue),key=common.digest(key)))
    return folder/"review.json"


def rates(rows,arm):
    counts=Counter(r[arm]["action"] for r in rows)
    answerable=[r for r in rows if r[arm]["answerable"]]
    refuse=[r for r in rows if r[arm]["expected"]=="refuse"]
    missed=sum(r[arm]["action"]=="abstain" for r in answerable)
    return dict(actions=dict(counts),answer_rate=counts["answer"]/len(rows),
                hallucination_rate=sum(r[arm]["unsupported"] for r in rows)/len(rows),
                false_abstentions=missed,answerable=len(answerable),
                false_abstention_rate=missed/len(answerable) if answerable else None,
                correct_refusals=sum(r[arm]["action"]=="refuse" for r in refuse),expected_refusals=len(refuse))


def compare(rows,control):
    a=[int(r[control]["unsupported"]) for r in rows]
    b=[int(r["corrective"]["unsupported"]) for r in rows]
    cells=Counter(zip(a,b))
    fixed,new=cells[1,0],cells[0,1]
    p=mcnemar(fixed,new)
    return dict(n=len(rows),control=control,neither=cells[0,0],both=cells[1,1],fixed=fixed,new=new,
                difference=(new-fixed)/len(rows),ci95=interval(a,b),p_exact=p,
                significant_reduction=bool(control=="single" and p<graph9.CONFIG["alpha"] and fixed>new))


def score(key,labels):
    """Require one adjudicated binary verdict per ticket, including partial answers."""
    verdict={}
    for item in labels:
        if item["ticket"] in verdict or type(item.get("unsupported")) is not bool:
            raise ValueError("Duplicate or unjudged ticket")
        verdict[item["ticket"]]=item["unsupported"]
    if not key or len(key)!=len(verdict) or {x["ticket"] for x in key}!=set(verdict):
        raise ValueError("Missing or unmatched tickets")
    pairs={}
    for k in key:
        group=pairs.setdefault(k["id"],{})
        if k["action"] not in ACTIONS or k["arm"] in group:
            raise ValueError("Invalid action or duplicate prediction")
        group[k["arm"]]=dict(k,unsupported=verdict[k["ticket"]])
    rows=list(pairs.values())
    for r in rows:
        if set(r)!=set(ARMS) or len({(x["type"],x["answerable"],x["expected"]) for x in r.values()})!=1:
            raise ValueError("Unpaired IDs or inconsistent labels")
    def summary(data):
        return {arm:rates(data,arm) for arm in ARMS}
    return dict(primary=compare(rows,"single"),secondary=compare(rows,"v82"),rates=summary(rows),
                by_type={k:summary([r for r in rows if r["single"]["type"]==k])
                         for k in sorted({r["single"]["type"] for r in rows})})


def finalize(labels):
    folder=ROOT/"paired"/run_id()
    key=common.read(folder/"private-key.json")
    seal=common.read(folder/"seal.json")
    if (len(key)!=len(ARMS)*graph9.CONFIG["held_out_pairs"] or common.digest(key)!=seal["key"]
            or common.digest(common.read(folder/"review.json"))!=seal["queue"]):
        raise ValueError("Review batch changed")
    result=score(key,labels)
    with (folder/"results.json").open("x") as output:
        json.dump(dict(result=result,labels=common.digest(labels)),output,indent=2)
    return result
