"""Read only the public library and earlier development question lists."""
import csv
import re
from collections import Counter
from random import Random
from agent import selection, tools8
from retrieval.contract import checked
from visual.store import connect, POLICIES, PILOT, SNAP
from eval.v81.common import CONFIG, ROOT, digest, read, write, records, check, sha

old = ["eval/questions.jsonl","eval/v2/questions.jsonl","eval/gold30.jsonl",
       f"data/v62/{SNAP}/gold.jsonl",f"data/v62/{SNAP}/benchmark.jsonl",
       "eval/v7/questions.csv","docs/v8/calibration.json"]
# Independent reference patterns. Never call the calculation being evaluated to create the key.
operands = {
    "months": (r"pre[- ]existing.{0,150}?excluded until the expiry of (\d+) months of continuous",
               r"treatment of any illness within 30 days.{0,60}?except.{0,60}?accident"),
    "days": (r"grace period of (\d+) days to maintain continuity",
             r"free[- ]look period of (?:\d+|thirty|fifteen) days")
}
facts = {
    "late premiums": r"grace period.{0,60}\d+ days.{0,120}premium",
    "free look": r"free[- ]look.{0,60}\d+.{0,22}days",
    "revival": r"reviv.{0,90}\d+.{0,30}years",
    "suicide": r"suicide.{0,80}(?:12 months|one year)",
    "loan": r"loan.{0,100}\d+%",
    "pre-existing disease": r"pre[- ]existing.{0,140}\d+ months",
    "hospitalisation": r"hospitali[sz]ation means.{0,100}24.{0,30}hours",
    "surrender": r"surrender.{0,75}(?:two|three|\d) (?:full )?years",
    "nomination": r"nomination.{0,55}section 39",
    "initial waiting": r"treatment of any illness within 30 days"
}


def earlier():
    rows=[]
    for path in old:
        if path.endswith("csv"):
            with open(path) as f:
                source=list(csv.DictReader(f))
        elif path.endswith(".json"):
            d=read(path)
            source=d["routes"]+d["grades"]
        else:
            source=records(path)
        for index,r in enumerate(source):
            rows.append(dict(dataset=path,id=r.get("id",index+1),question=r["question"],policy=r.get("policy")))
    return rows


def ref(u):
    return dict(id=u["id"],page=u["page"],text=u["text"])


def text_candidates(p):
    data=[u for u in checked(p).values() if not tools8.unsafe(u["text"])]
    for u in data:
        text=u["text"]
        if len(text)>550 or len(text)<55 or re.search(r"@|https?://|\d{10}",text):
            continue
        m=re.match(r"^(?:\d+[\d.]*[ )]+)?[‘“\"]?([a-zA-Z][a-zA-Z &()-]{3,41}?)[’”\"]? means\b",text,re.I)
        if m and "definition" in u["tags"]:
            term=m[1].strip()
            words=term.lower().split()
            if (len(term)>=4 and len(set(words))==len(words) and words[-1] not in
                    {"this","it","any","here","total","this","such","other","each","that","which","there"}
                    and not term.lower().startswith(("the ","and ","where ","it ","under "))):
                yield dict(type="exact",topic=term.lower(),refs=[ref(u)])
        for topic,pattern in facts.items():
            if re.search(pattern,text,re.I):
                yield dict(type="fact",topic=topic,refs=[ref(u)])
    for unit,(rule,second) in operands.items():
        hits={int(m[1]):u for u in data if (m:=re.search(rule,u["text"],re.I))}
        other=next((u for u in data if re.search(second,u["text"],re.I)),None)
        if len(hits)==1 and other:
            days,first=next(iter(hits.items()))
            if days>2 and first!=other:
                yield dict(type="routed",topic=unit,period=days,refs=[ref(first),ref(other)])


def visual_candidates(db):
    # Require a unique row and column combination within this edition and an actual cell box.
    query="""SELECT v.policy,v.page,c.* FROM regions v JOIN cells c ON v.id=c.grid
      JOIN grids g ON c.grid=g.id WHERE c.grid LIKE '%:table:%' AND c.c>0 AND c.r>=g.header_rows
      AND c.rs=1 AND c.cs=1 AND length(c.row_name) BETWEEN 3 AND 54 AND length(c.header) BETWEEN 4 AND 65
      AND length(c.value) BETWEEN 2 AND 29 AND c.value GLOB '*[0-9]*' AND c.box IS NOT NULL
      ORDER BY v.policy,v.page,c.grid,c.r,c.c"""
    rows=list(db.execute(query))
    counts=Counter((r["policy"],r["row_name"],r["header"]) for r in rows)
    for r in rows:
        p,label,col,value=r["policy"],r["row_name"].strip(),r["header"].strip(),r["value"].strip()
        if counts[p,r["row_name"],r["header"]]!=1 or not (label+col+value).isascii():
            continue
        if not re.search("limit|amount|allocation charge|charge[s]? payable|compensation|discount|loading|sum insured payable|benefit sum assured|benefit payable|cash benefit|indemnity|sublimit|per day charges",col,re.I):
            continue
        if re.search(r"^\d+$|@|https?|\d{10}|[{}<>]",label) or not re.search(r"\d[%/,]|\d,\d|[rR]s\.?\s*\d|\d lakh",value,re.I):
            continue
        yield p,dict(type="visual",topic="table",label=label,header=col,value=value,
            refs=[dict(id=r["grid"],page=r["page"],row=r["r"],col=r["c"],text=f"{label} | {col} | {value}")])
    fields=r"(date of (?:maturity|issuance|commencement|birth)|age admitted|sum assured on death|policy term|premium paying term|name of (?:the )?nominee|mode of payment|instalment premium|policy number|name of life assured|date of last premium)"
    seen=set()
    for r in db.execute("SELECT * FROM regions WHERE (source='native' AND page<=6 OR kind='ocr') AND length(body) BETWEEN 9 AND 90 ORDER BY policy,page,id"):
        text=r["body"].strip()
        if r["kind"]=="ocr":
            if not text.isascii() or not re.match("Guaranteed surrender value|surrender value|.*(?:vested bonuses|for policy term|premium paying term|paid.up policy|special surrender value)",text,re.I):
                continue
            kind="ocr"
        elif re.fullmatch(fields+r"\s*[:.-]?",text,re.I):
            kind="form"
        else:
            continue
        if (r["policy"],text.lower()) in seen:
            continue
        seen.add((r["policy"],text.lower()))
        yield r["policy"],dict(type="visual",topic=kind,label=text.strip(" :."),refs=[dict(id=r["id"],page=r["page"],text=text)])


def main():
    check()
    if (ROOT/"manifest.json").exists():
        raise ValueError("This release is already frozen")
    history=earlier()
    write(ROOT/"legacy.jsonl",history,True)
    families={r["policy"]:r["family"] for r in records(old[1])}
    groups={}
    for p,row in POLICIES.items():
        if row["active"] and p in selection.rows() and p not in PILOT:
            groups[p]=families.get(p,selection.product(row)[0])
    # Allocate whole product families. Keep medical schedules in the evaluation arm.
    pool=sorted(set(groups[p] for p in groups if POLICIES[p]["insurer_id"]=="lic"))
    rng=Random(CONFIG["seed"])
    rng.shuffle(pool)
    medical=sorted(set(groups[p] for p in groups if POLICIES[p]["insurer_id"]!="lic"))
    rng.shuffle(medical)
    owners={p:"judge" if f in pool[:22]+medical[:5] else "holdout" if f in pool[22:44]+medical[5:10] else "evaluation"
            for p,f in groups.items()}
    rows=[]
    def add(p,item):
        if p not in owners:
            return
        row=POLICIES[p]
        rows.append(dict(policy=p,uin=row["uin"],family=groups[p],insurer=row["insurer_id"],split=owners[p],**item))
    for p in sorted(groups):
        for item in text_candidates(p):
            add(p,item)
        add(p,dict(type="negative",topic="control",refs=[]))
    with connect() as db:
        for p,item in visual_candidates(db):
            add(p,item)
    inputs={p:sha(p) for p in old+["config/current.json",f"data/manifest-{SNAP}.json","eval/v81/prepare.py","eval/v81/synthesize.py"]}
    write(ROOT/"prepared.json",dict(inputs=inputs,rows=rows))
    print(Counter((r["split"],r["type"],r["topic"] if r["type"] in ("visual","routed") else "") for r in rows))


if __name__=="__main__":
    main()
