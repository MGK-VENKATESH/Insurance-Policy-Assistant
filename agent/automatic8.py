"""Translate the local workflow into the existing chat and /ask response contracts."""
import re
from agent import graph8, tools8 as t, comparison, dialog
from fastapi import HTTPException

UNKNOWN = re.compile(r"\b(?:IRDAN\w+|[A-Z]{5,9}\d{4,6}|512[A-Z]\d{3})V\d+\b", re.I)


def execute(q, p, allowed, **kw):
    names,codes = t.assistant.scope(q)
    if UNKNOWN.search(q) and not codes:
        raise PermissionError("Unknown policy identifier.")
    if p and any(code.lower() != (t.live.policies[p].get("uin") or "").lower()
                 for code in UNKNOWN.findall(q)):
        raise PermissionError("This UIN does not match the selected edition.")
    scope = [i for i in allowed if (not names or t.live.policies[i]["insurer_id"] in names) and
             (not codes or i in codes)]
    if not scope and (names or codes or p):
        raise PermissionError("No permitted edition matches this question.")
    if p and p not in scope:
        raise PermissionError("The requested edition is outside the current selection.")
    # Once a UIN has limited the allowed editions, keep it out of clause search.
    # Otherwise an exact match on a running page header can hide the requested benefit.
    if p and codes and p in codes:
        uin = re.escape(t.live.policies[p]["uin"])
        topic = re.sub(r"\b(?:(?:under|for|in|of)\s+)?(?:uin\s*[:#-]?\s*)?"+uin+r"\b", " ", q, flags=re.I)
        topic = " ".join(topic.split()).strip(" ,.:;-")
        if re.search(r"\b(?:grace|premiums?|free[- ]?look|waiting|period|limitations?|definition|"
                     r"define|deductible|hospitali[sz]ation|maturity|surrender|revival|conditions?|"
                     r"clauses?|table|benefits?|rates?|claim|expenses?|expiry|renewal|charges?)\b", topic, re.I
                     ) or t.COVER.search(topic):
            q = topic
    result = graph8.run(q, p, allowed=scope, **kw)
    # Recheck source ownership at the transport boundary. No answers from a
    # different edition can be passed to either the browser or API client.
    for ref in result["primary"] + result["related"]["exclusion"]:
        key = ref["policy"]
        if key not in scope or (p and key != p) or not ref["id"].startswith(key+":"):
            raise PermissionError("Evidence outside the selected scope.")
    return result


def api(q, policy, cfg):
    if len(q.strip())<2:
        raise HTTPException(422,"Enter a question.")
    if policy != "auto" and policy not in t.live.policies:
        raise HTTPException(404, "Unknown policy edition")
    p = policy if policy != "auto" else ""
    path = graph8.classify(q, p)
    if p and path not in ("refuse","personal"):
        # The direct API has no prior chat. Reject explicit references to different products.
        normalized = dialog.normal(q)
        named = {i for i,title in dialog.titles.items() if len(title)>=6 and
                 title not in {"mediclaim","insurance","rider","health","personal accident"}
                 and re.search(r"\b"+re.escape(title)+r"\b", normalized)}
        if named and p not in named:
            raise HTTPException(422, "The selected policy differs from the named product.")
        if re.search(r"\b(?:latest|different|other) (?:edition|version)\b", q, re.I):
            raise HTTPException(422, "Select the requested edition before searching.")
        if p==t.room65.POLICY and re.search(r"\bapr(?:il)? +2021\b",q,re.I):
            raise HTTPException(422, "The April and October editions use different PDFs.")
    if not p and path == "clarify":
        names, codes = t.assistant.scope(q)
        matches = [i for i,r in t.live.policies.items() if (not names or r["insurer_id"] in names)
                   and (i in codes if codes else r["name"].casefold() in q.casefold())]
        if len(matches)!=1:
            raise HTTPException(422,"Select an edition or enter a unique product name or UIN.")
        p=matches[0]
    try:
        result = execute(q, p, [p] if p else t.selection.rows(), settings=cfg)
    except PermissionError as exc:
        raise HTTPException(422,"Check the selected edition and scope.") from exc
    row = t.live.policies.get(p,{})
    ids = [p] if p else [item["policy"] for item in result.get("screen",[])]
    result.update(policy=p, document_ids=ids, insurer=row.get("insurer"), uin=row.get("uin"),
        insurer_id=row.get("insurer_id"), source=row.get("source"), category=row.get("category"),
        version=row.get("version"), configuration={"mode":"automatic"}, method=result["route"],
        stages={"agent":result["ms"]}, scores=[{"id":i} for i in result["ranking"]],
        citations_verified=bool(result["primary"]), generator=result.get("generator","quotes"))
    return result


def eligible(x,ctx):
    if x.assistant_mode!="automatic" or x.upload or x.methods or x.solo:
        return False
    if ctx["route"]=="room_table":
        return ctx["status"]=="answer" and bool(ctx.get("room"))
    return ctx["route"] in ("visual","aggregate") or (
        ctx["status"]=="ready" and not ctx.get("clarification") and bool(ctx.get("policies")))


def handle(x, ctx, cfg):
    _,allowed,issue=t.selection.validate(x.model_dump())
    if issue:
        raise PermissionError("Invalid selection")
    room = ctx.get("room")
    multi = ctx["route"]=="aggregate"
    targets = [""] if multi else ctx["policies"]
    audits, runs = [], []
    for p in targets:
        q = x.question
        if ctx.get("is_follow_up") or ctx.get("overview"):
            q = ctx["resolved"]
        if room:
            old = ctx["state"]["room"]
            topic = "Room rent" if old["benefit"]=="room" else "ICU"
            q = f"{topic} for sum insured {old['sum_insured']}"
        if len(targets)>1:
            # Both editions were resolved by the existing comparison and filter guards.
            q = ctx.get("resolved",q)
        options = dict(cfg,generator="qwen")
        result = execute(q,p,allowed,visual=ctx["route"]=="visual",clause=x.clause,settings=options)
        checks = result["checks"]
        refs = result["primary"]
        audits.append(dict(route=result["route"],tools=result["tools"],ms=result["ms"],
                           history=result["history"], thresholds=result["thresholds"],
                           coverage=result["coverage"],checks=checks, screen=result.get("screen",[]),
                           policy=p, sources=refs if multi else []))
        if room and result["status"]=="answer":
            # Preserve the established rupee display only if the SQL cell and arithmetic agree.
            v = result.get("visual",{})
            if v.get("citation",{}).get("id")!=room["element"] or any(
                room[key] not in v.get("message","") for key in ("daily_inr","overall_inr")):
                raise PermissionError("The two calculation sources disagree.")
            continue
        if room:
            ctx.pop("room",None)
        if result.get("visual") or multi or result["route"] in ("visual","sql","clarify","personal","refuse"):
            ctx.update(status=result["status"],message=result["message"])
            if result.get("visual"):
                ctx["visual"] = result["visual"]
            continue
        doc=dict(policy=p, primary=refs[0] if refs else None,
                 verified_ids=[row["id"] for row in refs], ranking=result["ranking"],
                 restrictions=checks[0].get("facets",{}) if checks else {},
                 support=[row["id"] for row in refs] if result["status"]=="answer" else [],
                 citations=refs,response=result["message"],answered=result["status"]=="answer")
        trace=dict(policy=p, ground_truth=comparison.NA, ranking=result["ranking"],
                   searches=result["history"], estimate={},reranker="tiny")
        runs.append(dict(method="hybrid",architecture="advanced",split="structure",status=result["status"],
                         configuration=dict(reranker="TinyBERT",llm=result.get("generator","quotes")),
                         documents=[doc],traces=[trace],tokens=None,timings=dict(total=result["ms"])))
    ctx["agent"] = audits
    if runs:
        if len(runs)>1:
            # Keep a multi-edition answer together without rendering a mode comparison.
            first=runs[0]
            first["documents"]=[doc for run in runs for doc in run["documents"]]
            first["traces"]=[trace for run in runs for trace in run["traces"]]
            first["timings"]["total"]=round(sum(run["timings"]["total"] for run in runs),2)
            first["status"]=next((r["status"] for r in runs if r["status"]!="answer"),"answer")
            runs=[first]
        ctx.update(status=runs[0]["status"],message="",execution_order=["automatic"],
                   recommendation=dict(retrieval="hybrid",architecture="advanced",
                                       reason="The router selected edition-scoped evidence and checked it before answering."))
    return runs
