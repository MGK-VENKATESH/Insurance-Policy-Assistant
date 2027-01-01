"""Offline synthetic benchmarks. Isolate the V9 spool and reuse the V8.2 workload."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
from unittest.mock import patch
from agent import monitor82 as monitor, observe82 as obs
from eval.v81 import common
from eval.v82 import http, probes
from eval.v9.development import ROOT,DOC,run_id


def summarize(data):
    m=monitor.metrics(data)
    retrieve=[s["ms"] for row in data for s in row["spans"] if s["name"]=="retrieve"]
    return dict(n=m["n"],passed=m["probe_pass"],actions=m["actions"],stops=m["stops"],
                p50=m["p50"],p95=m["p95"],p99=m["p99"],external_usd=m["external_usd"],
                tokens=m["tokens"],retrieval_attempts=len(retrieve),
                retrieval_ms={str(k):monitor.percentile(retrieve,k) for k in (.5,.95,.99)})


def run(name):
    common.check()
    if ROOT.resolve()!=ROOT.absolute():
        raise ValueError("Unexpected runtime location")
    ROOT.mkdir(exist_ok=True,parents=True)
    with patch.object(obs,"ROOT",ROOT),patch.dict(os.environ,POLICY_CORRECTIVE="1",
            POLICY_OBSERVE="1",POLICY_OBS_DB=str(ROOT/"live.sqlite")):
        if name=="http":
            http.measure()
            common.write(DOC/"http.json",dict(run=run_id(),**common.read(ROOT/"http.json")))
            return
        probes.run(repeat=True)
        summary=common.read(ROOT/"probes.json")
        latest={}
        with monitor.database() as db:
            for payload, in db.execute("SELECT payload FROM events WHERE traffic='synthetic' ORDER BY started"):
                row=json.loads(payload)
                latest[row["probe"]]=row
        rows=[latest[c["id"]] for c in probes.cases()]
        if any(r["version"]!=obs.RELEASE["version"] or r["incomplete"] for r in rows):
            raise RuntimeError("Incomplete V9 probe set")
        routes=defaultdict(list)
        for row in rows:
            routes[row["route"]].append(row)
        summary.update(run=run_id(),overall=summarize(rows),
                       by_route={k:summarize(v) for k,v in routes.items()})
        common.write(DOC/"probes.json",summary)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("name",choices=["probes","http"])
    run(parser.parse_args().name)
