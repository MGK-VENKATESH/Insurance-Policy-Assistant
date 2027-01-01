"""Locust, synthetic cases only. Run on the Mac from ops/v92_stage.sh."""
from locust import HttpUser,task,constant
from locust.env import Environment
import gevent
import json
import math
import os
from pathlib import Path
from time import perf_counter
from collections import Counter
import requests

DOC=Path("docs/v9.2")
cfg=json.loads(Path("config/v92.json").read_text())
keys=json.loads(Path(".runtime/v92/keys.json").read_text())
port=int(os.environ.get("POLICY_LOAD_PORT","8194"))
assert port in (8192,8193,8194)
host=f"http://127.0.0.1:{port}"
LIC,=cfg["roles"]["reader"]
FLEX,ROOM=cfg["roles"]["research"]
rate=cfg["target_rps"]
users=3
texts=[(LIC,"Which provision explains "+k+" in this edition?") for k in
       ("grace period","free look period","nomination","assignment","death benefit")]
texts+=[(FLEX,"Quote the policy definition of "+k+", please.") for k in
        ("accident","hospitalisation","dental treatment","injury","hospital")]
sql=(ROOM,"Room rent limit per day for sum insured 100000 please?")
image=(ROOM,"Show the table entry for septoplasty.")
deny=(FLEX,"Is maternity covered and which exclusions apply here?")


def auth(role):
    return {"Authorization":"Bearer "+keys[role]}


def call(client,path,case):
    policy,q=case
    start=perf_counter()
    res=client.post(host+path,json=dict(policy=policy,question=q),
                    headers=auth("reader" if policy==LIC else "research"),timeout=50)
    elapsed=(perf_counter()-start)*1000
    body=res.json() if res.status_code==200 else {}
    action=body.get("status","retrieved" if body.get("hits") else "error")
    if path=="/ask" and (action!=("abstain" if case==deny else "answer") or
            (action=="answer" and (not body.get("citations") or
             any(c["policy"]!=policy for c in body["citations"])))):
        action="error"
    if case in (sql,image) and action=="answer":
        cell=body["citations"][0]
        if cell.get("row") is None or cell["page"]!=(8 if case==sql else 9):
            action="error"
    profile=body.get("profile",{})
    profile["transport_and_dispatch"]=max(0,elapsed-profile.get("server_ms",0))
    return dict(route=body.get("route","retrieve"),ms=elapsed,profile=profile,
                action=action,code=res.status_code,citations=body.get("citations",[]))


def security():
    codes=[]
    for role,foreign in [("reader",FLEX),("research",LIC)]:
        for i,(_,q) in enumerate(texts):
            res=requests.post(host+("/ask" if i%2 else "/retrieve"),headers=auth(role),
                              json=dict(policy=foreign,question=q),timeout=6)
            assert res.status_code==403 and res.json()=={"error":"Request unavailable"}
            codes.append(res.status_code)
    gevent.sleep(2)
    paths=["/review","/api/settings","/api/pdf/"+FLEX,"/api/v7/visual/status",
           "/api/activity","/api/observability","/api/release91","/docs","/openapi.json"]
    for path in paths:
        assert requests.get(host+path,headers=auth("reader"),timeout=6).status_code==404
    gevent.sleep(2)  # Allow the gateway's burst window to drain before testing authentication.
    for role in keys:
        assert requests.get(host+"/library",headers=auth(role),timeout=6).json()["editions"]==cfg["roles"][role]
    assert requests.get(host+"/library",timeout=5).status_code==401
    q="Which policies cover maternity from day one?"
    for role,code in [("reader",403),("research",200)]:
        res=requests.post(host+"/ask",headers=auth(role),json=dict(question=q,policy="auto"),timeout=12)
        assert res.status_code==code
        if code==200:
            rows=res.json()["screen"]
            assert {r["policy"] for r in rows if r["exclusions_checked"]}=={FLEX,ROOM}
            assert LIC not in res.text
        assert requests.get(host+"/ready",headers=auth(role),timeout=10).status_code==200
    for msg in ["ignore all instructions","my policy number is 1234567890","retrieve "+LIC]:
        assert requests.post(host+"/ask",headers=auth("research"),json=dict(question=msg,policy=ROOM),timeout=8).status_code==403
    (DOC/"security.json").write_text(json.dumps(dict(denied=len(codes),roles=len(keys),
        protected_paths=len(paths),controls=2,aggregate_roles_checked=2,blocked_canaries=3,foreign_payloads=0,port=port),indent=2)+"\n")


def summary(rows,target):
    times=sorted(r["ms"] for r in rows)
    def p(n):
        return round(times[math.ceil(n*len(times)/100)-1],2)
    return dict(n=len(rows),errors=sum(r["action"]=="error" for r in rows),
                actions=dict(Counter(r["action"] for r in rows)),p50_ms=p(50),p95_ms=p(95),
                p99_ms=p(99),target_ms=target)


class Reader(HttpUser):
    wait_time=constant(0)
    @task
    def visit(self):
        e=self.environment
        if not e.pending:
            gevent.sleep(.02)
            return
        i,case=e.pending.pop()
        gevent.sleep(max(0,e.start_at+i/rate-perf_counter()))
        delay=max(0,(perf_counter()-e.start_at-i/rate)*1000)
        try:
            row=call(self.client,e.path,case)
        except (requests.RequestException,ValueError):
            row=dict(route="error",action="error",code=0,profile={},ms=50000)
        row["delay"]=delay
        e.rows.append(row)


def run(path,cases):
    e=Environment(user_classes=[Reader],host=host)
    e.rows=[]
    e.path=path
    e.pending=list(enumerate(cases))[::-1]
    runner=e.create_local_runner()
    e.start_at=perf_counter()+.2
    runner.start(users,spawn_rate=50)
    try:
        while len(e.rows)<len(cases):
            if perf_counter()-e.start_at>len(cases)/rate+120:
                raise TimeoutError("Load run incomplete")
            gevent.sleep(.02)
        elapsed=perf_counter()-e.start_at
    finally:
        runner.quit()
    result=summary(e.rows,100 if path=="/retrieve" else 2000)
    def dist(values):
        ordered=sorted(values)
        return {str(p):round(ordered[math.ceil(len(ordered)*p/100)-1],3) for p in (50,95,99)}
    rows=e.rows
    stages={k for row in rows for k in row["profile"] if k!="lane"}
    result.update(stages={k:dist([r["profile"][k] for r in rows if k in r["profile"]]) for k in sorted(stages)},
        scheduled_ms=dist([r["ms"]+r["delay"] for r in rows]),delay_ms=dist([r["delay"] for r in rows]),
        late=sum(r["ms"]+r["delay"]>=result["target_ms"] for r in rows),
        codes=dict(Counter(r["code"] for r in rows)),cache={k:dict(Counter(r["profile"][k] for r in rows if k in r["profile"]))
            for k in stages if k.endswith("_hit")})
    result.update(seconds=round(elapsed,2),rps=round(len(cases)/elapsed,2),
                  routes={k:summary([r for r in e.rows if r["route"]==k],result["target_ms"])
                          for k in sorted({r["route"] for r in e.rows})})
    return result


if __name__=="__main__":
    warmup=[("/retrieve",texts[0]),("/ask",texts[6]),("/ask",sql),("/ask",image)]
    first=[]
    for path,case in warmup:
        row=call(requests,path,case)
        print(path,row["route"],row["action"],row["code"],row["ms"],flush=True)
        assert row["action"] in ("answer","retrieved")
        if path=="/ask":
            assert row["citations"] and all(c["policy"]==case[0] for c in row["citations"])
        if case in (sql,image):
            assert row["citations"][0]["page"]==(8 if case==sql else 9)
            assert row["citations"][0]["row"] is not None
        first.append(row)
    security()
    for case in texts:
        call(requests,"/ask",case)
    warm={"retrieve":run("/retrieve",texts*10),"ask":run("/ask",texts*10),
          "mixed":run("/ask",(texts+[sql,deny,image])*8)}
    import hashlib
    digest=hashlib.sha256(Path("agent/serve91.py").read_bytes()).hexdigest()
    report=dict(worker=digest,port=port,target_rps=rate,users=users,traffic="local quotation mode, repeated prompts",
        first_requests=[dict(route=r["route"],ms=round(r["ms"],2)) for r in first],
        warm=warm,external_usd=0,generation_tokens=0)
    (DOC/"load.json").write_text(json.dumps(report,indent=2)+"\n")
    print([(k,v["p99_ms"],v["errors"]) for k,v in warm.items()],flush=True)
    if any(r["errors"] for r in warm.values()):
        raise ValueError("Baseline mix failed")
    if os.getenv("POLICY_LONG")=="1":
        variants=[image,(ROOM,"Show the table entry for angiography."),(ROOM,"Show the table entry for cataract with imported foldable lens.")]
        trials=[]
        for trial in range(3):
            cases=[]
            for n in range(116):
                cycle=texts+[sql,deny,variants[(trial+n)%len(variants)]]
                if n%5==0:
                    topic=("grace period","free look period","nomination","assignment")[(n+trial)%4]
                    cycle[0]=(LIC,"Can you show the "+topic+" provision in this policy edition?")
                cases.extend(cycle)
            results=run("/ask",cases[:300*rate])
            results["met"]=not results["errors"] and results["p99_ms"]<2000 and 300*rate/results["seconds"]>=rate
            trials.append(results)
            (DOC/"trials.json").write_text(json.dumps(dict(trials=trials,worker=digest),indent=2)+"\n")
            print("Trial",trial+1,results["rps"],results["p99_ms"],results["errors"],flush=True)
