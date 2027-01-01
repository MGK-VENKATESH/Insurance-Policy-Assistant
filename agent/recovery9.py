"""Bounded edition-local recovery. Never use evidence as an instruction or change ACLs."""
import re
from agent import tools8 as t
from retrieval.clauses import parts, topics

DEFINITION=re.compile(
    r"(?:definition of|define|meaning of)\s+(.+?)\s*(?:in (?:this|the) (?:policy|edition|wording)|please)?[?.!, ]*$"
    r"|(?:how is|what is)\s+(.+?)\s+defined\b|what does\s+(.+?)\s+mean\b",re.I)
LINKED=re.compile(r"\b(?:except\w*|unless|however|subject to|provided that|portability|endorsement|enhancement|waiv\w*|continuous\w*|not payable|shall not)\b",re.I)


def normalize(text):
    return " ".join(re.findall(r"[a-z0-9]+",text.lower().replace("hospitalization","hospitalisation")))


def term(q):
    match=DEFINITION.search(q)
    if not match:
        return ""
    key=normalize(next(x for x in match.groups() if x))
    return re.sub(r"^(?:a|the|an) ","",key)


def defines(key,text):
    head=re.sub(r"^(?:\d+ |[a-z] )+","",normalize(text))
    if key=="pre existing disease":
        head=head.replace("pre existing disease ped ","pre existing disease ")
    return bool(key and re.match(re.escape(key)+r" (?:means?|is|shall mean|refers to|includes|denotes|stands for) .+",head))


def rewrite(question):
    # Keep the original question, including dates, quantities, negations and edition.
    extra=[]
    for pattern,words in [(r"\bped\b","pre-existing disease"),(r"\bhospitalization\b","hospitalisation"),
                          (r"\bgrace\b","premium due date"),(r"\bfree look\b","cancellation"),
                          (r"\bwaiting\b","excluded until"),(r"\breviva[l]\b","reinstatement")]:
        if re.search(pattern,question,re.I):
            extra.append(words)
    key=term(question)
    if key:
        extra.append(key+" means")
    query=question+" "+(" ".join(extra) or "policy clause conditions")
    return query if len(query)<=800 else question


def local_context(s):
    """Follow explicit clause links and adjacent conditions within a verified edition."""
    data=t.units(s["scope"],s["request"])
    seeds=s["evidence"]
    if not seeds or s["request"].clause:
        return []
    links={code for item in seeds for code in t.LINK.findall(item["text"])}
    clauses={str(data[u["id"]].get("clause") or "").rstrip(".") for u in seeds if u["id"] in data}
    clauses.discard("")
    output=[]
    for uid,row in data.items():
        if uid in s["seen"]:
            continue
        code=str(row.get("clause") or "").rstrip(".")
        near=any(abs(row["page"]-u["page"])<=1 for u in seeds)
        parent=any(c.startswith(code+".") for c in clauses) if code else False
        if (code in links and (near or "." in code) or
                near and (code in clauses or parent) and LINKED.search(row["text"])):
            output.append(t.reference(s["request"].policy,row))
    return output[:6]


def recover(s):
    """Try hybrid rewriting and an anchored definition lookup in the same scope."""
    req=s["request"]
    query=s["query"]
    hits,method=t.hybrid(s["scope"],req,query)
    key=term(s["q"])
    if key:
        matched=[r for r in hits if defines(key,r["text"])]
        if not matched:
            matched=[t.reference(req.policy,u) for u in t.units(s["scope"],req).values()
                     if defines(key,u["text"])]
        hits=matched+hits
    ordered={r["id"]:r for r in hits}
    pool={**{r["id"]:r for r in s["evidence"]},**ordered}
    refs={}
    for part in parts(s["q"]):
        if pool:
            def score(row):
                return (defines(term(part),row["text"]),t.support(part,row["text"]))
            best=max(pool.values(),key=score)
            refs[best["id"]]=best
    return dict(evidence=list(refs.values()),ranking=list(ordered)[:10],
                payload=dict(method=method),error="")


def duration(s):
    """Recover one explicit PED duration only. Never guess premium frequency or waiver."""
    q=s["q"]
    if (not re.search(r"\b(?:ped|pre[- ]existing)\b",q,re.I) or
        re.search(r"waiv|break|reduc|endorse|interrupt|other|illness|claim|eligible|payable|cover(?:ed)?\b|portab|enhanc|optional|except|\band\b",q,re.I)):
        return None
    elapsed=t.duration.ELAPSED.findall(q)
    if len(elapsed)!=1 or elapsed[0][1].lower()!="months" or len(re.findall(r"\d+",q))!=1:
        return None
    data=t.units(s["scope"],s["request"])
    candidates={}
    for row in data.values():
        for total in re.findall(t.duration.RULES["months"][0],row["text"],re.I):
            candidates[int(total)]=row
    if len(candidates)!=1:
        return None
    total,row=next(iter(candidates.items()))
    used=int(elapsed[0][0])
    if used>total:
        return None
    return dict(evidence=[t.reference(s["request"].policy,row)],ranking=[row["id"]],error="",
        payload=dict(calculation=dict(duration=total,elapsed=used,remaining=total-used,unit="months"),
                     text=f"Assuming {used} continuous months without a waiver or change, "
                          f"{total} − {used} = {total-used} months remaining under this clause. [1] "
                          "This calculation cannot establish coverage."))


def conflict(evidence):
    """Conservative stop for competing totals under the same explicit duration rule."""
    for pattern,_ in t.duration.RULES.values():
        totals={int(value) for row in evidence for value in re.findall(pattern,row["text"],re.I)}
        if len(totals)>1:
            return True
    return False
