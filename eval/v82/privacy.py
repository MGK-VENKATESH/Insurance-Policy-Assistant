"""Exercise a real collector outage on a disposable spool. No real personal data."""
from datetime import datetime,timezone
import json
import os
import sys
import time
from uuid import uuid4
from agent import monitor82 as m,observe82 as obs
from ops.v82 import export

def check(phase):
    root=obs.ROOT
    pointer=root/"canary-run"
    if phase=="offline":
        pointer.write_text(uuid4().hex)
    key=pointer.read_text().strip()
    marker="CANARY_"+key
    os.environ["POLICY_OBS_DB"]=str(root/(key+".sqlite"))
    os.environ["POLICY_DB"]=str((root/(key+"-chat.sqlite")).resolve())
    client=export.session()
    if phase=="offline":
        from fastapi.testclient import TestClient
        import app
        with TestClient(app.app) as http:
            for path,policy,code in [("/ask","189d691d73a98d",200),("/api/ask",marker,404),
                                     ("/api/converse","189d691d73a98d",200)]:
                body=dict(policy=policy,question="What is the grace period? "+marker)
                if path.endswith("converse"):
                    body.update(interactive=True)
                response=http.post(path,json=body)
                assert response.status_code==code and response.headers["x-trace-id"]
        # Force private values through a simulated tool, rewrite, exception and answer.
        t=obs.Trace("/ask")
        tok=obs.CURRENT.set(t)
        try:
            t.capture("retry_query",t.start,dict(q=marker))
            obs.ranking("dense",[marker],[0.9],t.start)
            t.on_chain_start(None,dict(q=marker),run_id=1,name="retrieve")
            t.on_chain_error(RuntimeError(marker),run_id=1)
            t.capture("finish",t.start,dict(answer=dict(primary=[dict(id=marker,policy=marker,
                page=1,text=marker)],checks=[],coverage=False,history=[],status="answer",message=marker)))
            m.submit(t.complete())
        finally:
            obs.CURRENT.reset(tok)
        m.work.join()
        assert export.flush(client)==(0,4)
    with m.database() as db:
        rows=[json.loads(p) for p, in db.execute("SELECT payload FROM events")]
        retries=db.execute("SELECT sum(attempts) FROM events").fetchone()[0]
    assert len(rows)==4 and retries>=1
    def detected(x):
        return marker in json.dumps(x)
    assert detected({"control":marker}) and not detected(rows) and not detected([export.events(r) for r in rows])
    assert marker.encode() not in m.path().read_bytes()
    if phase=="online":
        export.flush(client)
        for _ in range(20):
            if all(export.readback(client,r,marker) for r in rows):
                break
            time.sleep(2)
        else:
            raise ValueError("Readback incomplete")
        summary=dict(at=datetime.now(timezone.utc).isoformat(),private_canaries=len(rows),positive_control=True,
            offline_retries=retries,leaks=0,checked=["local spool","ingestion payloads","Langfuse readback"],
            paths=[r["endpoint"] for r in rows],status=[r.get("http_status") for r in rows])
        (root/"privacy.json").write_text(json.dumps(summary,indent=2)+"\n")
    print("Passed",phase,len(rows))

if __name__=="__main__":
    check(sys.argv[1])
