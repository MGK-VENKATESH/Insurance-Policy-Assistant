"""Isolated serial loopback benchmark with the normal per-request vision worker."""
import json
import os
import socket
from threading import Thread
import time
from statistics import median

import requests
import uvicorn
from agent import monitor82 as monitor,observe82 as obs
from eval.v82.probes import cases


def measure():
    # Never flip the tracing flag in a running dashboard process.
    os.environ["POLICY_DB"]=str((obs.ROOT/"http-chat.sqlite").resolve())
    os.environ["POLICY_OBS_DB"]=str(obs.ROOT/"http-traces.sqlite")
    import app
    server=uvicorn.Server(uvicorn.Config(app.app,access_log=False,log_level="warning"))
    sample=[cases()[n-1] for n in [1,3,8,11,14,19,24,31,34,39,41,44,51,56]]
    pairs=[]
    with socket.socket() as sock,requests.Session() as client:
        sock.bind(("127.0.0.1",0))
        url=f"http://127.0.0.1:{sock.getsockname()[1]}/ask"
        client.trust_env=False
        thread=Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                time.sleep(.1)
            assert server.started
            def send(case,enabled):
                os.environ["POLICY_OBSERVE"]="1" if enabled else "0"
                body=dict(policy=case["policy"],question=case["question"])
                t=time.perf_counter()
                res=client.post(url,json=body,headers={"x-lab":"1"},timeout=200)
                elapsed=round(1000*(time.perf_counter()-t),2)
                res.raise_for_status()
                assert ("x-trace-id" in res.headers)==enabled
                r=res.json()
                return elapsed,[r["route"],r["status"],r["message"],r["ranking"],[x["id"] for x in r["primary"]]]
            send(sample[0],False)
            for i,case in enumerate(sample):
                arm={}
                for enabled in ([True,False] if i%2 else [False,True]):
                    arm[enabled]=send(case,enabled)
                off,a=arm[False]
                on,b=arm[True]
                pairs.append(dict(id=case["id"],route=b[0],status=b[1],off=off,on=on,match=a==b))
                print(pairs[-1],flush=True)
        finally:
            server.should_exit=True
            thread.join(10)
    monitor.work.join()
    report=dict(scope="Serial HTTP, text warmup, normal vision worker, alternating order",
        p99_ms={k:monitor.percentile([r[k] for r in pairs],.99) for k in ("off","on")},
        paired_median_delta_ms=round(median(r["on"]-r["off"] for r in pairs),2),pairs=pairs)
    (obs.ROOT/"http.json").write_text(json.dumps(report,indent=2)+"\n")
    assert all(x["match"] for x in pairs)


if __name__=="__main__":
    measure()
