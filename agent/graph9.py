"""V9 bounded retrieval workflow. The V8 workflow stays executable for paired runs."""
import json
from agent import observe82
from pathlib import Path
import re
import time

from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from agent import graph8 as old, tools8 as t, recovery9 as recovery, verify9
from retrieval.clauses import parts
from agent import evidence92

CONFIG=json.loads(Path("config/v9.json").read_text())
if (CONFIG["lower"],CONFIG["upper"],CONFIG["snapshot"])!=(old.LOW,old.HIGH,t.live.snap):
    raise ValueError("Review the baseline thresholds and snapshot before enabling V9")
if not 1<=CONFIG["max_hops"]<=3 or CONFIG["deadline_ms"]<=0:
    raise ValueError("Invalid correction limits")


class State(old.State,total=False):
    budget:int
    deadline:float
    mode:str
    query:str
    seen:set
    visited:set
    fresh:int
    stop:str
    follow:dict
    anchors:list
    linked:list
    rank_rounds:list


def route(s):
    result=old.route(s)
    # Life-policy exclusions and conditions also apply to these topics, even
    # when the question never uses the words "coverage" or "benefit".
    if s["settings"].get("_v91") and re.search(
            r"\b(?:suicide|self[- ]inflicted|loans?|foreclosure|surrender|lapse|revival)\b",s["q"],re.I):
        result["coverage"]=True
    if result["route"]=="visual" and not s["visual"] and recovery.term(s["q"]):
        result.update(route="hybrid",path="hybrid")
    result.update(seen=set(),visited=set(),mode="initial",query=s["q"],anchors=[],stop="policy_guard")
    return result


def retrieve(s):
    mode=s["mode"]
    started=time.perf_counter()
    out=dict(evidence=[],ranking=[],payload={},screen=[],error="",tools=[*s["tools"],s["path"]])
    try:
        if started>=s["deadline"]:
            out.update(error="deadline")
        elif mode=="rewrite":
            out.update(recovery.recover(s))
        elif mode=="linked":
            extra=s["linked"]
            out.update(evidence=s["anchors"]+extra,ranking=list(dict.fromkeys(
                s["ranking"]+[r["id"] for r in extra])),payload=s["payload"].copy(),
                tools=[*s["tools"],"linked_clauses"])
        elif mode=="duration_rule":
            out.update(recovery.duration(s) or {})
        else:
            # Retry is controlled here. V8's own term-stripping rewrite is disabled.
            out.update(old.retrieve(dict(s,retry=0)))
            if s["settings"].get("_v92"):
                if s["path"]=="hybrid" and s["route"]=="hybrid":
                    evidence92.anchor(s,out)
                if s["path"]=="visual":
                    evidence92.visual(s,out)
    except PermissionError:
        raise
    except old.ERRORS as exc:
        out["error"]=type(exc).__name__
    ids={r["id"] for r in out["evidence"]}
    if s["settings"].get("_v91"):
        out["rank_rounds"]=[*s.get("rank_rounds",[]),
                            dict(path=s["path"],mode=mode,ids=list(out["ranking"]))]
    out["fresh"]=len(ids-s["seen"])
    out["seen"]=s["seen"]|ids
    out["visited"]=s["visited"]|{(s["path"],mode,s["query"])}
    out["payload"]["tool_ms"]=t.assistant.elapsed(started)
    return out


def follow_up(s,linked,complete):
    """Return the next tool and its reason. Never change the edition, clause or ACL."""
    q=s["q"]
    route=s["route"]
    if s["request"].clause:
        return None
    if route=="duration" and not complete and s["mode"]=="initial":
        return ("duration","duration_rule",q)
    if s["settings"].get("_v92") and (s["payload"].get("anchor") or
            s["path"]=="visual" and evidence92.axes(q)):
        return None
    if route=="hybrid" and s["path"]=="hybrid":
        # A cross-reference is a dependency on the first result, not another blind search.
        if s["mode"]!="linked" and s["evidence"] and not recovery.term(q) and (
            re.search(r"\b(?:portability|exceptions?|continuous|endorsement|waivers?|enhancement)\b",q,re.I)
            or any(t.LINK.search(r["text"]) for r in s["evidence"]) and s["coverage"]):
            linked.extend(recovery.local_context(s))
            if linked:
                return ("hybrid","linked",q)
        if not complete and s["mode"]=="initial":
            query=recovery.rewrite(q)
            if query!=q:
                return ("hybrid","rewrite",query)
        if not complete and not s["text_only"] and re.search(
                r"\b(?:percentage|amount|charges?|rate|limit|printed)\b",q,re.I):
            return ("visual","alternate",q)
    if route=="visual" and not complete and s["mode"]=="initial" and not s["visual"]:
        # A text fallback can only supply leads. It cannot substantiate a cell.
        return ("hybrid","alternate",q)
    return None


def grade(s):
    base=old.grade(s)
    h=base["history"][-1]
    q=s["q"]
    evidence=s["evidence"]
    score=h["score"]
    reason=h["reason"]
    blocked=(s["route"]=="aggregate" or bool(t.DIRECT.search(q)) or
             s["coverage"] and not s["checks"] or s["payload"].get("reader")=="Unverified table layout"
             or s["path"]=="hybrid" and s["route"]!="hybrid")
    if (s["settings"].get("_v92") and s["route"]==s["path"]=="visual"
        and evidence92.axes(q) and evidence and not s["error"] and s["checks"]
        and s["payload"].get("status")=="answer" and "unique row and header" in s["payload"]["method"]):
        blocked,score,reason=False,1.0,"Exact table quotation only"
    if s["path"] in ("hybrid","duration") and recovery.conflict(evidence):
        blocked=True
        reason="Conflicting time rules"
    if not blocked and s["path"]=="hybrid" and not s["error"]:
        target=recovery.term(q)
        if target and len(parts(q))==1:
            exact=any(recovery.defines(target,r["text"]) for r in evidence)
            score=1.0 if exact else min(score,.49)
            reason="Verified definition heading" if exact else "Definition heading missing"
        elif s["mode"]=="linked":
            score=max(score,s["history"][-1]["score"])
            reason="Checked linked restrictions and exceptions"
            if s["route"]=="hybrid" and all(any(t.support(part,r["text"])>=old.HIGH
                       for r in evidence) for part in parts(q)):
                score=max(score,old.HIGH)
        # A generic topic match cannot stand in for a requested exception.
        for word in ("portability","enhancement","endorsement","waiver"):
            if re.search(r"\b"+word+r"\b",q,re.I) and not any(
                    word in r["text"].lower() for r in evidence):
                score=min(score,.49)
                reason="Missing requested condition"
    if not blocked and s["settings"].get("_v92") and s["payload"].get("anchor") and evidence:
        score,reason=1.0,s["payload"]["anchor"]
    grade_name="blocked" if blocked else "incorrect" if score<old.LOW else "ambiguous" if score<old.HIGH else "correct"
    complete=grade_name=="correct" and bool(evidence) and not s["error"]
    linked=[]
    nxt=None if blocked or s["budget"]==1 and complete else follow_up(s,linked,complete)
    stop="sufficient" if complete else "weak_evidence"
    if blocked:
        stop="conflict" if reason=="Conflicting time rules" else "policy_guard"
    elif time.perf_counter()>=s["deadline"] or s["error"]=="deadline":
        stop="deadline"
    elif s["retry"] and not s["fresh"] and s["mode"]!="alternate" and not complete and not nxt:
        stop="no_progress"
    elif nxt in s["visited"]:
        stop="cycle"
    elif nxt and len(s["history"])+1>=s["budget"]:
        stop="budget"
    elif nxt:
        stop="continue"
    action="retry" if stop=="continue" else "answer" if stop=="sufficient" else "abstain"
    h.update(hop=len(s["history"])+1,mode=s["mode"],grade=grade_name,score=score,
             reason=reason,action=action,stop=stop,new_sources=s["fresh"])
    return dict(linked=linked,history=base["history"],reason=reason,action=action,stop=stop,
                follow=dict(path=nxt[0],mode=nxt[1],query=nxt[2]) if nxt else {})


def retry(s):
    return dict(**s["follow"],retry=s["retry"]+1,anchors=s["evidence"])


def finish(s):
    # Generate only once after all checks. Use the existing refusal and abstention copy.
    a=old.finish(dict(s,settings={"generator":"quotes"}))["answer"]
    stop=s["stop"]
    cites=[]
    if a["status"]=="answer":
        started=time.perf_counter()
        try:
            cites=verify9.grounded(s,a)
            if not cites or time.perf_counter()>=s["deadline"]:
                raise ValueError("No verified answer within budget")
        except (PermissionError,TypeError,*old.ERRORS):
            stop="deadline" if time.perf_counter()>=s["deadline"] else "verification_failed"
            a.update(status="abstain",message="I could not verify this answer against the selected edition.",
                     primary=[],related={"exclusion":[]})
            a.pop("visual",None)
            cites=[]
        observe82.stage("citation_check",started,count=len(cites))
    if a.get("source_fallback"):
        stop="verification_failed"
    if stop=="conflict":
        a["message"]="I found conflicting durations. Check the applicable clause and any endorsements."
    elif a["status"]=="abstain" and s["route"]=="duration":
        a["message"]="I need a single verified time rule and its conditions. Check the payment frequency, elapsed period and any changes in the schedule."
    if s["settings"].get("_v92"):
        evidence92.clarify(s,a)
        if s.get("checks") and a["status"] in ("answer","abstain"):
            a["restriction_groups"]=evidence92.groups(s,a)
            if a["history"]:
                a["history"][-1]["restriction_groups"]=a["restriction_groups"]
    history=a["history"]
    if s["settings"].get("_v91"):
        rounds=s.get("rank_rounds",[])
        a.update(rank_rounds=rounds,first_ranking=rounds[0]["ids"] if rounds else [],
                 final_ranking=list(a["ranking"]))
        # Retain the last text search for diagnosis only, after deciding whether to abstain.
        if s["route"]=="hybrid" and not a["ranking"]:
            a["ranking"]=next((r["ids"] for r in reversed(rounds)
                               if r["path"]=="hybrid" and r["ids"]),[])
        if history:
            history[-1]["sentence_citations"]=cites
        if a["status"]=="abstain" and s["path"]=="visual" and stop=="weak_evidence":
            a["message"]="I couldn't verify a table entry. Specify the plan tier, benefit and sum insured shown on the schedule."
            if a.get("visual"):
                a["visual"]["message"]=a["message"]
    if history:
        history[-1].update(stop=stop,action=a["status"],verified_claims=len(cites),
                           source_fallback=bool(a.get("source_fallback")))
    a.update(correction=dict(hops=len(history),budget=s["budget"],stop=stop,
             recovered=len(history)>1 and a["status"]=="answer" and history[0]["grade"]!="correct"),
             sentence_citations=cites)
    return dict(answer=a)


graph=StateGraph(State)
for name,node in (("route_input",route),("retrieve",retrieve),("inspect",old.check),
                  ("grade",grade),("retry_query",retry),("finish",finish)):
    graph.add_node(name,node)
graph.add_edge(START,"route_input")
graph.add_conditional_edges("route_input",lambda s:"finish" if s["route"] in
                            ("personal","clarify","refuse") else "retrieve")
graph.add_edge("retrieve","inspect")
graph.add_edge("inspect","grade")
graph.add_conditional_edges("grade",lambda s:"retry_query" if s["action"]=="retry" else "finish")
graph.add_edge("retry_query","retrieve")
graph.add_edge("finish",END)
workflow=graph.compile()


def run(question,policy="",*,allowed=None,visual=False,text_only=False,clause="",settings=None,single=False):
    start=time.perf_counter()
    q=question.strip()
    if not 2<=len(q)<=800:
        raise ValueError("Invalid question length")
    scope=t.Access(allowed=frozenset(allowed if allowed is not None else ([policy] if policy else [])),
                   snapshot=CONFIG["snapshot"])
    req=t.Request(question=q,policy=policy,clause=clause) if policy else None
    with tracing_context(enabled=False):
        state=workflow.invoke(dict(q=q,scope=scope,request=req,visual=visual,text_only=text_only,
            settings=settings or {},budget=1 if single else CONFIG["max_hops"],
            deadline=start+CONFIG["deadline_ms"]/1000),{"recursion_limit":20})
    return dict(state["answer"],ms=t.assistant.elapsed(start),snapshot=scope.snapshot,
                thresholds=[old.LOW,old.HIGH])


class ServerGraph:
    """Only the server opts in. Historical replay calls retain the original implementation."""
    classify=staticmethod(old.classify)

    @staticmethod
    def run(*args,settings=None,**kwargs):
        cfg=dict(settings or {})
        enabled=cfg.pop("_corrective",False)
        engine=run if enabled else old.run
        return engine(*args,settings=cfg,**kwargs)


def install():
    # Bind only the Automatic adapter's module reference. Never patch graph8.run or V8.1 files.
    from agent import automatic8
    automatic8.graph8=ServerGraph
