"""Edition-local clause search. No evaluation data or model output is read."""
import re
from functools import lru_cache
from itertools import zip_longest

# Prefer operative time rules over definitions, headings and optional changes.
TOPICS = {
    "pre-existing": r"\b(?:pre[\s-]*existing|ped)\b",
    "initial wait": r"(?:first|initial|within)\s+(?:the\s+)?(?:30|thirty)\s+days?|initial waiting",
    "grace": r"\bgrace\s+period",
    "free look": r"\bfree[\s-]*look",
    "revival": r"\brevival period",
}
DURATION = re.compile(r"\b(?:\d+|thirty|fifteen|one|two|three|four|five)\s*(?:\(\w+\)\s*)?(?:days?|months?|years?)\b",re.I)

def topics(text):
    return [k for k,pat in TOPICS.items() if re.search(pat,text,re.I)]

def parts(q):
    segments = [x.strip() for x in re.split(r'\?+|;|\band\s+(?=how |what |when |which |is |does )',q,flags=re.I) if x.strip()]
    if len(segments)==1 and len(topics(q))>1 and re.search(r'\band\b|,|&',q,re.I):
        segments=[s.strip() for s in re.split(r'\band\b|,|&',q,flags=re.I) if s.strip()]
    return segments if 1<len(segments)<=4 else [q]

@lru_cache(maxsize=64)
def rules(policy):
    from retrieval.contract import checked
    groups={name:[] for name in TOPICS}
    for u in checked(policy).values():
        t=u['text'].lower()
        if not DURATION.search(t):continue
        for key in topics(t):
            value=0
            if key in ('pre-existing','initial wait'):
                value+=4*bool(re.search('exclud|not payable|not covered',t))
                value+=2*('treatment' in t)
                value+=('continuous' in t if key=='pre-existing' else 'illness' in t)
            else:
                value+=3*bool(re.search('allowed|from the date|renew|period of|granted',t))
            value-=3*bool(re.search('optional|additional premium|reduction|waiver',t))
            if value>0:groups[key].append((value,u))
    return {k:[u for _,u in sorted(v,key=lambda pair:-pair[0])[:4]] for k,v in groups.items()}

def rank(p,q,fetch,rerank=None):
    streams=[]
    for part in parts(q):
        hits=fetch(part)
        if rerank and hits:
            hits=rerank(part,hits[:10])+hits[10:]
        keys=topics(part)
        if keys and not re.search(r'\b(defin\w*|meaning|waiv\w*|reduc\w*)\b',part,re.I):
            anchors=[dict(ids=[u['id']],text=u['text'],score=0.,basis='duration clause')
                     for key in keys for u in rules(p)[key]]
            hits=anchors+hits
        distinct={}
        for h in hits:distinct.setdefault(h['ids'][0],h)
        streams.append(list(distinct.values()))
    # Keep each clause represented before filling the remaining budget.
    unique={}
    for group in zip_longest(*streams):
        for h in group:
            if h:unique.setdefault(h['ids'][0],h)
    return list(unique.values())
