"""Locust, synthetic cases only. Run on the Mac from ops/v91_stage.sh."""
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

DOC=Path("docs/v9.1")
cfg=json.loads(Path("config/v91.json").read_text())
keys=json.loads(Path(".runtime/v91/keys.json").read_text())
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
    return dict(route=body.get("route","retrieve"),ms=(perf_counter()-start)*1000,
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
    (DOC/"security.json").write_text(json.dumps(dict(denied=len(codes),roles=len(keys),
        protected_paths=len(paths),controls=2,foreign_payloads=0,port=port),indent=2)+"\n")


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
        e.rows.append(call(self.client,e.path,case))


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
            if perf_counter()-e.start_at>180:
                raise TimeoutError("Load run incomplete")
            gevent.sleep(.02)
        elapsed=perf_counter()-e.start_at
    finally:
        runner.quit()
    result=summary(e.rows,100 if path=="/retrieve" else 2000)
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
    print([(k,v["p99_ms"],v["errors"]) for k,v in warm.items()])
