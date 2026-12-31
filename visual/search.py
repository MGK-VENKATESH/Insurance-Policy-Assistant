"""Rank scoped, citable evidence. Retrieval never sees the evaluation file."""
import json
import math
import re
from collections import Counter

from .store import clean, image_path, digest, POLICIES

STOP=set("""what where how why which does do did from for the that and its policy amount under this it
a an of on as in by is was be are at can get show me my us please find tell give list out
visual pdf page pages figure scan chart document listed table per to according displayed
does state apply applicable applies there shown has with says specify value name mentioned
is for if when how much would will may have into row column cell about""".split())

def terms(text):
    s=text.lower().replace(",","").replace("pre-existing","preexisting")
    s=re.sub(r"(\d+)\s*lakhs?\b",lambda m:str(int(m[1])*100000),s)
    s=re.sub(r"(\d+)\s*crores?\b",lambda m:str(int(m[1])*10000000),s)
    s=re.sub(r"\b(?:exceeds?|exceeding|more than|greater than|above)\b","above",s)
    return {t.rstrip("s") if len(t)>4 else t for t in re.findall("[a-z]+|[0-9]+",s)
            if t not in STOP and (len(t)>1 or t.isdigit())}

def box_valid(row):
    x,y,x1,y1=row["box"]
    return (0<=x<x1<=row["width"]+1 and 0<=y<y1<=row["height"]+1)

def same_grid(a,b):
    # Coalesce two parses of the same ruled rectangle, using the exact PDF
    # reconstruction for cell addresses. Keep Docling-only grids searchable.
    x,y,X,Y=a
    u,v,U,V=b
    overlap=max(0,min(X,U)-max(x,u))*max(0,min(Y,V)-max(y,v))
    return overlap>.85*max((X-x)*(Y-y),(U-u)*(V-v))


def numbered_rates(rows):
    """Recognise two successive numbered benefits on a page without a repeated header."""
    # Both parsers sometimes label the first data row as a header. The number
    # and description can occupy one cell or two. Require a single rate axis.
    if len(rows)<2 or len(rows[0]) not in (2,3) or len(rows[0])!=len(rows[1]):
        return False
    numbers=[]
    for row in rows[:2]:
        if len(row)==3 and not re.fullmatch(r"\d+[.)]",clean(row[0])):
            return False
        label=" ".join(clean(part) for part in row[:-1])
        serial=re.match(r"^(\d+)[.)]\s+[A-Za-z]",label)
        if not serial or not re.fullmatch(r"\d+(?:\.\d+)?\s*%",clean(row[-1])):
            return False
        numbers.append(int(serial[1]))
    return numbers[1]==numbers[0]+1


def candidates(db,p,question,pages=None):
    """Use both table axes. Prices are never matched against the answer itself."""
    q=terms(question)
    if not q:
        return []
    if pages is None:
        pages=[(n,0.) for n in range(1,POLICIES[p]["pages"]+1)]
    if not pages:
        return []
    rank={n:i for i,(n,_) in enumerate(pages)}
    where="policy=? AND page IN ("+",".join("?" for _ in rank)+")"
    # Keep the parser output intact. Correct only the interpretation of a
    # numbered percentage grid when locating a row for this question.
    rate_grids={rid for rid,raw in db.execute(f"""SELECT id,original FROM regions
        JOIN grids USING(id) WHERE {where} AND header_rows=1 AND instr(headers,'%')>0""",
        (p,*rank)) if numbered_rates(json.loads(raw))}
    verified={}
    for r in db.execute(f"""SELECT page,box FROM regions JOIN grids USING(id)
             WHERE {where} AND source='release' AND EXISTS
             (SELECT 1 FROM cells WHERE grid=regions.id AND r>=header_rows AND c>0)""",(p,*rank)):
        verified.setdefault(r["page"],[]).append(json.loads(r["box"]))
    rows=[]
    for rec in db.execute(f"""SELECT regions.*,pages.width,pages.height FROM regions
        JOIN pages USING(policy,page) WHERE {where}""",(p,*rank)):
        data=dict(rec)
        data["box"]=json.loads(data["box"])
        if not box_valid(data):
            continue
        rates=data["id"] in rate_grids
        cells=db.execute("""SELECT c.*,g.notes,g.headers FROM cells c JOIN grids g ON c.grid=g.id
          WHERE c.grid=? AND (c.r>=g.header_rows OR ?) AND c.c>0 AND c.row_name!=''""",
          (data["id"],rates)).fetchall()
        if cells:
            if data["source"]=="docling" and any(same_grid(data["box"],b) for b in verified.get(data["page"],[])):
                continue
            for c in cells:
                if len(c["value"])>460 or not c["header"]:
                    continue
                # A numbering column is often followed by a procedure column.
                # Never treat a previous benefit amount as a row identifier.
                headers=json.loads(c["headers"])
                if rates:
                    if c["c"]!=len(headers)-1:
                        continue
                    name=c["row_name"]
                elif data["kind"]=="procedure_list":
                    if c["c"]%2==0:
                        continue
                    name=db.execute("SELECT value FROM cells WHERE grid=? AND r=? AND c=?",
                                    (c["grid"],c["r"],c["c"]-1)).fetchone()[0]
                elif c["c"]>1 and not re.search(r"^(?:s[. ]*no|sr|sl|no|#|clause|item|hospitalisation benefits|section|part)\b",headers[0],re.I):
                    label=db.execute("SELECT value FROM cells WHERE grid=? AND r=? AND c=0",
                                     (c["grid"],c["r"])).fetchone()
                    if not label:
                        continue
                    name=label[0]
                else:
                    name=c["row_name"]
                entry=dict(data,box=json.loads(c["box"]),row=c["r"],col=c["c"],
                         label=name,header="Percentage" if rates else c["header"],body=c["value"],unit=c["unit"],
                         amount=c["amount"],span=[c["rs"],c["cs"]],notes=json.loads(c["notes"]))
                if box_valid(entry):
                    rows.append(entry)
        elif data["kind"] not in ("page_header","page_footer") and 3<len(data["body"])<1050:
            rows.append(data)
    freq=Counter()
    for d in rows:
        if "row" in d:
            # Only named conditions on the left, never answer values from adjacent columns.
            axis=d["label"]
            if d["kind"]=="procedure_list":
                axis+=" "+d["body"]
            if len(axis)>500:
                axis=axis[:500]
            d["a"],d["b"]=terms(axis),terms(d["header"].split(" / ")[-1])
        else:
            d["a"],d["b"]=terms(d["body"]),set()
        freq.update(d["a"]|d["b"])
    weight={t:1+math.log((len(rows)+1)/(1+freq[t])) for t in q}
    def mass(tokens):
        return sum(weight[t] for t in sorted(q & tokens))
    scored=[]
    asks_text=bool(re.search(r"\b(?:definition|define|means?|excl\d+|exclusion|form|schedule|field|scan|cover page|logo|photograph)\b",question,re.I))
    for d in rows:
        a,b=d.pop("a"),d.pop("b")
        hits=q&(a|b)
        special=q-{"period","sum","insured","limit","benefit","charge","maximum","day","rate","rs","time","payable","waiting"}
        if not hits or not hits&special:
            continue
        score=mass(hits)/mass(q)
        if "row" in d:
            if not q&a:
                continue
            if "above" in q and "above" not in a|b:
                continue
            if any(t.isdigit() for t in q) and not any(t.isdigit() for t in hits):
                continue
            # Distinguish alternatives from conjunctions in benefit descriptions.
            if re.search(r"\bor\b",question,re.I) and re.search(r"\band\b",d["label"],re.I):
                score-=.13
            score+=.13*bool(q&b)+.08*bool(q&a)+(.08 if d["source"]=="release" else 0)
            if not asks_text:
                score+=.16
            if "waiting" in q and "waiting" not in b:
                score-=.22
            if ("sublimit" in q or "limit" in q) and ("sublimit" in b or "limit" in b):
                score+=.12
        elif asks_text:
            score+=.21
            if d["source"]=="ocr":
                score+=.08
        score+=.08/(1+rank[d["page"]])
        score-=.00013*max(0,len(d["body"])-150)
        d["score"]=round(score,6)
        d["overlap"]=len(hits)
        scored.append(d)
    scored.sort(key=lambda d:(-d["score"],d["id"],d.get("row",0),d.get("col",0)))
    return scored

def evidence(db,p,question,pages):
    # Locate a requested photo or scanned sheet, without guessing its contents.
    if pages and re.search(r"\b(photograph|photo|scanned|scan|logo)\b",question,re.I):
        photo=bool(re.search(r"photograph|photo|logo",question,re.I))
        for n,_ in pages:
            items=db.execute("""SELECT regions.*,width,height FROM regions JOIN pages USING(policy,page)
                WHERE policy=? AND page=? AND kind=?""",(p,n,"figure" if photo else "scan"))
            choices=[]
            for item in items:
                d=dict(item,box=json.loads(item["box"]),location_only=True)
                x,y,X,Y=d["box"]
                if box_valid(d) and (X-x)*(Y-y)>.10*d["width"]*d["height"]:
                    choices.append(((X-x)*(Y-y),d))
            if choices:
                return max(choices,key=lambda k:k[0])[1]
    hits=candidates(db,p,question,pages)
    if not hits or hits[0]["score"]<.56:
        return None
    best=hits[0]
    # Never choose arbitrarily between different tiers in an equally matched grid.
    if "row" in best:
        for d in hits[1:]:
            if d["score"]<best["score"]-.002:
                break
            if d["id"]==best["id"] and d["body"]!=best["body"]:
                return None
    return best

def exclusions(db,p,question):
    candidates=db.execute("""SELECT id,body,page,box FROM regions WHERE policy=? AND
         kind='exclusion_list' AND length(body)>35 ORDER BY page,id""",(p,)).fetchall()
    terms_q=terms(question)-{"sum","insured","cover","covered","exclusion","benefit","limit","waiting","period","maximum","charge","rate","payable","policy","cost","insurance","medical","listed","hospital","day","total"}
    related=[(len(terms_q&terms(row["body"])),row) for row in candidates]
    matches=[]
    seen=set()
    for count,r in sorted(related,key=lambda pair:-pair[0]):
        key=clean(r["body"]).casefold()
        if count and key not in seen:
            matches.append(dict(id=r["id"],text=r["body"],page=r["page"],box=json.loads(r["box"])))
            seen.add(key)
        if len(matches)==3:
            break
    return matches

def check_image(db,p,n):
    record=db.execute("SELECT digest,image_sha FROM pages WHERE policy=? AND page=?",(p,n)).fetchone()
    path=image_path(p,n)
    if not record or record[0]!=POLICIES[p]["sha256"] or digest(path)!=record[1]:
        raise ValueError("Cannot verify page image")
    return path
