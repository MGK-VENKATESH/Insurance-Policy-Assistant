"""Resolve explicit table axes without matching a price against the requested sum insured."""
import json
import re
from .store import clean
from .search import terms

NUMBERS = dict(one=1,two=2,three=3,four=4,five=5,six=6,seven=7,eight=8,nine=9,ten=10,
               fifteen=15,twenty=20,twentyfive=25,fifty=50)


def explicit_cell(db, policy, question):
    """Return (applicable, hit). Ambiguous axes are a reason to withhold the value."""
    q = question.lower().replace(",", "")
    q = re.sub(r"\b("+"|".join(NUMBERS)+r")\b",lambda m:str(NUMBERS[m[1]]),q)
    year = re.search(r"\b(\d+)[ -]years?\b",q) if "example" in q and "revised" in q else None
    amount = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:lac|lakh)s?\b",q)
    plan = re.search(r"\b(individual|family floater)\b", q)
    target_page = re.search(r"\bpage (\d+)\b",q)
    if not year and not (amount and (plan or "sublimit" in q or "sum insured" in q)):
        return False, None
    axis = terms(q) - set("a of an sum insured lakh lac revised bonus cumulative rates year example sublimit limit rate percentage procedure rs".split())
    axis = {k for k in axis if k.isalpha()}
    hits = []
    for row in db.execute("""SELECT g.id,v.page,g.original,g.notes,c.r,c.c,c.value,c.header
            FROM grids g JOIN regions v ON g.id=v.id JOIN cells c ON g.id=c.grid
            WHERE v.policy=? AND c.r>=g.header_rows AND c.c>0 AND g.id LIKE '%:table:%'
            ORDER BY v.page,g.id,c.r,c.c""",(policy,)):
        if target_page and row["page"] != int(target_page[1]):
            continue
        lines = json.loads(row["original"])
        header = row["header"].lower()
        label = clean(lines[row["r"]][0])
        if year:
            headings = " ".join(clean(x) for x in lines[0]).lower()
            wanted = "revised accumulated" if "accumulated" in q else "revised sum insured"
            if ("floater" in headings or "individual" in headings) and not plan:
                continue
            if not re.search(r"after\s+"+year[1]+r"\s+years?\b", headings) or wanted not in header:
                continue
            label = f"After {year[1]} year(s) · {label}"
        elif plan:
            notes = json.loads(row["notes"])
            preceding = notes.get("before", []) if isinstance(notes,dict) else []
            if not preceding or plan[1] not in clean(preceding[-1]["text"]).lower():
                continue
            if "limit" not in label.lower() or not re.fullmatch(r"\s*"+re.escape(amount[1])+r"\s*(?:lac|lakh)s?",header):
                continue
            label = plan[1].title()+" · "+label
        else:
            if not re.search("sum\\s*insured",clean(lines[0][0]),re.I):
                continue
            if not axis or not axis <= terms(header):
                continue
            if not re.fullmatch(r"(?:rs\.?\s*)?"+str(int(float(amount[1])*100000))+r"(?:/-)?",label.lower().replace(",","")):
                continue
        hits.append(dict(id=row["id"],row=row["r"],col=row["c"],label=label,notes=json.loads(row["notes"])))
    if len(hits)==1:
        return True, hits[0]
    return bool(year or plan or hits), None
