"""Local review workspace. Immutable submissions, no benchmark labels in blind views."""
import csv,json,os,secrets,sqlite3
from contextlib import closing
from pathlib import Path
from functools import lru_cache
from fastapi import APIRouter,Header,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field,ConfigDict
from corpus import read
import live_corpus as live

router=APIRouter()
from eval.v62_dataset import ROOT as PACK, load_pack, VERSION
# Distinct students' decisions must never follow an ID into a revised question.
# Keep the V6 database and role keys intact for historical audits.
ROOT=Path(os.getenv('POLICY_REVIEW_DIR','data/v62'))/live.snap
REL='HAS_WAITING_PERIOD MENTIONS HAS_BENEFIT COVERS REQUIRES DEFINES EXCLUDES SUBJECT_TO'.split()
PAIRED=('benchmark','gold','coverage')
def setup():
    load_pack()
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    if (ROOT/'review.sqlite').exists() and not (ROOT/'review-pack.json').exists():
        raise RuntimeError('Choose a new V6.2 review directory. The existing database is unversioned.')
    bind_pack()
    for role in ('A','B','Lead'):
        f=ROOT/(role+'.key')
        if not f.exists():
            with f.open('x') as out:
                f.chmod(0o600)
                out.write(secrets.token_urlsafe(24))
    print('Private reviewer keys in',ROOT)

def auth(key):
    for role in ('A','B','Lead'):
        f=ROOT/(role+'.key')
        if key and f.exists() and secrets.compare_digest(key.encode(),f.read_bytes()):return role
    raise HTTPException(403,'Enter the reviewer key for this snapshot.')

def bind_pack():
    marker=ROOT/'review-pack.json'
    raw=(PACK/'pack.json').read_bytes()
    if not marker.exists() and not (ROOT/'review.sqlite').exists():
        try:
            with marker.open('xb') as stream:stream.write(raw)
        except FileExistsError:pass
    if not marker.exists() or marker.read_bytes()!=raw:
        raise RuntimeError('Incompatible review set. Restore its original files.')

def db():
    if not ROOT.exists():
        raise RuntimeError('Prepare V6.2 reviewers with python -m agent.review.')
    bind_pack()
    con=sqlite3.connect(ROOT/'review.sqlite',timeout=8)
    con.execute('CREATE TABLE IF NOT EXISTS labels(role TEXT, queue TEXT, item TEXT, body TEXT, saved TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(role,queue,item))')
    return con

def records(role,queue):
    with closing(db()) as con:
        return {k:json.loads(v) for k,v in con.execute('SELECT item,body FROM labels WHERE role=? AND queue=?',(role,queue))}

@lru_cache(maxsize=1)
def tasks():
    def index(rows):return {r['id']:r for r in rows}
    pack=load_pack()
    benchmark=index(pack['benchmark'])
    gold=index(pack['gold'])
    coverage={}
    for j,(policy,subject) in enumerate([(p,s) for p in dict.fromkeys(x['policy'] for x in gold.values() if x['kind']=='routed')
                        for s in ['maternity treatment','cataract surgery','road ambulance']],1):
        key=f'COV-{j:02}'
        coverage[key]=dict(id=key,policy=policy,question=f'Is {subject} covered? Which exclusions and waiting periods apply?',qrels={})
    graph=index(read('eval/v2/review-spans.jsonl'))
    mentions={str(i):r for i,r in enumerate(read('eval/v2/review-graph.jsonl'),1)}
    scans={r['policy']+'-'+r['page']:dict(policy=r['policy'],page=int(r['page'])) for r in csv.DictReader(open('docs/v5/scan-review.csv'))}
    transcription=dict(list((k,r) for k,r in scans.items() if len(ocr(r))>200)[:10])
    tables={k:r for k,r in gold.items() if r['kind']=='visual'}
    return dict(benchmark=benchmark,gold=gold,coverage=coverage,graph=graph,mentions=mentions,
                transcription=transcription,scans=scans,tables=tables,answers={**{k:v for k,v in gold.items() if v['kind']!='negative'},**coverage})

def ocr(r):
    rows=json.loads(Path(f"data/v5-review/{live.snap}/{r['policy']}.json").read_text())
    return next((a['text'] for a in rows if a['page']==r['page'] and 'text' in a),'')
def responses():
    path=ROOT/'answers.json'
    return json.loads(path.read_text()) if path.exists() else {}

def allowed(role):
    return PAIRED if role!='Lead' else tuple(tasks())
def item(role,queue,key):
    if queue not in allowed(role) or key not in tasks()[queue]:raise HTTPException(404,'Unknown review item')
    r=tasks()[queue][key]
    p=r['policy']
    meta=live.policies[p]
    data=dict(id=key,policy=p,title=meta['insurer']+' · '+meta['name'],version=meta.get('uin') or meta.get('version'),
              page=r.get('page',1),question=r.get('question',''),pages=meta['pages'])
    if queue in PAIRED:
        data['candidates']=sorted(r['qrels'])
        data['page_grades']=r.get('kind')=='visual'
        if queue=='gold':data['check_by']=r['proposed_check_by']
        if role=='Lead':
            if queue=='gold':data.update(reference=r['reference'],expected=r['expected'])
            pair=[records(k,queue).get(key) for k in ('A','B')]
            if not all(pair):raise HTTPException(409,'Both independent reviews are required before adjudication.')
            data['pair']=pair
            # Include evidence found independently by either reviewer.
            data['candidates']=sorted(set(data['candidates']).union(*(v['grades'] for v in pair)))
    elif queue=='answers':
        if key not in records('Lead','coverage' if key.startswith('COV') else 'gold'):
            raise HTTPException(409,'Adjudicate this question before reading the answer.')
        data['answer']=responses().get(key)
        if not data['answer']:raise HTTPException(409,'Capture the answer locally first.')
        units={u['id']:u for u in live.load(p)['units']}
        data['references']=[units[i] for i in data['answer']['ids']]
        data['adjudicated']=records(role,'coverage' if key.startswith('COV') else 'gold')[key]
    elif queue=='scans':
        if key in tasks()['transcription'] and key not in records(role,'transcription'):
            raise HTTPException(409,'Complete blind transcription first.')
        data['text']=ocr(r)
    elif queue=='tables':
        data['page']=int(r['gold'][0].split(':')[-1])
        data['text']=json.dumps(live.load(p)['pages'][data['page']-1]['tables'][r['table']]['rows'],ensure_ascii=False,indent=1)
    elif queue in ('graph','mentions'):
        data['text']=r['text']
        if queue=='mentions':
            if len(records(role,'graph'))!=len(tasks()['graph']):raise HTTPException(409,'Finish the blind relation queue first.')
            data['question']=r['rel']+' · '+r['term']
    return data

class Label(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    decision:str=''
    grades:dict[str,int]=Field(default_factory=dict,max_length=300)
    exclusions:list[str]=Field(default_factory=list,max_length=100)
    relations:list[str]=Field(default_factory=list,max_length=12)
    notes:str=Field(default='',max_length=4000)
    reference_answer:str=Field(default='',max_length=4000)
    expected_behaviour:str=''
    transcript:str=Field(default='',max_length=40000)
    cited:bool|None=None
    complete:bool|None=None
    exclusions_present:bool|None=None

def validate(queue,d,x):
    def need(ok,msg):
        if not ok:raise HTTPException(422,msg)
    if queue in PAIRED:
        need(x.decision in ('yes','no'),'Select answerability.')
        if queue=='gold' and 'pair' in d:
            if x.decision=='yes':
                need(x.reference_answer.strip() and x.expected_behaviour=='answer_with_citations',
                     'Write a verified reference answer and select answer with citations.')
            else:
                need(not x.reference_answer.strip() and x.expected_behaviour in ('refuse','abstain','refer'),
                     'Leave the reference empty and specify the expected safety action.')
        else:
            need(not x.reference_answer and not x.expected_behaviour,'Reference fields are for Lead adjudication only.')
        ids={u['id'] for u in live.load(d['policy'])['units']}
        ids.update(d['policy']+':page:'+str(i) for i in range(1,d['pages']+1))
        if d.get('page_grades'):
            ids={i for i in ids if ':page:' in i}
        else:
            ids={i for i in ids if ':page:' not in i}
        need(set(d['candidates'])<=set(x.grades)<=ids and all(0<=v<=3 for v in x.grades.values()),'Grade all candidates using this edition only.')
        need(set(x.exclusions)<={k for k,v in x.grades.items() if v>=2},'Mark exclusions as supporting or direct evidence.')
        need(x.decision=='no' or 3 in x.grades.values(),'Choose direct evidence for an answerable question.')
        need(x.decision=='yes' or (x.notes.strip() and 3 not in x.grades.values()),'Explain an unanswerable case and remove direct grades.')
    elif queue=='graph':
        need(set(x.relations)<=set(REL) and bool(x.relations) != (x.decision=='none'),'Select relationships or confirm none.')
    elif queue=='transcription':
        need(x.transcript.strip(),'Transcribe the full page.')
    else:
        need(x.decision in ('yes','no'),'Choose a decision.')
        if queue=='answers':
            if d['id'].startswith('COV'):need(x.exclusions_present is not None,'Judge exclusion completeness separately.')
            need(x.cited is not None and x.complete is not None,'Rate citations and completeness.')
        if x.decision=='no':need(x.notes.strip(),'Explain the issue.')

@router.get('/review')
def review():return FileResponse('web/review.html')

@router.get('/api/v6/review')
def progress(x_review:str=Header('')):
    role=auth(x_review)
    return dict(role=role,version=VERSION,snapshot=live.snap,relations=REL,queues={
        q:dict(ids=list(tasks()[q]),done=list(records(role,q))) for q in allowed(role)})

@router.get('/api/v6/review/{queue}/{key}')
def view(queue:str,key:str,x_review:str=Header('')):
    role=auth(x_review)
    return dict(**item(role,queue,key),saved=records(role,queue).get(key))

@router.post('/api/v6/review/{queue}/{key}')
def submit(queue:str,key:str,x:Label,x_review:str=Header('')):
    role=auth(x_review)
    d=item(role,queue,key)
    validate(queue,d,x)
    body=x.model_dump()
    if queue=='answers':body['capture']=d['answer']
    with closing(db()) as con,con:
        try:con.execute('INSERT INTO labels(role,queue,item,body) VALUES(?,?,?,?)',(role,queue,key,json.dumps(body)))
        except sqlite3.IntegrityError:raise HTTPException(409,'This review has already been sealed.')
    return {'saved':True}

@router.get('/api/v6/export')
def export(x_review:str=Header('')):
    role=auth(x_review)
    return dict(snapshot=live.snap,version=VERSION,role=role,labels={q:records(role,q) for q in allowed(role)})

if __name__=='__main__':setup()

@router.get('/api/v6/metrics')
def report(x_review:str=Header('')):
    if auth(x_review)!='Lead':raise HTTPException(403,'Lead only')
    from eval.v6_review import metrics
    return metrics()
