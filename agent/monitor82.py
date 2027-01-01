"""Bounded, local-only telemetry spool and sampled quality diagnostics."""
import atexit
from collections import Counter,defaultdict
from contextlib import contextmanager
from datetime import datetime,timezone,date,timedelta
import json
import os
from pathlib import Path
import queue
import sqlite3
import threading
from agent.observe82 import CFG, ROOT

work=queue.Queue(maxsize=CFG["queue_limit"])
lock=threading.Lock()
worker=None
lost=Counter()


def path():
    current=Path(".runtime/v92")
    p=Path(os.getenv("POLICY_OBS_DB",current/"live.sqlite"))
    if not any(p.resolve().is_relative_to(folder.absolute()) and folder.resolve()==folder.absolute()
               for folder in (ROOT,current,Path(".runtime/v91"),Path(".runtime/v9"))):
        raise ValueError("Use a development-local observability database")
    return p


@contextmanager
def database(p=None):
    p=p or path()
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if not p.exists():
        p.touch(mode=0o600,exist_ok=True)
    db=sqlite3.connect(p,timeout=3)
    try:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS events(
                id TEXT PRIMARY KEY, traffic TEXT, started TEXT, payload TEXT,
                attempts INTEGER DEFAULT 0, sent TEXT, retry_after REAL DEFAULT 0)""")
            db.execute("CREATE INDEX IF NOT EXISTS by_date ON events(traffic,started)")
            db.execute("""CREATE TABLE IF NOT EXISTS alerts(
              day TEXT, kind TEXT, rate REAL, n INTEGER, PRIMARY KEY(day,kind))""")
            db.execute("CREATE TABLE IF NOT EXISTS daily(day TEXT PRIMARY KEY, good INTEGER, n INTEGER)")
            yield db
    finally:
        db.close()


def transition(days):
    # Evaluate closed UTC days only. Unknown days break streaks but cannot resolve an incident.
    active=False
    previous=None
    for day,good,n in sorted(days):
        stamp=date.fromisoformat(day)
        if n<CFG["minimum_probes"]:
            previous=None
            continue
        if good/n<CFG["quality_floor"]:
            if not active and previous==stamp-timedelta(days=1):
                active=True
                yield day,"firing",good/n,n
            previous=stamp
        else:
            if active:
                yield day,"resolved",good/n,n
            active=False
            previous=None


def notify(db,today):
    days=db.execute("SELECT day,good,n FROM daily WHERE day<?",(today,)).fetchall()
    for event in transition(days):
        # The dashboard inbox is the local notification destination.
        db.execute("INSERT OR IGNORE INTO alerts VALUES (?,?,?,?)",event)


def quality(row):
    if row["incomplete"] or row["truncated"] or row["action"] in ("error","failed","busy","cancelled"):
        return "failed"
    if not row["turns"]:
        return "ineligible"
    # No text or judgement model is needed for these structural checks.
    if row["action"]=="insufficient":
        return "failed"
    if any((t["required"] and not t["checked"]) or t["verification"]=="missing" for t in row["turns"]):
        return "failed"
    return "passed"


def store(db,row):
    rate=CFG.get("sample_by_route",{}).get(row["route"],CFG["sample_percent"])
    sample=row["traffic"]=="synthetic" or int(row["trace_id"][:8],16)%100<rate
    row["sample"]=quality(row) if sample else "skipped"
    if row["traffic"]=="synthetic":
        row["probe_pass"]=bool(row["sample"]=="passed" and row["action"]==row["expected_action"]
                               and row["reference_hit"] is not False)
    db.execute("INSERT OR IGNORE INTO events(id,traffic,started,payload) VALUES(?,?,?,?)",
               (row["trace_id"],row["traffic"],row["started"],json.dumps(row,allow_nan=False)))
    if row["traffic"]=="synthetic":
        # A repeated run of the same probe cannot inflate the daily denominator.
        day=row["started"][:10]
        latest={}
        for (payload,) in db.execute("SELECT payload FROM events WHERE traffic='synthetic' AND started LIKE ? ORDER BY started", (day+"%",)):
            example=json.loads(payload)
            if "probe_pass" in example:
                latest[example["probe"]]=example["probe_pass"]
        db.execute("INSERT OR REPLACE INTO daily VALUES(?,?,?)",(day,sum(latest.values()),len(latest)))
        notify(db,day)
    cutoff=(datetime.now(timezone.utc)-timedelta(days=CFG["retention_days"])).isoformat()
    db.execute("DELETE FROM events WHERE started<?",(cutoff,))


def consume():
    while True:
        p,row=work.get()
        try:
            with database(p) as db:
                store(db,row)
        except Exception:
            lost["write"]+=1
        finally:
            work.task_done()


def submit(row):
    global worker
    try:
        with lock:
            if worker is None or not worker.is_alive():
                worker=threading.Thread(target=consume,name="pl82-monitor",daemon=True)
                worker.start()
        work.put_nowait((path(),row))
    except Exception:
        lost["enqueue"]+=1


atexit.register(work.join)


def percentile(values,q):
    if not values:
        return None
    values=sorted(values)
    pos=(len(values)-1)*q
    i=int(pos)
    return round(values[i]+(values[min(i+1,len(values)-1)]-values[i])*(pos-i),2)


def metrics(rows):
    spans=defaultdict(list)
    models=Counter()
    attempts=[]
    turns=[]
    for r in rows:
        turns.extend(r["turns"])
        for s in r["spans"]:
            spans[s["name"]].append(s["ms"])
            if s["name"]=="retrieve":
                attempts.append(s)
            if s.get("model"):
                models[s["model"]]+=1
    times=[r["total_ms"] for r in rows]
    required=[t for t in turns if t["required"]]
    probes=[r for r in rows if r.get("reference_hit") is not None]
    retrieved=[r for r in rows if r["candidates"]]
    kept=sum(bool({i["id"] for i in r["candidates"]}&{u["id"] for u in r["citations"]}) for r in retrieved)
    corrected=[t for t in turns if "hops" in t]
    return dict(n=len(rows),corrective_turns=len(corrected),
        hops=sum(t["hops"] for t in corrected),recovered=sum(t["recovered"] for t in corrected),
        verified_claims=sum(t["verified_claims"] for t in corrected),
        source_fallbacks=sum(t["source_fallback"] for t in corrected),
        stops=dict(Counter(t["stop"] for t in corrected)),p50=percentile(times,.5),p95=percentile(times,.95),p99=percentile(times,.99),
        probe_pass=sum(bool(r.get("probe_pass")) for r in rows),
        fallbacks=sum(r["action"]=="insufficient" or any(s.get("decision")=="fallback"
                      for s in r["spans"]) for r in rows),
        errors=sum(r["action"] in {"error","failed","cancelled","busy"} for r in rows),
        actions=dict(Counter(r["action"] for r in rows)),samples=dict(Counter(r["sample"] for r in rows)),
        attempts=len(attempts),empty=sum(s["empty"] for s in attempts),required=len(required),
        unchecked=sum(not t["checked"] for t in required),retries=sum(t["retries"] for t in turns),
        missing_links=sum(t["verification"]=="missing" for t in turns),
        verification_failures=sum(t["verification"] in {"missing","failed"} for t in turns),
        incomplete=sum(r["incomplete"] or r["truncated"] for r in rows),
        unresolved=sum(s.get("unresolved",0) for r in rows for s in r["spans"]),
        matched=kept,ranked=len(retrieved),known=len(probes),hits=sum(r["reference_hit"] for r in probes),
        timings=[dict(stage=k,n=len(v),p50_ms=percentile(v,.5),p95_ms=percentile(v,.95))
                 for k,v in sorted(spans.items())],
        models=dict(models),external_usd=sum(r["cost"] for r in rows),
        tokens={k:dict(total=sum(r[k] or 0 for r in rows),reported=sum(r[k] is not None for r in rows))
                for k in ("input_tokens","output_tokens","image_tokens")})


def overview(traffic):
    now=datetime.now(timezone.utc)
    try:
        with database() as db:
            notify(db,now.date().isoformat())
            events=db.execute("""SELECT payload,sent,attempts FROM events WHERE traffic=?
                AND started>=? ORDER BY started DESC LIMIT 1000""",
                (traffic,(now-timedelta(days=CFG["retention_days"])).isoformat())).fetchall()
            probe_days=db.execute("SELECT day,good,n FROM daily ORDER BY day DESC LIMIT 14").fetchall()
            alerts=db.execute("SELECT * FROM alerts ORDER BY day DESC LIMIT 10").fetchall()
    except (OSError,ValueError,sqlite3.Error):
        return {"available":False}
    rows=[json.loads(e[0]) for e in events]
    recent=[{k:r[k] for k in ("trace_id","started","route","action","total_ms","verification_status",
                             "grader_score","sample","spans","turns")} for r in rows[:30]]
    routes=defaultdict(list)
    days=defaultdict(list)
    for r in rows:
        routes[r["route"]].append(r)
        days[r["started"][:10]].append(r)
    pending=[r["started"] for r,(_,sent,_) in zip(rows,events) if not sent]
    return dict(available=True,traffic=traffic,metrics=metrics(rows),recent=recent,
        by_route={k:metrics(v) for k,v in routes.items()},daily={k:metrics(v) for k,v in days.items()},
        probe_days=[dict(day=d,passed=g,n=n,state=("open" if d==now.date().isoformat() else
            "unknown" if n<CFG["minimum_probes"] else "low" if g/n<CFG["quality_floor"] else "healthy"))
            for d,g,n in probe_days],
        alerts=[dict(day=d,state=s,rate=r,n=n) for d,s,r,n in alerts],
        rpm=sum(r["started"]>=(now-timedelta(minutes=1)).isoformat() for r in rows),
        pending=len(pending),retrying=sum(bool(a and not s) for _,s,a in events),dropped=sum(lost.values()),
        lag_s=int((now-datetime.fromisoformat(min(pending))).total_seconds()) if pending else None)
