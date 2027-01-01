"""One redacted trace per request. Never serialize arbitrary application objects."""
from contextvars import ContextVar
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import time
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.tracers.context import register_configure_hook

CFG=json.loads(Path("config/v82.json").read_text())
ROOT=Path(".runtime/v82")
RELEASE=json.loads(Path("config/v92.json").read_text())
CURRENT=ContextVar("pl82_request",default=None)
PROBE=ContextVar("pl82_probe",default=None)  # Set only by the offline driver, never a request header.
ROUTES={"hybrid","duration","visual","aggregate","sql","personal","clarify","refuse",
        "baseline","social","pdf","manual","comparison","other"}
ACTIONS={"answer","abstain","refuse","clarify","failed","insufficient","cancelled","error","busy","partial"}
NODES={"route_input","retrieve","inspect","grade","retry_query","finish"}
REDACTED="[redacted]"


def number(x):
    return round(float(x),6) if isinstance(x,(float,int)) and math.isfinite(x) else None


def alias(key):
    # Hash even "internal" identifiers. Upload filenames and user strings cannot be IDs.
    return sha256(str(key).encode()).hexdigest()[:20]


def source(u):
    ref=dict(id=alias(u["id"]),edition=alias(u["policy"]))
    for field in ("page","row","col"):
        if type(u.get(field)) is int:
            ref[field]=u[field]
    return ref


def stage(name,start,**values):
    trace=CURRENT.get()
    if trace is None:
        return
    part=dict(name=name,offset_ms=round((start-trace.start)*1000,3),
              ms=round((time.perf_counter()-start)*1000,3),cost=0.0,**values)
    if len(trace.row["spans"])<256:
        trace.row["spans"].append(part)
    else:
        trace.row["truncated"]=True


def ranking(stage_name,ids,scores,start):
    trace=CURRENT.get()
    if trace is None:
        return
    try:
        pairs=[dict(stage=stage_name,id=alias(i),score=number(v)) for i,v in zip(ids,scores)]
        key="reranked" if stage_name=="tinybert" else "candidates"
        dest=trace.row[key]
        dest.extend(pairs[:max(0,200-len(dest))])
        stage(stage_name,start,count=len(pairs))
    except Exception:
        trace.row["incomplete"]=True


def generation(start,model,data,verifier):
    t=CURRENT.get()
    if t is None:
        return
    counts={}
    for key,field in (("input_tokens","prompt_eval_count"),("output_tokens","eval_count")):
        value=data.get(field)
        counts[key]=value if type(value) is int and value>=0 else None
    tag=model if model=="qwen2.5:3b" else "local-model"
    stage("verification" if verifier else "generation",start,model=tag,**counts)
    t.row["model_id"]=tag


def chat_result(status,route):
    t=CURRENT.get()
    if t:
        if status in ACTIONS:
            t.row["action"]=status
        if not t.row["turns"]:
            t.row["route"]=route if route in ROUTES else "other"


class Trace(BaseCallbackHandler):
    """LangGraph callbacks are scoped to the active request, including to_thread."""
    run_inline=True

    def __init__(self,path):
        self.start=time.perf_counter()
        self.active={}
        self.row=dict(trace_id=uuid4().hex,started=datetime.now(timezone.utc).isoformat(),
            endpoint=path,traffic="live",user_role="anonymous",query=REDACTED,rewritten_query=None,
            schema=CFG["schema"],snapshot=CFG["snapshot"],version=RELEASE["version"] if os.getenv("POLICY_CORRECTIVE","1")!="0" else CFG["version"],
            retriever_config_version="v8-"+CFG["baseline"],prompt_version="v8-"+CFG["baseline"],
            route="other",action="error",answer=REDACTED,candidates=[],reranked=[],citations=[],
            verification_status="unassessed",grader_score=None,model_id=None,cost=0.0,
            cost_basis="external_api_usd",spans=[],turns=[],incomplete=False,truncated=False)
        probe=PROBE.get()
        if probe:
            self.row.update(traffic="synthetic",probe=probe["id"],query=probe["question"],
                            user_role="synthetic",group=probe["group"])

    def on_chain_start(self,serialized,inputs,*,run_id,name=None,**kwargs):
        if name in NODES:
            self.active[run_id]=(name,time.perf_counter())

    def on_chain_error(self,error,*,run_id,**kwargs):
        if run_id in self.active:
            name,start=self.active.pop(run_id)
            stage(name,start,error=True)

    def on_chain_end(self,outputs,*,run_id,**kwargs):
        if run_id not in self.active:
            return
        name,start=self.active.pop(run_id)
        try:
            self.capture(name,start,outputs)
        except Exception:
            self.row["incomplete"]=True

    def capture(self,name,start,out):
        r=self.row
        if name=="route_input":
            route=out["route"] if out["route"] in ROUTES else "other"
            r["route"]=route
            stage(name,start,route=route,coverage=bool(out["coverage"]))
        elif name=="retrieve":
            obj=out.get("payload",{})
            hits=out.get("ranking",[])
            stage(name,start,count=len(hits or out["evidence"]),empty=not (hits or out["evidence"]),
                  error=bool(out.get("error")),pages=[p for p in obj.get("pages",[]) if type(p) is int])
            if hits and not any(s["name"]=="rrf" and s["offset_ms"]>=(start-self.start)*1000-.01 for s in r["spans"]):
                # Cache returns ordered IDs only. Never invent a reranker logit.
                r["candidates"].extend(dict(id=alias(i),score=None,stage="cached_rank") for i in hits[:10])
        elif name=="inspect":
            checks=out.get("checks",[])
            stage(name,start,editions=len(checks),searched=sum(c["searched"] for c in checks),
                  related=sum(c.get("count",len(c.get("exclusions",[]))) for c in checks),
                  unresolved=sum(len(c.get("unresolved",[])) for c in checks))
        elif name=="grade":
            h=out["history"][-1]
            r["grader_score"]=number(h["score"])
            detail={}
            if h.get("mode") in {"initial","rewrite","duration_rule","alternate","linked"}:
                detail.update(mode=h["mode"],hop=number(h.get("hop")),new_sources=number(h.get("new_sources")))
                if h.get("grade") in {"blocked","incorrect","ambiguous","correct"}:
                    detail["grade"]=h["grade"]
            stage(name,start,score=r["grader_score"],**detail,decision=h["action"] if h["action"] in
                  {"retry","answer","abstain","fallback"} else "other")
        elif name=="retry_query":
            r["rewritten_query"]=REDACTED
            stage(name,start)
        elif name=="finish":
            a=out["answer"]
            refs=[source(u) for u in a["primary"]]
            checks=a["checks"]
            required=a["coverage"] and bool(a["history"])
            action=a["status"] if a["status"] in ACTIONS else "error"
            # Structural evidence only. This is never a claim of human faithfulness.
            valid=bool(refs) and all(u["id"].startswith(u["policy"]+":") and
                u.get("pdf")==f"/api/pdf/{u['policy']}#page={u['page']}" for u in a["primary"])
            status=("linked" if valid else "missing") if action=="answer" else "unassessed"
            if action=="insufficient":
                status="failed"
            exclusions=[e for check in checks for e in check.get("exclusions",[])]
            turn=dict(route=r["route"],action=action,required=bool(required),
                checked=bool(checks) and all(c["searched"]>0 for c in checks),
                cited=len(refs),verification=status,retries=max(0,len(a["history"])-1),
                verbatim_exclusions=sum(bool(e.get("text")) and e["text"] in a["message"] for e in exclusions))
            result=a.get("correction")
            if result:
                stop=result.get("stop")
                allowed={"sufficient","weak_evidence","policy_guard","deadline","cycle","budget",
                         "no_progress","verification_failed","conflict"}
                turn.update(hops=len(a["history"]),stop=stop if stop in allowed else "other",
                            recovered=bool(result.get("recovered")),verified_claims=len(a["sentence_citations"]),
                            source_fallback=bool(a.get("source_fallback")))
            r["turns"].append(turn)
            r["action"]=action
            r["verification_status"]=status
            r["citations"].extend(refs)
            stage(name,start,**turn)

    def complete(self):
        r=self.row
        r["total_ms"]=round((time.perf_counter()-self.start)*1000,3)
        r["latency_ms_per_span"]=[s["ms"] for s in r["spans"]]
        for key in ("input_tokens","output_tokens","image_tokens"):
            counts=[s[key] for s in r["spans"] if s.get(key) is not None]
            r[key]=sum(counts) if counts else None
        probe=PROBE.get()
        if probe and r["traffic"]=="synthetic":
            page=probe.get("page")
            r["expected_action"]=probe["expected"]
            r["reference_hit"]=None if page is None else any(
                c["edition"]==alias(probe["policy"]) and c.get("page")==page for c in r["citations"])
            # Export a structured outcome, never raw policy text or model completions.
            r["answer"]=dict(action=r["action"],linked_sources=len(r["citations"]))
        if self.active:
            r["incomplete"]=True
        return r


register_configure_hook(CURRENT,True)


class Observe:
    def __init__(self,app):
        self.app=app

    async def __call__(self,scope,receive,send):
        path=scope.get("path")
        if (scope["type"]!="http" or scope.get("method")!="POST" or path not in
            ("/ask","/api/ask","/api/converse") or os.getenv("POLICY_OBSERVE","1")=="0"):
            return await self.app(scope,receive,send)
        from agent import monitor82
        trace=Trace(path)
        token=CURRENT.set(trace)
        finished=False
        async def relay(message):
            nonlocal finished
            if message["type"]=="http.response.start":
                trace.row["http_status"]=message["status"]
                message.setdefault("headers",[]).append((b"x-trace-id",trace.row["trace_id"].encode()))
            await send(message)
            if message["type"]=="http.response.body" and not message.get("more_body"):
                finished=True
        try:
            await self.app(scope,receive,relay)
        except Exception:
            trace.row["action"]="error"
            raise
        finally:
            if not finished and trace.row.get("http_status")==200:
                trace.row["action"]="cancelled"
            if trace.row.get("http_status",500)>=400:
                trace.row["action"]="error"
            try:
                if not trace.row["spans"]:
                    stage("response",trace.start)
                monitor82.submit(trace.complete())
            except Exception:
                monitor82.lost["capture"]+=1
            finally:
                CURRENT.reset(token)

def install_tools():
    # Keep the V8.1 replay sources byte-identical. Wrap only this server's tool
    # boundaries, without changing arguments, outputs or exceptions.
    from functools import wraps
    from agent import visual7,tools8

    def instrument(module,name,label):
        fn=getattr(module,name)
        if getattr(fn,"_pl82",False):
            return
        @wraps(fn)
        def run(*args,**kwargs):
            trace=CURRENT.get()
            if trace is None:
                return fn(*args,**kwargs)
            kind=label
            if name=="worker":
                kind="colpali" if args[0]=="query" else "vision"
            start=time.perf_counter()
            try:
                result=fn(*args,**kwargs)
            except Exception:
                stage(kind,start,error=True)
                raise
            try:
                if kind=="colpali":
                    policy=args[1]["policy"]
                    ranking(kind,[f"{policy}:page:{p}" for p,_ in result],[score for _,score in result],start)
                elif kind=="vision":
                    stage(kind,start,model="SmolVLM",image_tokens=number(result.get("image_tokens")))
                else:
                    stage(kind,start)
            except Exception:
                trace.row["incomplete"]=True
            return result
        run._pl82=True
        setattr(module,name,run)
    for name in ("table","daily","elapsed","hybrid"):
        instrument(tools8,name,name)
    instrument(visual7,"worker","visual")
    instrument(visual7,"evidence","region_selection")
