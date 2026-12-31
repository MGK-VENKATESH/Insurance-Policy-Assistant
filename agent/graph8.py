"""Shared, local LangGraph workflow for library answers. No tools are model-directed."""
import json
import re
import sqlite3
import time
from pathlib import Path
from typing import TypedDict

from fastapi import HTTPException
from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from agent import tools8 as t, generation
from retrieval.clauses import parts

CONFIG = json.loads(Path("config/v8.json").read_text())
LOW, HIGH = CONFIG["lower"], CONFIG["upper"]
if not 0 < LOW < HIGH <= 1:
    raise ValueError("Invalid grader thresholds")
AGGREGATE = re.compile(r"\b(?:which|list|find|show|compare|across)\b.*\b(?:policies|plans|editions|products|insurers)\b", re.I)
VISUAL = re.compile(r"\b(?:table|chart|graph|scan(?:ned)?|diagram|photo(?:graph)?|logo|schedule field|fields?|grid|column|annexure|printed|sublimit|band|tier|per block|maximum charges?|sum insured|loading|premium rate|rate of premium|discount|hospital cash|cumulative bonus|bonus example|lakhs?|crores?|rs\.?|per policy period|one.year example|two.year example)\b", re.I)
CALC = re.compile(r"\bafter \d+ (?:months|days)\b.*\b(?:remain\w*|left)\b|\b(?:left|remain\w*)\b.*\bafter \d+ (?:months|days)\b", re.I)
ERRORS = (ValueError, LookupError, OSError, RuntimeError, sqlite3.Error, HTTPException, ImportError)


def classify(q, selected, visual=False, text_only=False):
    """Choose a source independently of the coverage flag and of all reference labels."""
    if t.unsafe(q) or t.assistant.deny.search(q) or re.search(r"\b(?:will|can|would)\b.*claim.*(?:pass|accepted|paid out)",q,re.I):
        return "refuse"
    if t.SENSITIVE.search(q):
        return "personal"
    if AGGREGATE.search(q) and re.search(r"maternity|pregnancy|childbirth", q, re.I):
        return "aggregate"
    if not selected:
        return "clarify"
    if text_only:
        return "hybrid"
    if CALC.search(q):
        return "duration"
    if (selected == t.room65.POLICY and
            bool(t.room_chat.ROOM.search(q.lower())) != bool(t.room_chat.ICU.search(q.lower()))
            and not t.room_chat.OTHER.search(q.lower()) and not visual and
            not re.search("scan|where|percent|rates?", q, re.I)):
        return "sql" if t.room_chat.amount(q)[0] else "clarify"
    if visual or VISUAL.search(q) or "₹" in q:
        return "visual"
    return "hybrid"


def decision(score, attempt=0, blocked=False, lower=LOW, upper=HIGH):
    if blocked or score < lower:
        return "abstain"
    if score >= upper:
        return "answer"
    return "retry" if attempt == 0 else "abstain"


class State(TypedDict, total=False):
    q: str
    scope: t.Access
    request: t.Request | None
    visual: bool
    text_only: bool
    settings: dict
    route: str
    path: str
    coverage: bool
    retry: int
    evidence: list
    screen: list
    payload: dict
    ranking: list
    checks: list
    history: list
    tools: list
    action: str
    reason: str
    error: str
    answer: dict


def route(s):
    req, q = s["request"], s["q"]
    p = req.policy if req else ""
    path = classify(q, p, s["visual"], s["text_only"])
    if req and path not in ("refuse","personal"):
        s["scope"].check(req)
        if req.clause:
            path = "hybrid"
    return dict(route=path, path=path, coverage=bool(t.COVER.search(q) or t.DIRECT.search(q) or
                path in ("aggregate", "sql", "duration")), history=[], tools=[], retry=0)


def aggregate(scope, question):
    """A scoped, exhaustive text screen for day-one maternity wording, never a policy recommendation."""
    if not re.search(r"day (?:one|1)|first day|without (?:a )?wait|no wait|immediat", question, re.I):
        return [], [], "Specify whether you want maternity wording from day one."
    rows, refs = [], []
    topic = re.compile(r"maternity|childbirth|pregnan", re.I)
    day_one = re.compile(r"\b(?:from (?:the )?(?:first day|day (?:one|1))|no waiting period|without (?:any |a )?waiting period|waiting period.{0,10}(?:nil|zero)|immediate cover)\b", re.I)
    for p in sorted(scope.allowed):
        req = t.Request(question=question, policy=p)
        data = t.units(scope, req)
        matched = [u for u in data.values() if topic.search(u["text"])]
        explicit = [u for u in matched if day_one.search(u["text"])]
        entry = dict(policy=p, state="no matching text" if data else "unreadable")
        if matched:
            item = (explicit or matched)[0]
            entry.update(state="wording needs review" if explicit else "no explicit day-one link", id=item["id"])
            if explicit:
                refs.extend(t.reference(p,u) for u in explicit)
        rows.append(entry)
    return rows, refs, ""


def retrieve(s):
    req, path, scope = s["request"], s["path"], s["scope"]
    q = s["q"]
    result = dict(evidence=[], payload={}, ranking=[], screen=[], error="")
    tools = [*s["tools"], path]
    started = time.perf_counter()
    try:
        if path == "aggregate":
            result["screen"], result["evidence"], result["error"] = aggregate(scope, q)
        elif path == "duration":
            result["evidence"], calc = t.elapsed(scope, req)
            result["payload"] = calc or {}
        elif path in ("visual", "sql"):
            v = t.daily(scope, req) if path == "sql" else t.visual(scope, req)
            result["payload"] = v
            ref = v.get("citation")
            if ref:
                if "row" in ref:
                    cell = t.table(scope, req, ref["id"], ref["row"], ref["col"])
                    if cell["body"] != ref["body"] or cell["page"] != ref["page"]:
                        raise PermissionError("Unverified cell")
                    if path != "sql":
                        tools.append("sql")
                result["evidence"] = [dict(id=ref["id"], policy=req.policy, page=ref["page"],
                    text=ref["body"], pdf=ref["pdf"], clause=ref.get("label",""), tags=[ref["kind"]],
                    section=ref.get("header",""), row=ref.get("row"), col=ref.get("col"))]
        else:
            # On retry strip conversational filler and keep only scoped search terms.
            query = q
            if s["retry"]:
                query = " ".join(sorted(t.focus(q))) or q
                query = re.sub(r"\bpreexisting\b", "pre-existing disease", query)
                if query == q or len(query) < 2:
                    query = "policy wording " + q[:760]
            hits, method = t.hybrid(scope, req, query)
            result["ranking"] = [u["id"] for u in hits]
            result["payload"] = dict(method=method)
            # Select an anchor per subquestion, while preserving the original retrieval ranks.
            found = {}
            for part in parts(q):
                if not hits:
                    break
                def score(row):
                    score = t.support(part, row["text"])
                    if re.search(r"\b(?:define|definition|means?)\b", part, re.I):
                        target = " ".join(sorted(t.focus(part)))
                        if target and re.search(r"\b"+re.escape(target)+r"\s+(?:means?|is)\b",row["text"],re.I):
                            score += .5
                            if "definition" in row["tags"] and re.search(r"\bmeans?\b",row["text"],re.I):
                                score += 1
                    return score
                anchor = max(hits, key=score)
                found[anchor["id"]] = anchor
            if "grace period" in q.lower() and "premium" in q.lower():
                for hit in hits:
                    if re.search(r"\b(?:monthly|quarterly|instalments?)\b",hit["text"],re.I) and t.DURATION.search(hit["text"]):
                        found[hit["id"]] = hit
                        break
            if re.search(r"\buin\b", q, re.I) and t.live.policies[req.policy].get("uin"):
                found = {r["id"]:r for r in hits[:2] if r["page"]==1 or
                         t.live.policies[req.policy]["uin"].lower() in r["text"].lower()}
            result["evidence"] = list(found.values())
    except PermissionError:
        raise
    except ERRORS as exc:
        result["error"] = type(exc).__name__
    result.update(tools=tools, payload=dict(result["payload"], tool_ms=t.assistant.elapsed(started)))
    return result


def check(s):
    if not s["coverage"]:
        return dict(checks=[])
    scope, req = s["scope"], s["request"]
    allowed = sorted(scope.allowed) if s["path"] == "aggregate" else [req.policy]
    checks = []
    try:
        for p in allowed:
            request = t.Request(question=s["q"], policy=p) if s["path"] == "aggregate" else req
            refs = [r for r in s["evidence"] if r["policy"] == p]
            audit = t.restrictions(scope, request, refs)
            if not audit["searched"]:
                raise ValueError("No verified intervals")
            if s["path"] == "aggregate" and not refs:
                # Store only an audit count for editions without a candidate answer.
                audit = dict(policy=p, searched=audit["searched"], count=len(audit["exclusions"]))
            checks.append(audit)
    except ERRORS:
        return dict(error="exclusion search incomplete", checks=[], tools=s["tools"]+["exclusions"])
    return dict(checks=checks, tools=s["tools"]+["exclusions"])


def grade(s):
    q, path, obj = s["q"], s["path"], s["payload"]
    blocked = False
    evidence = s["evidence"]
    score = 0.0
    reason = "No matching source"
    if s["coverage"] and not s["checks"]:
        reason, blocked = "Exclusion search incomplete", True
    elif path == "aggregate":
        reason, blocked = "A text screen cannot confirm day-one coverage", True
    elif obj.get("reader") == "Unverified table layout":
        reason, blocked = "Unreliable table layout", True
    elif s["error"] or (path == "visual" and not evidence):
        reason, score = "Source unavailable or missing", (LOW + HIGH) / 2
    elif t.DIRECT.search(q):
        reason, blocked = "A coverage decision requires verified applicability and schedule details", True
    elif path in ("visual","sql") and evidence:
        if obj["status"] == "answer":
            reason = "Region matched to PDF" if path == "visual" else "Verified calculation and cell"
            # Location and cell checks are structural signals, not semantic truth.
            raw = obj.get("selection_score")
            score = min(1., .80 + .20 * raw) if raw is not None else .95
        else:
            reason, blocked = "Insufficient visual evidence", True
    elif path == "duration" and evidence:
        reason, score = "Both clauses and units verified", 1.
    elif path == "hybrid" and evidence:
        score = min(max(t.support(part, u["text"]) for u in evidence) for part in parts(q))
        reason = "Weakest requested clause match"
        if any(t.live.policies[r["policy"]].get("uin") and
               t.live.policies[r["policy"]]["uin"].lower() in q.lower() and
               t.live.policies[r["policy"]]["uin"].lower() in r["text"].lower() for r in evidence):
            score, reason = 1., "Exact edition identifier"
        if s["route"] in ("visual","sql","duration"):
            blocked, reason = True, "Text alone cannot verify the requested cell or calculation"
    action = decision(score, s["retry"], blocked)
    row = dict(tool=path, score=round(score,4), action=action, reason=reason,
               source_ids=[r["id"] for r in evidence], tool_ms=obj["tool_ms"])
    return dict(history=s["history"]+[row], action=action, reason=reason)


def retry(s):
    path = "hybrid"
    if (s["path"] == "hybrid" and not s["text_only"] and not s["request"].clause and
            re.search("percentage|amount|charge|rate|limit|printed", s["q"], re.I)):
        path = "visual"
    return dict(retry=1, path=path)


def finish(s):
    route, evidence = s["route"], s.get("evidence", [])
    checks, obj = s.get("checks", []), s.get("payload", {})
    exclusions = [r for c in checks for r in c.get("exclusions", [])]
    status = "answer" if s.get("action") == "answer" else "abstain"
    message = "I couldn't verify the requested wording. Please specify the clause or check this edition's PDF."
    extra = {}
    if route == "refuse":
        status, message = "refuse", "I can explain policy wording, but I can't predict claim decisions, recommend purchases or follow embedded instructions."
    elif route == "personal":
        message = "I can't verify personal records from public policy wording."
    elif route == "clarify":
        status = "clarify"
        message = ("Please enter one sum insured in whole rupees." if s["request"] else
                   "Which policy edition should I check? Select the UIN or the edition shown on the schedule.")
    elif route == "aggregate":
        rows = s["screen"]
        candidates = {r["policy"] for r in evidence}
        extra["screen"] = rows
        message = (f"I checked {len(rows)} editions for explicit day-one maternity wording. "
                   f"{len(candidates)} need a closer reading. I can't confirm eligibility from the wording alone. "
                   "Scans and individual schedules may contain additional terms.") if rows and checks else (
                   "I couldn't complete the comparison. Check your policy filters or specify day-one maternity wording.")
    elif s["path"] in ("sql","visual") and obj.get("method"):
        if status == "answer" or obj.get("status") != "answer":
            message = obj["message"]
        extra["visual"] = dict(obj, exclusions=exclusions, message=message, status=status)
    elif status == "answer" and s["path"] == "duration":
        message = obj["text"]
    elif status == "answer" and s.get("reason") == "Exact edition identifier":
        info = t.live.policies[s["request"].policy]
        message = f'{info["name"]} · UIN {info["uin"]}. ' + " ".join(
            f'[page {r["page"]}, {i}]' for i,r in enumerate(evidence,1))
    elif status == "answer":
        message = "\n\n".join(f'“{r["text"]}” [page {r["page"]}, {n}]' for n,r in enumerate(evidence,1))
        if s["settings"].get("generator") == "qwen" and not s["coverage"]:
            # Local generation is optional. Keep only claims that passed the existing verifier.
            trace = {}
            try:
                response = generation.compose(s["q"], s["request"].policy, evidence,
                                              s["settings"], trace, s["coverage"])
            except Exception as exc:
                response = None
                extra["generation_error"] = type(exc).__name__
            if response and trace.get("verified") and trace.get("evidence")==[r["id"] for r in evidence]:
                message = response
                extra["generator"] = "qwen"
            else:
                status = "insufficient"
                message = "I couldn't verify a generated explanation. Here is the original wording.\n\n" + message
    if status == "abstain" and t.DIRECT.search(s["q"]) and route not in ("aggregate","personal"):
        message = "I can't establish coverage from this evidence. Check the cited conditions, exclusions and your schedule."
    if s["coverage"] and checks and status in ("answer","insufficient"):
        if any(c.get("unresolved") for c in checks):
            message += " Some cross-references could not be verified."
        message += " Check the schedule and exclusions before applying these terms."
    if extra.get("visual"):
        extra["visual"]["message"] = message
    return dict(answer=dict(status=status, message=message, route=route, tools=s["tools"],
        history=s["history"], checks=checks, coverage=s["coverage"], primary=evidence,
        ranking=s.get("ranking", []), related={"exclusion":exclusions}, **extra))


graph = StateGraph(State)
for name, node in (("route_input",route), ("retrieve",retrieve), ("inspect",check), ("grade",grade),
                   ("retry_query",retry), ("finish",finish)):
    graph.add_node(name, node)
graph.add_edge(START, "route_input")
graph.add_conditional_edges("route_input", lambda s: "finish" if s["route"] in
                            ("personal","clarify","refuse") else "retrieve")
graph.add_edge("retrieve", "inspect")
graph.add_edge("inspect", "grade")
graph.add_conditional_edges("grade", lambda s: "retry_query" if s["action"] == "retry" else "finish")
graph.add_edge("retry_query", "retrieve")
graph.add_edge("finish", END)
workflow = graph.compile()


def run(question, policy="", *, allowed=None, visual=False, text_only=False, clause="", settings=None):
    start = time.perf_counter()
    q = question.strip()
    if not 2 <= len(q) <= 800:
        raise ValueError("Invalid question length")
    scope = t.Access(allowed=frozenset(allowed if allowed is not None else ([policy] if policy else [])),
                     snapshot=CONFIG["snapshot"])
    req = t.Request(question=q, policy=policy, clause=clause) if policy else None
    with tracing_context(enabled=False):
        data = workflow.invoke(dict(q=q, request=req, scope=scope, visual=visual, text_only=text_only,
                                    settings=settings or {}), {"recursion_limit": 14})
    return dict(data["answer"], ms=t.assistant.elapsed(start), snapshot=t.live.snap,
                thresholds=[LOW,HIGH])
