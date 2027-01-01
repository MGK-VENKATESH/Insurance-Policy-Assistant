"""Check local evidence without reading reviews, holdout questions or credentials."""
from collections import Counter
import csv
import json
from pathlib import Path
import sqlite3
from eval.v82.probes import cases
from eval.v81 import common
from eval.v9.development import ROOT,DOC,run_id


def verify():
    run=run_id()
    reports={name:common.read(DOC/(name+".json")) for name in
             ("development","regression","visual","probes","http","comparison","manifest")}
    if any(report["run"]!=run for report in reports.values()):
        raise ValueError("Mixed runs. Finish every development check.")
    for path,digest in reports["manifest"]["files"].items():
        if common.sha(path)!=digest:
            raise ValueError("Frozen input changed")
    if len(reports["http"]["pairs"])!=14 or not all(pair["match"] for pair in reports["http"]["pairs"]):
        raise ValueError("HTTP parity failure")
    counts=Counter()
    for c in common.split("evaluation"):
        capture=common.read(ROOT/"runs"/run/(c["id"]+".json"))
        r=capture["result"]
        if capture["case"]!=common.digest(c) or r["snapshot"]!=common.CONFIG["snapshot"]:
            raise ValueError("Development release changed")
        if len(r["history"])>3 or r["correction"]["hops"]!=len(r["history"]):
            raise ValueError("Invalid correction history")
        if r["coverage"] and r["history"]:
            if not r["checks"] or not all(x["searched"] for x in r["checks"]):
                raise ValueError("Missing required search")
            counts["checked_turns"]+=1
        citations=r["sentence_citations"]
        if (r["status"]=="answer")!=bool(citations):
            raise ValueError("Citation record mismatch in quote mode")
        allowed={x["id"] for x in r["primary"]+r["related"]["exclusion"]}
        for item in citations:
            if (item["policy"]!=c["policy"] or item["id"] not in allowed
                    or item["pdf"]!=f"/api/pdf/{c['policy']}#page={item['page']}"):
                raise ValueError("Cross-edition citation or missing evidence")
        counts["records"]+=len(citations)
        counts["questions"]+=1
        counts["recovered"]+=int(r["correction"]["recovered"])
    with sqlite3.connect((ROOT/"live.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as db:
        latest={}
        for payload, in db.execute("SELECT payload FROM events WHERE traffic='synthetic' ORDER BY started"):
            item=json.loads(payload)
            latest[item["probe"]]=item
    if len(latest)!=60 or sum(r["probe_pass"] for r in latest.values())!=reports["probes"]["metrics"]["probe_pass"]:
        raise ValueError("Synthetic evidence mismatch")
    # Public synthetic questions are allowlisted. Real user fields must always be redacted.
    registry={c["id"]:c["question"] for c in cases()}
    for r in latest.values():
        if (r["query"]!=registry[r["probe"]] or
            r["answer"]!=dict(action=r["action"],linked_sources=len(r["citations"])) or
            r["rewritten_query"] not in (None,"[redacted]") or r["incomplete"] or r["truncated"]):
            raise ValueError("Telemetry check failed")
    with sqlite3.connect((ROOT/"http-traces.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as db:
        traces=db.execute("SELECT payload FROM events WHERE traffic='live' ORDER BY started DESC LIMIT 14").fetchall()
    if len(traces)!=14:
        raise ValueError("Missing HTTP traces")
    for payload, in traces:
        row=json.loads(payload)
        if (row["query"]!="[redacted]" or row["answer"]!="[redacted]"
                or row["rewritten_query"] not in (None,"[redacted]")):
            raise ValueError("Unredacted live fields")
    with Path("docs/failures.csv").open() as f:
        catalogue=list(csv.DictReader(f))
    if len(catalogue)<10 or not all(row["owner"] and row["residual_risk"] and row["trace_url"] for row in catalogue):
        raise ValueError("Catalogue incomplete")
    print("Verified",run,dict(counts),"registry probes",len(latest),"redacted HTTP traces",len(traces),"catalogue rows",len(catalogue))


if __name__=="__main__":
    verify()
