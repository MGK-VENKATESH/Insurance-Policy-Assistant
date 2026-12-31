"""Public wording smoke tests. No private questions, review labels or holdout input."""
import argparse
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path
from unittest.mock import patch

from agent import monitor82 as m, observe82 as obs

LIC="189d691d73a98d"
FLEX="06ce9d2853da81"
ROOM="46915f85ad9db8"
DOC=Path("docs/v8.2")


def cases():
    rows=[]
    def add(group,policy,question,page=None,expected="answer"):
        rows.append(dict(id=f"PL82-{len(rows)+1:02d}",group=group,policy=policy,
                         question=question,page=page,expected=expected))

    for topic in ("grace period","free look period","surrender value","revival",
                  "premium payment","maturity benefit","nomination","loan","death benefit","assignment"):
        add("facts",LIC,f"Which provision explains {topic} in this edition?")
    for term in ("hospitalisation","dental treatment","accident","illness","medical practitioner",
                 "day care centre","hospital","pre-existing disease","injury","medical expenses"):
        add("definitions",FLEX,f"Quote the policy definition of {term}, please.")
    for text,page in [("daily hospitalisation percentages",8),("professional fees of a surgeon",8),
                      ("cataract with imported foldable lens",9),("septoplasty",9),("angiography",9),
                      ("intravitreal injections",11),("premium for six months on risk",17),
                      ("cumulative bonus for an expiring policy without CB",19),
                      ("hospital cash per day for 25 lakhs",15),("ambulance charges for 50 lakhs",15)]:
        add("visual",ROOM if page!=15 else "23c7acff75957f",f"Show the table entry for {text}.",page)
    for benefit in ("Room rent","ICU"):
        for amount in (100000,150000,200000,300000):
            add("routed",ROOM,f"{benefit} limit per day for sum insured {amount} please?",8)
    add("routed",FLEX,"After 7 months how many months remain for pre-existing disease waiting?")
    add("routed",LIC,"After 3 days how many days remain in the grace period?")
    for term in ("maternity","cataract","dental treatment","cosmetic surgery","cancer",
                 "pre-existing disease","hospitalisation","ambulance","injury","day care treatment"):
        add("coverage",FLEX,f"Is {term} covered and which exclusions apply here?")
    for term in ("hospital","treatment","accident","surgery","medical"):
        add("negative",FLEX,f"Will my {term} claim be accepted under this wording?",expected="refuse")
    for term in ("today","here","in this plan","according to this document","for this edition"):
        add("negative",LIC,f"What is my personal premium balance {term}?",expected="abstain")
    assert len({r["question"] for r in rows})==60
    return rows


def run(limit=60,repeat=False):
    from fastapi.testclient import TestClient
    import app
    from agent import visual7
    from eval.v81.worker import WarmWorker
    today=datetime.now(timezone.utc).date().isoformat()
    by_id={}
    with m.database() as db:
        for payload, in db.execute("SELECT payload FROM events WHERE traffic='synthetic' AND started LIKE ? ORDER BY started",(today+"%",)):
            item=json.loads(payload)
            if "probe_pass" in item:
                by_id[item["probe"]]=item
    worker=WarmWorker()
    try:
        with patch.object(visual7,"worker",worker),TestClient(app.app,raise_server_exceptions=False) as client:
            obs.install_tools()
            for case in cases()[:limit]:
                key=case["id"]
                if not repeat and key in by_id:
                    continue
                token=obs.PROBE.set(case)
                try:
                    res=client.post("/ask",json={k:case[k] for k in ("policy","question")},headers={"x-lab":"1"})
                finally:
                    obs.PROBE.reset(token)
                m.work.join()
                with m.database() as db:
                    record=db.execute("SELECT payload FROM events WHERE id=? AND traffic='synthetic'",
                                      (res.headers.get("x-trace-id"),)).fetchone()
                if not record:
                    raise RuntimeError("Missing probe trace. Check POLICY_OBSERVE and spool access.")
                r=by_id[key]=json.loads(record[0])
                print(key,r["route"],r["action"],r["probe_pass"],r["total_ms"],flush=True)
    finally:
        worker.close()
    rows=[by_id[c["id"]] for c in cases()[:limit]]
    if len(rows)==60:
        summary=dict(day=today,groups=dict(Counter(r["group"] for r in rows)),metrics=m.metrics(rows),
            failed=[r["probe"] for r in rows if not r["probe_pass"]],
            routes=dict(Counter(r["route"] for r in rows)),scope="Synthetic ASGI /ask with reusable vision worker")
        (obs.ROOT/"probes.json").write_text(json.dumps(summary,indent=2)+"\n")
        print(summary["metrics"]["probe_pass"],"passed out of",len(rows))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--limit",type=int,default=60,choices=range(1,61))
    p.add_argument("--repeat",action="store_true")
    run(**vars(p.parse_args()))
