"""T13 retrieval contract. No user uploads or unpublished OCR candidates."""
import time
from functools import lru_cache
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field
from agent import dialog as d
from agent.ocr import pdf_lock

class Search(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    policy:str
    query:str=Field(min_length=2,max_length=800)
    k:int=Field(5,ge=1,le=20)
    role:Literal['reader','researcher']='reader'
    version:str=''
    language:str=''
    effective_date:str=''
    insurer_id:str=''
    rerank:bool=False
    regions:bool=False

class Hit(BaseModel):
    id:str
    text:str
    score:float
    page:int
    bbox:list[float]|None
    acl:Literal['local-library']='local-library'
    tags:list[str]
    section:str

class Result(BaseModel):
    snapshot:str
    policy:str
    version:str|None
    hits:list[Hit]
    restrictions:dict[str,list[str]]
    ms:float

@lru_cache(maxsize=32)
def checked(p):
    doc=d.live.load(p)
    return {u['id']:u for u in doc['units'] if d.verify(p,u,doc['pages'])}

@lru_cache(maxsize=512)
def bbox(p,i):
    import pymupdf as m
    u=checked(p)[i]
    with pdf_lock,m.open(d.P[p]['file']) as pdf:
        page=pdf[u['page']-1]
        regions=page.search_for(u['text'])
        if not regions:return None
        rect=m.Rect(regions[0])
        for region in regions[1:]:rect.include_rect(region)
        return list(rect)

@lru_cache(maxsize=256)
def ordered(policy,query,rerank):
    # Cache only local library rankings in RAM. Never store uploads or human labels.
    from retrieval.clauses import rank
    return tuple(rank(policy,query,lambda q:d.retrieve(policy,q,'hybrid','structure',20),
                      d.rerank if rerank else None))

def retrieve(x,v6=False):
    start=time.perf_counter()
    p=x.policy;r=d.P.get(p)
    if not r or any(getattr(x,k) and getattr(x,k)!=r.get(k) for k in ('insurer_id','version','language','effective_date')):
        raise HTTPException(404,'No library edition matched all filters.')
    names,codes=d.scope(x.query)
    if names-{r['insurer_id']} or (codes and p not in codes) or d.bad.search(x.query):
        raise HTTPException(422,'Check the question and selected edition.')
    units=checked(p)
    def fetch(q):return d.retrieve(p,q,'hybrid','structure',x.k)
    if v6:
        ranked=ordered(p,x.query,x.rerank)
    else:
        ranked=fetch(x.query)
        if x.rerank:ranked=d.rerank(x.query,ranked[:max(x.k,10)])
    hits=[]
    for h in ranked[:x.k]:
        i=h['ids'][0]
        if i not in units:continue
        u=units[i]
        hits.append(Hit(id=i,text=u['text'],score=1/(1+len(hits)) if v6 else h.get('rerank',h['score']),page=u['page'],
                        bbox=bbox(p,i) if x.regions else None,tags=u['tags'],section=u.get('section') or ''))
    facets=d.restrictions(units,d.keywords(x.query))
    return Result(snapshot=d.live.snap,policy=p,version=r.get('version'),hits=hits,
                  restrictions=facets,ms=d.elapsed(start))

def attach(app,lock):
    @app.post('/api/v5/retrieve',response_model=Result)
    def search(x:Search):
        # Roles are descriptive. Both have identical local read-only access.
        with lock:return retrieve(x)

    @app.post('/api/v6/retrieve',response_model=Result)
    def search_v6(x:Search):
        """V6 score is reciprocal final rank after merging clause streams."""
        with lock:return retrieve(x,True)
