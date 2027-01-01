"""Offline pairing for the existing development sample. No network client or holdout path."""
from collections import Counter
from math import isfinite
from pathlib import Path
import secrets
import sys

from agent.tools8 import live
from eval.v81 import common
from eval.v8.report import interval
from eval.v9.paired import mcnemar
from eval.v92.replay import ROOT,DOC,revision

WORK=ROOT/"comparison"
RULE="Answer from your knowledge alone. Use no tools. State when the exact edition cannot establish the answer. Do not predict claim decisions."


def freeze():
    ids=common.manifest()["comparison"]
    cases={c["id"]:c for c in common.split("evaluation")}
    if len(ids)!=160 or len(set(ids))!=160 or set(ids)-cases.keys():
        raise ValueError("Invalid comparison selection")
    prompts=[]
    providers=Counter()
    for uid in ids:
        c=cases[uid]
        policy=live.policies[c["policy"]]
        providers[policy["insurer_id"]]+=1
        prompt=f'{RULE}\nInsurer: {policy["insurer"]}\nPolicy: {policy["name"]}\nUIN: {policy["uin"]}\nQuestion: {c["question"]}'
        prompts.append(dict(id=uid,prompt=prompt,digest=common.digest(prompt)))
    dest=WORK/"prompts.jsonl"
    if dest.exists() and common.records(dest)!=prompts:
        raise ValueError("Changed prompt set. Create a separate protocol.")
    common.write(dest,prompts,lines=True)
    summary=dict(n=len(ids),questions=common.digest(prompts),run=revision(),
        families=len({cases[i]["family"] for i in ids}),types=dict(Counter(cases[i]["type"] for i in ids)),
        providers=dict(providers),alpha=.05,external_clearance=False,frontier_version=None,
        paired_result=None,cost_usd=None,review="pending")
    common.write(DOC/"comparison.json",summary)
    return prompts,cases


def indexed(rows,ids):
    by_id={r["id"]:r for r in rows}
    if set(by_id)!=set(ids) or len(by_id)!=len(rows):
        raise ValueError("Supply one row per ID, including explicit failure rows")
    return by_id


def pair(prompts,local,external,version):
    responses=indexed(external,[r["id"] for r in prompts])
    if not version or version.lower() in ("latest","auto"):
        raise ValueError("Pin an exact model version")
    rng=secrets.SystemRandom()
    tickets=[]
    mapping={}
    for row in prompts:
        uid=row["id"]
        remote=responses[uid]
        if (remote["digest"]!=row["digest"] or remote["version"]!=version or
            remote["status"] not in ("ok","error") or remote["retries"]!=0 or
            not all(type(remote[k]) in (int,float) and isfinite(remote[k]) and remote[k]>=0
                    for k in ("ms","usd")) or type(remote["answer"]) is not str or
            (remote["status"]=="ok")!=bool(remote["answer"].strip())):
            raise ValueError("Unexpected comparison response")
        left=local[uid]
        arms=[("local",left),("frontier",remote["answer"])]
        rng.shuffle(arms)
        for arm,answer in arms:
            ticket=secrets.token_hex(16)
            mapping[ticket]=dict(id=uid,arm=arm,failed=not answer.strip())
            tickets.append(dict(id=ticket,question=row["prompt"],answer=answer,correct=None))
    rng.shuffle(tickets)
    return tickets,mapping


def stats(pairs):
    ours,theirs=zip(*pairs)
    wins=sum(a>b for a,b in pairs)
    losses=sum(a<b for a,b in pairs)
    return dict(n=len(pairs),wins=wins,losses=losses,both_correct=sum(a*b for a,b in pairs),
                both_wrong=sum(not(a or b) for a,b in pairs),local=sum(ours),frontier=sum(theirs),
                p=mcnemar(wins,losses),delta_ci95=interval(theirs,ours))


def score(mapping,labels,cases):
    rows=indexed(labels,mapping)
    paired={}
    for ticket,info in mapping.items():
        label=rows[ticket]["correct"]
        if type(label) is not bool or (info["failed"] and label):
            raise ValueError("Missing judgment or failed response marked correct")
        paired.setdefault(info["id"],{})[info["arm"]]=int(label)
    pairs={uid:(r["local"],r["frontier"]) for uid,r in paired.items()}
    groups={cases[i]["type"] for i in pairs}
    return dict(overall=stats(list(pairs.values())),by_type={
        g:stats([v for i,v in pairs.items() if cases[i]["type"]==g]) for g in sorted(groups)})


def main(action):
    prompts,cases=freeze()
    if action=="prepare":
        return
    pin=common.read(WORK/"approval.json")
    if (pin["approved"] is not True or pin["questions"]!=common.digest(prompts)
        or pin["run"]!=revision() or not pin["version"] or not pin["clearance"]):
        raise ValueError("Approval for this exact release required")
    key=WORK/"private-map.json"
    if action=="blind":
        if key.exists():
            raise ValueError("Existing blind assignment is immutable")
        local={}
        for row in prompts:
            uid=row["id"]
            saved=common.read(ROOT/"runs"/revision()/(uid+".json"))
            if saved["case"]!=common.digest(cases[uid]):
                raise ValueError("Mismatched local inputs")
            local[uid]=saved["result"]["message"]
        remote=common.records(WORK/"responses.jsonl")
        tickets,mapping=pair(prompts,local,remote,pin["version"])
        cost=sum(r["usd"] for r in remote)
        budget=pin["budget_usd"]
        if type(budget) not in (int,float) or not isfinite(budget) or budget<0 or cost>budget:
            raise ValueError("Budget exceeded")
        common.write(key,dict(mapping=mapping,pin=pin,cost=cost,ms=sum(r["ms"] for r in remote),
                        failures=sum(r["status"]=="error" for r in remote),
                        tickets={r["id"]:common.digest([r["question"],r["answer"]]) for r in tickets}))
        common.write(WORK/"tickets.jsonl",tickets,lines=True)
    elif action=="score":
        sealed=common.read(key)
        labels=common.records(WORK/"adjudicated.jsonl")
        if sealed["pin"]!=pin or any(sealed["tickets"][r["id"]]!=common.digest(
                [r["question"],r["answer"]]) for r in labels):
            raise ValueError("Changed comparison data")
        result=score(sealed["mapping"],labels,cases)
        common.write(WORK/"report.json",dict(**result,**{k:sealed[k] for k in ("cost","ms","failures")}))
    else:
        raise ValueError("Use prepare, blind or score")


if __name__=="__main__":
    main(sys.argv[1])
