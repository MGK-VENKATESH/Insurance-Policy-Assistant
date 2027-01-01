"""Edition-local anchors and exact table axes. No evaluation IDs or reference answers."""
import json
import re
from agent import tools8 as t
from visual.store import clean

AXES=re.compile(r"(?:value|entry|amount|figure|limit|rate).*?\bfor\s+['‘“\"]([^’'”\"]+)['’”\"]\s+(?:under|in)\s+['‘“\"]([^’'”\"]+)['’”\"]\s*[?.]?$",re.I)
TOPIC=re.compile(r"\b(?:explains?|describes?|defines?|meaning of|definition of|what is|what does .* mean by|about)\s+(?:the )?(surrender value|revival|maturity benefit|(?:policy )?loan)(?: in (?:this|the) (?:edition|policy|wording))?[?. ]*$",re.I)
LOAN=re.compile(r"\bloan (?:percentage|limit|as a percentage)\b",re.I)
EXCEPTION=re.compile(r"\b(?:except\w*|unless|subject to|provided that|waiv\w*|endorsement\w*|however)\b",re.I)


def anchor(s,out):
    """Only a matching definition or a unique principal limit can replace a weak anchor."""
    q=s["q"]
    match=TOPIC.search(q)
    amount=LOAN.search(q) and not re.search(r"interest|overdue|penalty|not |without|my |[0-9]",q,re.I)
    if not (match or amount) or s["request"].clause or out.get("error") or s["mode"]!="initial":
        return
    data=t.units(s["scope"],s["request"])
    if amount:
        matches=[u for u in data.values() if re.search(
            r"\bmaximum.{0,24}\bloan\b.{0,65}\d+(?:\.\d+)?\s*%\s+of\b",u["text"],re.I)]
    else:
        key=match[1].lower().removeprefix("policy ")
        matches=[u for u in data.values() if re.match(
            r"^(?:\d+[.)]?\s+)?"+re.escape(key)+r"(?: of a policy)?\s*(?:means?|is|refers to)\s+.{15}",u["text"],re.I)]
    if len(matches)!=1:
        return
    row=matches[0]
    selected=[row]
    if amount and row.get("clause"):
        selected.extend(u for u in data.values() if u!=row and u.get("clause")==row["clause"]
                        and u["page"]==row["page"] and re.search(r"loan|interest|^\([ivx]+\)",u["text"],re.I))
    out["evidence"]=[t.reference(s["request"].policy,u) for u in selected]
    out["ranking"]=list(dict.fromkeys([row["id"],*out["ranking"]]))[:10]
    out["payload"]["anchor"]="Principal limit and conditions" if amount else "Edition definition"


def axes(question):
    if re.search(r"\b(?:my|claim|eligible|entitled|covered|reimburse|not|except|unless|waiver|endorsement|will|can i|am i)\b",question,re.I):
        return None
    pair=AXES.search(question)
    if pair:
        return ("pair",clean(pair[1]).casefold(),clean(pair[2]).casefold())
    risk=re.search(r"\bpremium (?:rate )?for (?:up to )?(\w+) months? on risk\b",question,re.I)
    if risk:
        from visual.schedule8 import NUMBERS
        months=risk[1].lower()
        return ("risk",str(NUMBERS.get(months,months)))
    if re.search(r"\bdaily hospitali[sz]ation percentages?\b",question,re.I):
        return ("daily",)
    return None


def match_cell(db,p,key):
    from visual.schedule8 import NUMBERS
    matches=[]
    for row in db.execute("""SELECT grid,r,c,row_name,header,value,original,notes
          FROM cells JOIN grids ON grid=id JOIN regions v USING(id)
          WHERE v.policy=? AND grid LIKE '%:table:%' AND r>=header_rows AND c>0
          AND length(value)>0 AND length(value)<=460""",(p,)):
        label=clean(json.loads(row["original"])[row["r"]][0])
        header=row["header"].casefold()
        if key[0]=="pair":
            if key[1] not in (label.casefold(),row["row_name"].casefold()) or header!=key[2]:
                continue
            if key[1]==row["row_name"].casefold():
                label=row["row_name"]
        elif key[0]=="risk":
            m=re.fullmatch(r"up to (\w+)[ -]months?",label.casefold())
            if not m or str(NUMBERS.get(m[1],m[1]))!=key[1] or "premium" not in header or "risk" not in row["original"].lower():
                continue
        else:
            label=row["row_name"]
            if ("room rent" not in label.lower() or "intensive care" not in label.lower()
                or row["value"].lower().count("per day")<2 or "%" not in row["value"]):
                continue
        matches.append(dict(id=row["grid"],row=row["r"],col=row["c"],label=label,notes=json.loads(row["notes"])))
    return matches[0] if len(matches)==1 else None


def visual(s,out):
    key=axes(s["q"])
    if not key or s["path"]!="visual" or out.get("error"):
        return
    req=s["request"]
    p=s["scope"].check(req)
    payload=out["payload"]
    with t.connect() as db:
        address=match_cell(db,p,key)
        if not address:
            out.update(evidence=[],error="Ambiguous or missing axes")
            out["payload"]={"method":"Exact SQL axes","pages":payload.get("pages",[]),
                "status":"insufficient","message":"Specify the exact plan, row and column headings from this edition."}
            return
        hit=t.visual7.locate(db,address["id"],address["row"],address["col"])
        hit.update(address)
        ref=t.visual7.citation(db,hit)
    if ref["policy"]!=p or any(t.unsafe(str(ref[k])) for k in ("body","label","header","notes")):
        raise PermissionError()
    cell=t.table(s["scope"],req,ref["id"],ref["row"],ref["col"])
    if cell["body"]!=ref["body"] or cell["page"]!=ref["page"]:
        raise ValueError("Cell changed")
    # Never transfer a model's readback or confidence from a different cell.
    same=all(payload.get("citation",{}).get(k)==ref[k] for k in ("id","row","col","body"))
    payload.update(status="answer",method=payload.get("method","SQL")+" · unique row and header",
        citation=ref,reader=payload["reader"] if same else "Source only · verified SQL cell",
        selection_score=None,location_only=False,
        message=f'{ref["label"]} · {ref["header"]} reads “{ref["body"]}”. See page {ref["page"]}. Check the schedule and exclusions.')
    payload.pop("other_regions",None)
    out["evidence"]=[dict(id=ref["id"],policy=p,page=ref["page"],text=ref["body"],pdf=ref["pdf"],
        clause=ref["label"],section=ref["header"],tags=[ref["kind"]],row=ref["row"],col=ref["col"])]
    out["tools"]=list(dict.fromkeys(out["tools"]+["sql"]))


def groups(s,a):
    """Keep all evidence IDs, combining only identical text under the same clause."""
    if not a["coverage"] or not a["checks"] or not s["request"] or s["route"]=="aggregate":
        return []
    data=t.units(s["scope"],s["request"])
    by_clause={}
    for ref in a["related"]["exclusion"]:
        row=data.get(ref["id"])
        if not row or row["policy"]!=s["request"].policy or row["text"]!=ref["text"]:
            raise ValueError("Foreign restriction")
        clause=row.get("clause") or "page "+str(row["page"])
        kind="exception or condition" if EXCEPTION.search(row["text"]) else "possible exclusion"
        key=(clause,kind," ".join(row["text"].split()))
        group=by_clause.setdefault(key,dict(clause=clause,kind=kind,ids=[],pages=[]))
        group["ids"].append(ref["id"])
        group["pages"].append(ref["page"])
    return sorted(by_clause.values(),key=lambda g:(g["kind"],g["pages"][0]))


def clarify(s,a):
    if a["status"]!="abstain" or s["stop"] in ("deadline","conflict") or s.get("error"):
        return
    if s["route"]=="duration" and re.search(r"\bgrace\b",s["q"],re.I):
        a["message"]="What is your premium payment frequency and how many days have elapsed since the due date? Check any revised due date in the schedule."
    elif s["route"]=="hybrid" and t.DIRECT.search(s["q"]):
        a["message"]="I can’t confirm individual coverage. Which plan tier, waiting period and endorsements are shown on your schedule? Check the benefit and exclusion clauses below. Please omit personal details."
