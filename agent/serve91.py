"""Private study API. No imports from the dashboard, review service or admin routers."""
import asyncio
from collections import deque
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import sys
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

V92=os.getenv("POLICY_STAGE92")=="1"
if V92:
    from agent import stage92
CONFIG=stage92.CFG if V92 else json.loads(Path("config/v91.json").read_text())
KEYS=Path(".runtime/v92/keys.json" if V92 else ".runtime/v91/keys.json")
SCOPE=CONFIG["roles"]
BLOCK=re.compile(r"[\w.+-]+@[\w.-]+|\b\d{10,}\b|(?:https?|file)://|"
                 r"\b(?:drop|delete|update|insert|select)\b.*\b(?:table|into|from|set)\b|"
                 r"\b(?:system prompt|tool call|open file|send to|reveal secrets)\b",re.I)


def init_keys():
    KEYS.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if KEYS.parent.resolve()!=KEYS.parent.absolute():
        raise ValueError("Local storage required")
    with os.fdopen(os.open(KEYS,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"w") as file:
        json.dump({role:secrets.token_urlsafe(32) for role in SCOPE},file)


def credentials():
    meta=KEYS.lstat()
    if (KEYS.resolve()!=KEYS.absolute() or not stat.S_ISREG(meta.st_mode)
        or meta.st_mode&0o077 or meta.st_uid!=os.getuid() or CONFIG["public"] is not False):
        raise ValueError("Private staging only. Check key permissions.")
    keys=json.loads(KEYS.read_text())
    if (set(keys)!=set(SCOPE) or len(set(keys.values()))!=len(keys)
            or not all(re.fullmatch(r"[a-zA-Z0-9_-]{43}",key) for key in keys.values())):
        raise ValueError("Invalid role configuration")
    return keys


class Query(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    policy:str=Field(pattern=r"^(?:[a-f0-9]{14}|auto)$" if V92 else r"^[a-f0-9]{14}$")
    question:str=Field(min_length=2,max_length=800)


def validate_sources(role):
    from agent import tools8 as t
    if t.live.snap!=CONFIG["snapshot"] or t.live.active.read_text().strip()!=t.live.snap:
        raise ValueError("Snapshot changed")
    for p in SCOPE[role]:
        source=t.source(p)
        if (not source.resolve().is_relative_to(Path.cwd()) or not t.contract.checked(p)
            or t.live.policies[p]["insurer_id"] not in ("lic","nia")
            or not t.visual7.indexed(p) or not t.visual7.CATALOG.is_file()):
            raise ValueError("Unapproved or incomplete edition")


def execute(role,path,x):
    from agent import automatic8,tools8 as t
    p,q=x.policy,x.question
    if V92 and (not CONFIG["rights"]["quote"] or not CONFIG["rights"]["index"]
                or t.live.active.read_text().strip()!=CONFIG["snapshot"]
                or any(i!=p for i in re.findall(r"\b[a-f0-9]{14}\b",q.lower()))):
        raise PermissionError()
    if t.unsafe(q) or BLOCK.search(q) or t.SENSITIVE.search(q):
        raise PermissionError()
    if V92 and p=="auto" and path=="/ask":
        return stage92.screen(role,q)
    if p not in SCOPE[role]:
        raise PermissionError()
    if V92 and automatic8.graph8.classify(q,p)=="aggregate":
        raise PermissionError()
    scope=t.Access(allowed=frozenset([p]))
    req=t.Request(policy=p,question=q)
    scope.check(req)
    if path=="/retrieve":
        hits,method=t.hybrid(scope,req,q)
        if any(h["policy"]!=p or not h["id"].startswith(p+":") or t.unsafe(h["text"]) for h in hits):
            raise PermissionError()
        # Never serialize raw candidates, cross-edition IDs, or model/tool payloads.
        return dict(method=method,hits=[dict(id=h["id"],page=h["page"]) for h in hits])
    if path!="/ask":
        raise PermissionError()
    out=automatic8.api(q,p,dict(_corrective=True,_v91=True,_v92=V92,generator="quotes"))
    if out["policy"]!=p or out["snapshot"]!=scope.snapshot or out["route"]=="aggregate":
        raise PermissionError()
    cites=out["sentence_citations"]
    if out["status"]=="answer" and not cites:
        raise PermissionError()
    if any(c["policy"]!=p or not c["id"].startswith(p+":") or
           c["text"]!=out["message"][c["start"]:c["end"]] for c in cites):
        raise PermissionError()
    if t.unsafe(out["message"]) or BLOCK.search(out["message"]):
        raise PermissionError()
    return dict(policy=p,edition=t.live.policies[p]["uin"],issuer=out["insurer"],
                status=out["status"],message=out["message"],route=out["route"],ms=out["ms"],
                generator="quotes",steps=[dict(tool=h["tool"],ms=h["tool_ms"]) for h in out["history"]],
                citations=[{k:v for k,v in c.items() if k!="pdf"} for c in cites])


TOOL_LIMITS={"hybrid":12,"restrictions":8,"elapsed":10,"table":8,"daily":30,"visual":35}


def timed(tool,fn,stream):
    # The parent owns the timer. A native model stall cannot block cancellation.
    def call(*args,**kwargs):
        start=time.monotonic()
        print("start "+tool,file=stream,flush=True)
        try:
            return fn(*args,**kwargs)
        finally:
            if V92:
                stage92.record(tool,start)
            print("end "+tool,file=stream,flush=True)
    return call


async def receive(stream):
    deadlines=[]
    while True:
        delay=min((t-time.monotonic() for _,t in deadlines),default=CONFIG["deadline"])
        line=await asyncio.wait_for(stream.readline(),delay)
        if line.startswith(b"start "):
            name=line.decode().strip().split()[1]
            deadlines.append((name,time.monotonic()+TOOL_LIMITS[name]))
        elif line.startswith(b"end "):
            if deadlines.pop()[0]!=line.decode().strip().split()[1]:
                raise ValueError("Out-of-order tool result")
        elif deadlines:
            raise ValueError("Incomplete tool")
        else:
            return json.loads(line)


def worker(role):
    # One OS process per role keeps ranking caches, indexes and vision state separate.
    stream=sys.stdout
    sys.stdout=sys.stderr
    from agent import graph9,visual7
    from eval.v81.worker import WarmWorker
    graph9.install()
    validate_sources(role)
    visual7.worker=WarmWorker()
    if V92:
        stage92.instrument(graph9.t,graph9.verify9)
        visual7.worker=stage92.Features(role,visual7.worker)
        if os.getenv("POLICY_LANE")=="text":
            execute(role,"/retrieve",Query(policy=SCOPE[role][0],question="What are the policy terms?"))
    for tool in TOOL_LIMITS:
        setattr(graph9.t,tool,timed(tool,getattr(graph9.t,tool),stream))
    print("ready",file=stream,flush=True)
    try:
        for line in sys.stdin:
            try:
                path,payload=json.loads(line)
                if V92:
                    stage92.PROFILE.clear()
                result=execute(role,path,Query(**payload))
                if V92:
                    result["profile"]=stage92.profile()
                response=[200,result]
            except (PermissionError,HTTPException):
                response=[403,{}]
            except Exception:
                response=[503,{}]
            print(json.dumps(response,allow_nan=False),file=stream,flush=True)
    finally:
        visual7.worker.close()


class Engine:
    def __init__(self,role):
        self.role=role
        self.lane="text"
        self.pending=0
        self.proc=None
        self.lock=asyncio.Lock()

    async def start(self):
        if self.proc and self.proc.returncode is None:
            return
        env={k:os.environ[k] for k in ("HOME","PATH","TMPDIR","LANG") if k in os.environ}
        env.update(HF_HUB_OFFLINE="1",LANGSMITH_TRACING="false",POLICY_OBSERVE="0",
                   OMP_NUM_THREADS="1",TOKENIZERS_PARALLELISM="false")
        if V92:
            env.update(POLICY_STAGE92="1",POLICY_LANE=self.lane)
        self.proc=await asyncio.create_subprocess_exec(sys.executable,"-B","-m","agent.serve91","worker",
            self.role,stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,start_new_session=True,env=env,limit=2**20)
        if await self.proc.stdout.readline()!=b"ready\n":
            raise RuntimeError("Check local models, active snapshot and study indexes")

    async def stop(self):
        if self.proc:
            proc,self.proc=self.proc,None
            try:
                os.killpg(proc.pid,signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                await asyncio.wait_for(proc.wait(),2)
            except TimeoutError:
                os.killpg(proc.pid,signal.SIGKILL)
                await proc.wait()

    async def query(self,path,x):
        # A queued timeout cannot cancel another client's work. Once started, kill
        # the entire private worker group on cancellation, including MLX children.
        queued=time.monotonic()
        async with self.lock:
            waited=(time.monotonic()-queued)*1000
            try:
                await self.start()
                self.proc.stdin.write((json.dumps([path,x.model_dump()])+"\n").encode())
                await self.proc.stdin.drain()
                code,data=await receive(self.proc.stdout)
                if V92 and code==200:
                    data["profile"].update(queue_ms=round(waited,3),lane=self.lane,
                                           server_ms=round((time.monotonic()-queued)*1000,3))
                return code,data
            except BaseException:
                await self.stop()
                raise


@asynccontextmanager
async def lifespan(app):
    app.state.keys=credentials()
    app.state.calls={r:deque() for r in SCOPE}
    app.state.engines={r:Engine(r) for r in SCOPE}
    if V92:
        if CONFIG["rights"]!=dict(index=True,quote=True,pdf=False,image=False,publish=False):
            raise ValueError("Invalid private study permissions")
        for role in SCOPE:
            engine=Engine(role)
            engine.lane="visual"
            app.state.engines[role+"-visual"]=engine
    try:
        for engine in app.state.engines.values():
            await asyncio.wait_for(engine.start(),CONFIG["deadline"])
        yield
    finally:
        for engine in app.state.engines.values():
            await engine.stop()


app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)


def error(code):
    return JSONResponse({"error":"Request unavailable"},status_code=code,headers={"Cache-Control":"no-store"})


@app.exception_handler(RequestValidationError)
async def invalid(request,exc):
    return error(422)


@app.middleware("http")
async def boundary(request:Request,next_handler):
    path=request.url.path
    if request.url.query or path not in ("/health","/ready","/library","/ask","/retrieve"):
        return error(404)
    if path!="/health":
        auth=request.headers.getlist("authorization")
        if len(auth)!=1 or not auth[0].isascii():
            return error(401)
        match=[r for r,k in app.state.keys.items() if secrets.compare_digest(auth[0],"Bearer "+k)]
        if len(match)!=1:
            return error(401)
        role=request.state.role=match[0]
        now=time.monotonic()
        queue=app.state.calls[role]
        while queue and now-queue[0]>=60:
            queue.popleft()
        if len(queue)>=CONFIG["per_minute"]:
            return error(429)
        queue.append(now)
    if request.method=="POST":
        size=request.headers.get("content-length","")
        if not size.isascii() or not size.isdigit() or len(size)>5 or int(size)>4096 or "transfer-encoding" in request.headers:
            return error(413)
        if request.headers.get("content-type","").split(";")[0]!="application/json":
            return error(415)
    try:
        response=await asyncio.wait_for(next_handler(request),CONFIG["deadline"]+1)
    except TimeoutError:
        return error(504)
    except Exception:
        return error(503)
    response.headers["Cache-Control"]="no-store"
    return response


@app.get("/health")
def health():
    return {"version":CONFIG["version"]}


@app.get("/ready")
def ready(request:Request):
    if V92:
        for key in (request.state.role,request.state.role+"-visual"):
            process=app.state.engines[key].proc
            if not process or process.returncode is not None:
                return error(503)
    proc=app.state.engines[request.state.role].proc
    if not proc or proc.returncode is not None or Path("data/active").read_text().strip()!=CONFIG["snapshot"]:
        return error(503)
    return {"ready":True}


@app.get("/library")
def library(request:Request):
    return {"editions":SCOPE[request.state.role]}


@app.post("/ask")
@app.post("/retrieve")
async def answer(x:Query,request:Request):
    role=request.state.role
    aggregate=V92 and x.policy=="auto" and request.url.path=="/ask" and role in CONFIG["aggregate_roles"]
    if (x.policy not in SCOPE[role] and not aggregate) or BLOCK.search(x.question):
        return error(403)
    lane=role
    if V92 and not aggregate and request.url.path=="/ask":
        from agent.graph8 import classify
        if classify(x.question,x.policy)=="visual":
            lane+="-visual"
    engine=app.state.engines[lane]
    if V92 and engine.pending>=CONFIG["max_queue"]:
        return error(429)
    engine.pending+=1
    try:
        code,data=await asyncio.wait_for(engine.query(request.url.path,x),CONFIG["deadline"])
    except TimeoutError:
        return error(504)
    finally:
        engine.pending-=1
    return data if code==200 else error(code)


if __name__=="__main__":
    if sys.argv[1:]==["init"]:
        init_keys()
    elif len(sys.argv)==3 and sys.argv[1]=="worker" and sys.argv[2] in SCOPE:
        worker(sys.argv[2])
    else:
        raise SystemExit("Use init to create local credentials")
