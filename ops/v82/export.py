"""Local-only Langfuse ingestion. Keep networking entirely outside request handlers."""
import argparse
from datetime import datetime,timedelta,timezone
import json
import time
from uuid import uuid5,NAMESPACE_URL
import requests
from agent import monitor82 as monitor
from agent.observe82 import ROOT,CFG,REDACTED

URL="http://127.0.0.1:3082/api/public"


def session():
    cfg=dict(line.split("=",1) for line in (ROOT/"stack.env").read_text().splitlines())
    client=requests.Session()
    client.trust_env=False
    client.auth=(cfg["PL_PUBLIC"],cfg["PL_SECRET"])
    return client


def events(row):
    # Deterministic IDs make a retry after an ambiguous timeout idempotent.
    tid=row["trace_id"]
    start=datetime.fromisoformat(row["started"])
    def stamp(ms=0):
        return (start+timedelta(milliseconds=ms)).isoformat().replace("+00:00","Z")
    def key(name):
        return uuid5(NAMESPACE_URL,"policylens82/"+tid+"/"+str(name)).hex
    def event(name,kind,body):
        return dict(id=key(name),type=kind,timestamp=stamp(),body=body)
    meta={k:row[k] for k in (
        "schema","snapshot","version","endpoint","user_role","route","action","grader_score",
        "retriever_config_version","prompt_version","model_id","verification_status","candidates",
        "reranked","citations","turns","rewritten_query","total_ms","latency_ms_per_span",
        "input_tokens","output_tokens","image_tokens","cost","cost_basis","sample","truncated",
        "incomplete","http_status","probe","group","reference_hit","probe_pass") if k in row}
    query=answer=REDACTED
    if row["traffic"]=="synthetic":
        from eval.v82.probes import cases
        query={c["id"]:c["question"] for c in cases()}[row["probe"]]
        answer=dict(action=row["action"],linked_sources=len(row["citations"]))
    batch=[event("root","trace-create",dict(id=tid,timestamp=stamp(),name="PolicyLens V9.0" if row["version"]=="9.0.0" else "PolicyLens V8.2",
        input=query,output=answer,metadata=meta,tags=[row["traffic"]],public=False))]
    for i,s in enumerate(row["spans"]):
        begin=s["offset_ms"]
        batch.append(event(i,"span-create",dict(traceId=tid,id=key("span"+str(i))[:16],
            name=s["name"],startTime=stamp(begin),endTime=stamp(begin+s["ms"]),metadata=s)))
    return batch


def deliver(client,row):
    batch=events(row)
    response=client.post(URL+"/ingestion",json={"batch":batch},timeout=(2,15),allow_redirects=False)
    if response.status_code not in (200,207):
        return False
    receipt=response.json()
    return (not receipt.get("errors") and
            {item["id"] for item in receipt.get("successes",[])}=={item["id"] for item in batch})


def flush(client):
    now=datetime.now(timezone.utc)
    cutoff=(now-timedelta(days=CFG["retention_days"])).isoformat()
    with monitor.database() as db:
        db.execute("DELETE FROM events WHERE started<?",(cutoff,))
        rows=db.execute("""SELECT id,payload,attempts FROM events WHERE sent IS NULL
            AND retry_after<=? ORDER BY started LIMIT 100""",(time.time(),)).fetchall()
    sent=0
    for tid,payload,attempts in rows:
        try:
            ok=deliver(client,json.loads(payload))
        except (requests.RequestException,ValueError,KeyError):
            ok=False
        with monitor.database() as db:
            if ok:
                db.execute("UPDATE events SET sent=? WHERE id=?",(datetime.now(timezone.utc).isoformat(),tid))
                sent+=1
            else:
                db.execute("UPDATE events SET attempts=attempts+1,retry_after=? WHERE id=?",
                           (time.time()+min(300,2**min(9,attempts+1)),tid))
                break
    return sent,len(rows)


def readback(client,row,marker=None):
    response=client.get(URL+"/traces/"+row["trace_id"],timeout=(2,12),allow_redirects=False)
    if response.status_code!=200:
        return False
    if marker and marker in response.text:
        raise ValueError("Canary in collector")
    data=response.json()
    batch=events(row)
    root=batch[0]["body"]
    observed=data.get("observations",[])
    return (data["id"]==root["id"] and data.get("public") is False and
            data.get("input")==root["input"] and data.get("output")==root["output"] and
            data.get("metadata",{}).get("citations")==root["metadata"]["citations"] and
            sorted((x["id"],x["name"]) for x in observed)==sorted(
                (e["body"]["id"],e["body"]["name"]) for e in batch[1:]))


def verify(client):
    with monitor.database() as db:
        rows=[json.loads(p) for p, in db.execute("SELECT payload FROM events WHERE traffic='synthetic' ORDER BY started")]
    inventory=[]
    for r in rows:
        tid=r["trace_id"]
        ok=readback(client,r)
        inventory.append(dict(id=tid,probe=r["probe"],verified=ok,spans=len(r["spans"]),
            url="http://127.0.0.1:3082/project/pl82/traces/"+tid))
    (ROOT/"inventory.json").write_text(json.dumps(inventory,indent=2)+"\n")
    n=sum(x["verified"] for x in inventory)
    print("Verified",n,"of",len(rows),"private traces with",sum(x["spans"] for x in inventory if x["verified"]),"spans")
    if not rows or n!=len(rows):
        raise SystemExit("Incomplete readback. Check ingestion delay and local service health.")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--replay-synthetic",action="store_true",
                        help="Resend retained synthetic events to a replacement local stack")
    args=parser.parse_args()
    if args.replay_synthetic:
        with monitor.database() as db:
            db.execute("UPDATE events SET sent=NULL,retry_after=0 WHERE traffic='synthetic'")
    with session() as client:
        while True:
            sent,total=flush(client)
            if total:
                print("Accepted",sent,"of",total,flush=True)
            if args.watch:
                time.sleep(10)
            elif sent<total:
                raise SystemExit("Local collector unavailable or batch rejected. Retry scheduled.")
            elif total<100:
                break
        if args.verify:
            verify(client)
