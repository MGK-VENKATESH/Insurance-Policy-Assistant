"""Loopback-only CO3 API. Run from the repository root."""
from fastapi import Request,FastAPI,HTTPException
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel,Field
from typing import Literal
from agent.assistant import *
from live_corpus import policies,root,snap
import corpus as frozen_lab
from retrieval.release_graph import connect,traverse
from datetime import datetime
from contextlib import closing
import hashlib
import os,sqlite3,socket,csv,threading
app=FastAPI(title='PolicyLens · T13',version=json.loads(Path('config/v92.json').read_text())['version'])
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','testserver'])
V=Path('eval/v2')
R=V/'reports'
def artifact(file,default=None):return json.loads(file.read_text()) if file.exists() else default
sample=artifact(V/'subset.json')
assert sample['snapshot']==snap and all(r.get('snapshot')==snap for r in policies.values())
questions={q['id']:q for q in read(V/'lab.jsonl')}
methods=['fixed','overlap','dense','bm25','hybrid','bge5','bge3','bge','graph']
lock=threading.Lock()
def sql(stmt,args=()):
    with closing(sqlite3.connect(D/os.getenv('POLICY_DB','workspace-'+snap+'.sqlite'),timeout=4)) as db:
        result=db.execute(stmt,args).fetchall()
        db.commit();return result
sql('CREATE TABLE IF NOT EXISTS log(kind TEXT, payload TEXT)')
class Settings(BaseModel):
    mode:Literal['hybrid','bge']='hybrid'
    generator:Literal['quotes','qwen']='quotes'
    count:int=Field(3,ge=1,le=5)
    dark:bool=False
    model:str='qwen2.5:3b'
    context_size:int=Field(3072,ge=2048,le=4096)
    temperature:float=Field(0,ge=0,le=0.5)
    max_tokens:int=Field(256,ge=96,le=512)
    timeout:int=Field(50,ge=5,le=120)
    top:int=Field(6,ge=3,le=12)
    chat_bge:bool=True
    automatic:bool=True
    persist:bool=True
    verbosity:Literal['concise','detailed']='concise'
    relevance:Literal['standard','strict']='standard'
    insurer:str=''
    category:str=''
class Input(BaseModel):
    baseline:bool=False
    policy:str='auto'
    question:str=Field(min_length=2,max_length=400)
class Compare(Input):
    other:str
def save(kind,x):
    sql('INSERT INTO log VALUES(?,?)',(kind,json.dumps(x)))
def recent(kind,n=60):
    return [json.loads(x[0]) for x in sql('SELECT payload FROM log WHERE kind=? ORDER BY rowid DESC LIMIT ?',(kind,n))]
@app.get('/api/settings')
def settings():return Settings(**(recent('settings',1) or [{}])[0]).model_dump()
@app.get('/api/model')
def model_status():
    from agent.generation import health
    from agent.routing import profile
    from huggingface_hub import try_to_load_from_cache
    cached=try_to_load_from_cache('sentence-transformers/all-MiniLM-L6-v2','config.json')
    return dict(encoder_available=isinstance(cached,str),**health(),profile=profile(),evaluation=artifact(Path('docs/v4/metrics.json')))
@app.post('/api/settings')
def configure(s:Settings):
    if s.model!=settings()['model'] and s.model not in model_status()['models']:raise HTTPException(422,'Select an installed local generation model')
    if not library(insurer_id=s.insurer,category=s.category):raise HTTPException(422,'No matching edition')
    save('settings',s.model_dump());return s
def valid(p):
    if p not in policies:raise HTTPException(404,'Unknown policy edition')
    return policies[p]
def indexed(p):
    return (root/f'{p}-structure.npy').exists() and (root/f'{p}-structure.jsonl').exists()
@app.get('/api/policies')
def library(insurer:str='',kind:str='',insurer_id:str='',sector:str='',category:str='',subcategory:str='',version:str='',uin:str='',effective_date:str='',q:str='',sort:Literal['name','pages','units','id','insurer','original']='original',offset:int=0,limit:int=0):
    filters=locals().copy()
    a=[dict(**r,indexed=indexed(p)) for p,r in policies.items() if insurer.casefold() in r['insurer'].casefold()
       and all(not filters[k] or r.get(k)==filters[k] for k in ('kind','insurer_id','sector','category','subcategory','version','uin','effective_date'))
       and q.casefold() in ' '.join([r['name'],r['insurer'],r['uin'] or '',p,*r['aliases']]).casefold()]
    if sort!='original':a.sort(key=lambda r:r[sort])
    return a[max(offset,0):][:limit if limit>0 else None]
@app.get('/api/policies/{p}')
def detail(p:str):return valid(p)
@app.get('/api/policies/{p}/clauses')
def clauses(p:str,q:str='',tag:str=''):
    valid(p);return [evidence(u) for u in live.load(p)['units'] if (not tag or tag in u['tags']) and q.lower() in u['text'].lower()]
@app.get('/api/pdf/{p}')
def pdf(p:str):return FileResponse(valid(p)['file'],media_type='application/pdf')
@app.get('/health')
@app.get('/api/health')
def health():
    def live(port):
        try:
            with socket.create_connection(('127.0.0.1',port),timeout=.4):return True
        except OSError:return False
    return dict(version=app.version, sparse='bm25s' if os.getenv('POLICY_BM25S65')=='1' else 'rank-bm25',
                query_batching=contract.BATCH_ENABLED, tiny_prepared=getattr(app.state,'tiny_prepared',False),
                library_prepared=getattr(app.state,'library_prepared',False),
                snapshot=snap,refresh='active' if (D/'active').read_text().strip()==snap else 'restart required',indexed=sum(indexed(p) for p in policies),ollama=live(11434),neo4j=live(17687),bge=Path('.runtime/bge/model.safetensors').exists())
@app.get('/api/overview')
def overview():
    from agent.selection import rows
    meta=rows()
    a=[dict(r,product_id=meta[r['id']]['product'],product_label=meta[r['id']]['product_label']) if r['id'] in meta else r for r in library()]
    return dict(sample=sample,graph=artifact(V/'graph.json'),historical=artifact(Path('eval/reports/summary.json')),sectors=Counter(r['sector'] for r in a),inactive=len(read('docs/upgrade/inactive.jsonl')),evaluation=len(read(V/'questions.jsonl')),groups=read(R/'groups.jsonl') if (R/'groups.jsonl').exists() else [],live_results=artifact(V/'live-summary.json') if (V/'live.jsonl').exists() and snap in (V/'live-summary.json').read_text() else None,expanded_results=json.loads(Path('eval/v2/summary.json').read_text()) if Path('eval/v2/summary.json').exists() and (D/'active').exists() else [],policies=a,insurers=Counter(r['insurer'] for r in a),kinds=Counter(r['kind'] for r in a),lab_snapshot=frozen_lab.snap,default=subset[4],settings=settings(),snapshot=snap,indexed=sum(r['indexed'] for r in a),units=sum(r['units'] for r in a if r['indexed']),pages=sum(r['pages'] for r in a),categories=Counter(r['category'] for r in a),books=len(list(Path('notebooks').glob('Lab_*.ipynb'))),triples=artifact(V/'graph.json')['mentions'],results=artifact(R/'summary.json',[]),paired=artifact(R/'paired.json',{}),questions=[dict(id=k,question=v['question']) for k,v in questions.items()],config=json.loads(Path('config/current.json').read_text()))
def handle(p,q,kind="query"):
    if p=='auto':
        names,codes=scope(q)
        options=[i for i,r in policies.items() if (not names or r['insurer_id'] in names) and (i in codes if codes else r['name'].casefold() in q.casefold())]
        if len(options)!=1:raise HTTPException(422,'Select an edition or enter a unique product name or UIN.')
        p=options[0]
    row=valid(p)
    if artifact(Path('config/current.json')).get('snapshot')!=snap:raise HTTPException(409,'Index configuration mismatch')
    if not indexed(p):raise HTTPException(409,'Document requires review or indexing')
    config={k:v for k,v in settings().items() if k in ('mode','generator','count')}
    if not lock.acquire(timeout=10):raise HTTPException(503,'Busy, retry shortly')
    try:r=ask(p,q,**config)
    except (OSError,RuntimeError,ValueError) as exc:
        save('error',dict(policy=p,error=type(exc).__name__))
        raise HTTPException(503,'Local retrieval unavailable. Check models and index.') from exc
    finally:lock.release()
    r.update(insurer_id=row['insurer_id'],category=row['category'],document_ids=[p],uin=row['uin'],source=row['source'],version=row['version'],configuration=config,citations_verified=bool(r['primary']))
    safe_q=next((x['question'] for x in questions.values() if x['question']==q),'[redacted]')
    save(kind,dict(time=datetime.now().isoformat(timespec='seconds'),question=safe_q,**{k:v for k,v in r.items() if k!='related'},restrictions={k:[x['id'] for x in v] for k,v in r['related'].items()}))
    return r
from agent import observe82, graph9
graph9.install()
observe82.install_tools()


def automatic_settings():
    return dict(settings(),_v91=True,_v92=True,_corrective=os.getenv("POLICY_CORRECTIVE","1")!="0")
app.add_middleware(observe82.Observe)

@app.get('/api/release91')
def release91():
    folder=Path("docs/v9.1")
    data={name:artifact(folder/(name+".json"),{}) for name in ("regression","development","load","security","comparison")}
    run=data["development"].get("run")
    if not run or data["regression"].get("run")!=run:
        return {"available":False}
    return dict(available=True,**data)


@app.get('/api/release92')
def release92():
    folder=Path("docs/v9.2")
    # Allow-list aggregates only. Private review packets and questions never enter this response.
    data={name:artifact(folder/(name+".json"),{}) for name in (
        "regression","development","load","trials","security","comparison","probes","retrieval")}
    run=data["development"].get("run")
    if not run or any(data[k] and data[k].get("run")!=run for k in ("regression","comparison","probes","retrieval")):
        return {"available":False}
    prior=release91()
    if not prior["available"]:
        return {"available":False}
    return dict(available=True,previous=prior,**data)


@app.get('/api/correction')
def correction_report():
    # Only versioned aggregate diagnostics. This endpoint never opens review or trace storage.
    names=("development","regression","visual","probes")
    try:
        reports={name:artifact(Path("docs/v9")/(name+".json"),{}) for name in names}
        run=reports["development"].get("run")
        if not run or any(reports[k].get("run")!=run for k in names[:3]):
            return {"available":False}
        if reports["probes"].get("run")!=run:
            reports["probes"]={}
        return dict(available=True,enabled=automatic_settings()["_corrective"],**reports)
    except (ValueError,OSError,AttributeError):
        return {"available":False}


@app.get('/api/observability')
def observability(traffic: Literal["live","synthetic"]="live"):
    from agent.monitor82 import overview
    return overview(traffic)


@app.post('/ask')
@app.post('/api/ask')
def answer(x:Input,request:Request):
    if x.baseline:
        from agent.baseline import answer as generate
        valid(x.policy)
        with lock:
            result=generate(x.policy,x.question,settings())
        observe82.chat_result('answer' if result["sources"] else 'abstain','baseline')
        return result
    from agent.automatic8 import api
    with lock:
        r=api(x.question,x.policy,automatic_settings())
        if "sentence_citations" in r:
            r["citations_verified"]=bool(r["sentence_citations"])
    # Keep user text and evidence out of telemetry. Saved chat remains local.
    save("benchmark" if request.headers.get("x-lab") else "query",
         dict(time=datetime.now().isoformat(timespec="seconds"),question="[redacted]",
              policy=r["policy"],status=r["status"],ms=r["ms"],method=r["method"],
              primary=[],related={},message="See local chat for answer details."))
    return r
@app.post('/api/compare')
def compare(x:Compare):
    valid(x.policy)
    if x.policy==x.other:raise HTTPException(422,'Select distinct documents')
    valid(x.other);return [handle(p,x.question) for p in [x.policy,x.other]]
@app.get('/api/history')
def history():return recent('query')
@app.get('/api/metrics')
def metrics():
    a=[x['ms'] for x in recent('query',500)]
    return dict(index_seconds=sum(float(x.read_text()) for x in root.glob('*.ready')),load=json.loads((R/'load.json').read_text()) if (R/'load.json').exists() else None,count=len(a),mb=round(sum(f.stat().st_size for f in root.glob('*.npy'))/1e6,1),**{f'p{i}':round(float(np.percentile(a,i)),2) if a else None for i in [50,95,99]})
@app.get('/api/graph')
def graph(p:str='',rel:str='',term:str=''):
    if p:valid(p)
    edges=[e for e in read(V/'triples.jsonl') if e['snapshot']==snap and e['policy'] in policies and (not p or e['policy']==p) and (not rel or e['rel']==rel) and term.casefold() in e['term']]
    return [dict(**e,evidence=dict(id=e['id'],policy=e['policy'],page=e['page'],text=e['text'])) for e in edges]
@app.get('/api/results.{ext}')
def results(ext:Literal['csv','json']):return FileResponse(R/f'summary.{ext}',filename=f'summary.{ext}')
@app.get('/api/labs/{i}')
def lab(i:int):
    if i not in range(1,7):raise HTTPException(404)
    return FileResponse(f'notebooks/Lab_{i}.ipynb',filename=f'Lab_{i}.ipynb')
@app.get('/api/failures')
def failures():
    with open('docs/failures.csv') as f:return dict(cases=list(csv.DictReader(f)),probes=read(R/'probes.jsonl'))
def check(m,k):
    if m not in methods or k not in questions:raise HTTPException(404)
    return questions[k]
@app.get('/api/experiment/{m}/{k}')
def result(m:str,k:str):
    check(m,k);return next(r for r in read(R/f'{m}.jsonl') if r['id']==k)
@app.post('/api/experiment/{m}/{k}')
def replay(m:str,k:str):
    c=check(m,k);p=c['policy'];q=c['question'];cfg=json.loads(Path('config/current.json').read_text())
    t=time.perf_counter()
    try:
        with lock:
            hits=search(p,q,'dense' if m in ['fixed','dense','overlap'] else 'bm25' if m=='bm25' else 'hybrid',m if m in ['fixed','overlap'] else 'structure',cfg['k'],cfg['depth'],directory=root)
            if m.startswith('bge') or m=='graph':hits=rerank(q,hits[:5 if m=='bge5' else 10])
            if m=='graph':
                with connect() as db:ids=traverse(db,p,[x for x in tokens(q) if len(x)>3])
                us={u['id']:u for u in live.load(p)['units']}
                hits=[dict(ids=[i],text=us[i]['text']) for i in ids]+[h for h in hits if h['ids'][0] not in ids]
    except Exception as e:raise HTTPException(503,'Check local model or graph service') from e
    out=dict(method=m,id=k,ms=elapsed(t),retrieved_contexts=[h['text'] for h in hits[:3 if m=='bge3' else 5]],ranking=[{a:b for a,b in h.items() if a!='text'} for h in hits])
    save('run',out);return out
@app.get('/research',include_in_schema=False)
def research_bookmark():
    return RedirectResponse('/',status_code=303)
@app.get('/')
def page():
    # Keep a cached UI from mixing an older sidebar with newer chat controls.
    web = Path('web')
    html = (web / 'index.html').read_text(encoding='utf-8')
    for asset in web.iterdir():
        url = f'"/{asset.name}"'
        if asset.suffix in {'.js', '.css'} and url in html:
            revision = hashlib.sha256(asset.read_bytes()).hexdigest()[:16]
            html = html.replace(url, f'"/{asset.name}?v={revision}"')
    return HTMLResponse(html, headers={'Cache-Control': 'no-store'})
@app.get('/app.js')
def js():return FileResponse('web/app.js')
@app.get('/charts.js')
def charts():return FileResponse('node_modules/echarts/dist/echarts.min.js')

from agent.conversations import attach
attach(app,sql,lock,automatic_settings)
from retrieval import contract
contract.attach(app,lock)
from agent.room65 import router as room_router
app.include_router(room_router)
from agent.visual7 import router as visual_router
app.include_router(visual_router)

from agent.review import router as review_router
app.include_router(review_router)

from agent import studio
studio.attach(app,sql)
