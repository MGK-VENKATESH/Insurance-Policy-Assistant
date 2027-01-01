"""Private staging extensions. Each worker is serial and owns exactly one role and lane."""
from collections import OrderedDict
import hashlib
import json
from pathlib import Path
import re
import resource
import time

PROFILE={}
CFG=json.loads(Path("config/v92.json").read_text())
MODELS=json.loads(Path("docs/v9.1/manifest.json").read_text())["models"]


def record(key,start):
    PROFILE[key]=round(PROFILE.get(key,0)+(time.monotonic()-start)*1000,3)


def instrument(tools,verify):
    original=tools.contract.retrieve
    def search(*args,**kwargs):
        result=original(*args,**kwargs)
        for key,ms in result.stages_ms.items():
            PROFILE[key]=round(PROFILE.get(key,0)+ms,3)
        PROFILE["rank_hit"]=int(result.ranking_cache_hit)
        return result
    tools.contract.retrieve=search
    grounded=verify.grounded
    def check(*args):
        start=time.monotonic()
        try:
            return grounded(*args)
        finally:
            record("verification",start)
    verify.grounded=check


class Features:
    """LRU for ranking and transcription only. Every answer rechecks the PDF and cell."""
    def __init__(self,role,worker):
        self.role=role
        self.worker=worker
        self.cache=OrderedDict()
        self.policy=None

    def __call__(self,task,payload):
        from agent import visual7 as v
        from visual.store import digest
        if task=="query":
            self.policy=payload["policy"]
        p=self.policy
        if p not in CFG["roles"][self.role] or v.SNAP!=CFG["snapshot"]:
            raise PermissionError()
        with v.connect() as db:
            pages=list(map(tuple,db.execute("SELECT page,image_sha FROM pages WHERE policy=? ORDER BY page",(p,))))
        if task=="vision":
            for file in payload["paths"]:
                path=Path(file)
                if path.parent.name!=p or digest(path)!=dict(pages)[int(path.stem)]:
                    raise PermissionError()
        elif task!="query":
            raise PermissionError()
        model=MODELS["ColPali" if task=="query" else "SmolVLM"]
        key=hashlib.sha256(json.dumps([self.role,p,v.SNAP,pages,model,task,payload],sort_keys=True).encode()).digest()
        start=time.monotonic()
        PROFILE[task+"_hit"]=int(key in self.cache)
        try:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
            data=self.worker(task,payload)
            self.cache[key]=data
            if len(self.cache)>CFG["cache_items"]:
                self.cache.popitem(last=False)
            return data
        finally:
            record("page_ranking" if task=="query" else "image_reading",start)

    def close(self):
        self.worker.close()


def screen(role,q):
    from agent import automatic8,tools8 as t,graph8
    if (role not in CFG["aggregate_roles"] or graph8.classify(q,"")!="aggregate"
        or not re.search(r"\b(day (one|1)|first day|without (a )?wait|no wait|immediate)",q,re.I)
        or any(t.assistant.scope(q)) or automatic8.UNKNOWN.search(q)):
        raise PermissionError()
    allowed=set(CFG["roles"][role])
    out=automatic8.execute(q,"",sorted(allowed),settings=dict(_corrective=True,_v91=True,_v92=True))
    rows=out.get("screen",[])
    if (out["snapshot"]!=CFG["snapshot"] or out["route"]!="aggregate" or
        len(rows)!=len(allowed) or {r["policy"] for r in rows}!=allowed or
        {c["policy"] for c in out["checks"] if c["searched"]}!=allowed):
        raise PermissionError()
    safe=[]
    for r in rows:
        p=r["policy"]
        if r["state"] not in ("no matching text","unreadable","wording needs review","no explicit day-one link"):
            raise PermissionError()
        entry=dict(policy=p,state=r["state"],exclusions_checked=True)
        if r.get("id"):
            ref=t.contract.checked(p).get(r["id"])
            if not ref or ref["policy"]!=p or not r["id"].startswith(p+":"):
                raise PermissionError()
            entry.update(id=r["id"],page=ref["page"])
        safe.append(entry)
    return dict(route="aggregate",status="abstain",screen=safe,
                message=f"Screened {len(safe)} permitted editions for day-one maternity wording and exclusions. "
                "Check the schedule, waiting periods and endorsements before drawing any conclusion.")


def profile():
    return dict(PROFILE,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
