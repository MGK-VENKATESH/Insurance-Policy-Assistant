"""Local chat persistence and transport. Live feedback never enters evaluation data."""
from fastapi import HTTPException,Request
from fastapi.responses import StreamingResponse,FileResponse
from pydantic import BaseModel,Field,ConfigDict
from typing import Literal
from agent import dialog,routing
import uuid,time,json,asyncio,psutil
from datetime import datetime
from pathlib import Path
from corpus import read
Method=Literal['naive','bm25','dense','hybrid','bge','graph']
class Prompt(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')
    question:str=Field(min_length=2,max_length=800)
    thread:str=''
    upload:str=Field(default='',pattern=r'^(?:pdf-[0-9a-f]{64})?$')
    policy:str=''
    other:str=''
    clause:str=''
    category:str=''
    insurer:str=''
    top:int=Field(default=6,ge=1,le=20)
    chunking:Literal['structure','fixed','overlap']='structure'
    methods:list[Method]=Field(default_factory=list,max_length=6)
    rerank:bool=False
    regenerate:bool=False
    pipeline:Literal['direct','intent','context','validated']='validated'
class Title(BaseModel):
    title:str=Field(min_length=1,max_length=90)
class Rating(BaseModel):
    reason:Literal['Helpful','Not helpful','Incorrect policy','Missing exclusion','Incorrect citation','Incomplete answer','Other','Irrelevant answer','Incorrect conversation context','Incomplete explanation']
    note:str=Field(default='',max_length=500)
def packet(**obj):return json.dumps(obj,ensure_ascii=False)+'\n'
def step(g):
    try:return False,next(g)
    except StopIteration as e:return True,e.value
def attach(app,sql,lock,settings):
    from agent import uploads
    uploads.attach(app,sql)
    sql('CREATE TABLE IF NOT EXISTS dialogue(id TEXT PRIMARY KEY,title TEXT,updated TEXT,body TEXT)')
    sql('CREATE TABLE IF NOT EXISTS reactions(turn TEXT PRIMARY KEY,thread TEXT,reason TEXT,note TEXT)')
    @app.get('/chat.js')
    def script():return FileResponse('web/chat.js',media_type='text/javascript')
    @app.get('/chat.css')
    def css():return FileResponse('web/chat.css',media_type='text/css')
    @app.get('/api/chats')
    def chats():
        return [dict(id=i,title=t,updated=u) for i,t,u in sql('SELECT id,title,updated FROM dialogue ORDER BY updated DESC')]
    @app.get('/api/chats/{key}')
    def get(key:str):
        a=sql('SELECT title,body FROM dialogue WHERE id=?',(key,))
        if not a:raise HTTPException(404,'Chat unavailable')
        return dict(id=key,title=a[0][0],turns=json.loads(a[0][1]),feedback=dict(sql('SELECT turn,reason FROM reactions WHERE thread=?',(key,))))
    @app.post('/api/chats/{key}/rename')
    def rename(key:str,x:Title):
        if not x.title.strip():raise HTTPException(422,'Enter a title')
        sql('UPDATE dialogue SET title=? WHERE id=?',(x.title.strip(),key));return get(key)
    @app.delete('/api/chats/{key}')
    def delete(key:str,request:Request):
        if request.headers.get('x-confirm')!='delete':raise HTTPException(409,'Confirmation required')
        sql('DELETE FROM dialogue WHERE id=?',(key,));sql('DELETE FROM reactions WHERE thread=?',(key,))
        return dict(deleted=key)
    @app.post('/api/chats/{key}/feedback/{turn}')
    def feedback(key:str,turn:str,x:Rating):
        if not any(t['id']==turn for t in get(key)['turns']):raise HTTPException(404)
        sql('INSERT OR REPLACE INTO reactions VALUES(?,?,?,?)',(turn,key,x.reason,x.note));return x
    @app.get('/api/activity')
    def activity():
        a=[]
        for key,body in sql('SELECT id,body FROM dialogue'):
            for t in json.loads(body):
                a.append(dict(thread=key,**{k:t[k] for k in ('time','question','status','ms','id')}))
        a.sort(key=lambda x:x['time'],reverse=True)
        return dict(registry=len(dialog.registry),chats=len(chats()),queries=len(a),average=round(sum(x['ms'] for x in a)/len(a),1) if a else None,
            statuses=dialog.Counter(x['status'] for x in a),feedback=dict(sql('SELECT reason,count(*) FROM reactions GROUP BY reason')),recent=a[:100],failures=[x for x in a if x['status']!='answer'][:50])
    @app.get('/api/benchmarks')
    def benchmarks(full:bool=False):
        return read('eval/v2/questions.jsonl' if full else 'eval/v2/lab.jsonl')
    @app.get('/api/benchmark-results/{qid}')
    def saved_scores(qid:str):
        return [r for r in read('eval/v2/rankings.jsonl') if r['id']==qid]
    ephemeral={}
    @app.post('/api/converse')
    async def converse(x:Prompt,request:Request):
        if any(p and p not in dialog.P for p in [x.policy,x.other]) or x.clause and not x.clause.startswith(x.policy+':'):raise HTTPException(422,'Invalid edition or clause')
        if x.other and (not x.policy or x.other==x.policy):raise HTTPException(422,'Select two different policies')
        if x.insurer and x.insurer not in dialog.active:raise HTTPException(422,'Unknown insurer')
        if x.category and x.category not in {r['category'] for r in dialog.P.values()}:raise HTTPException(422,'Invalid category')
        if x.thread and x.methods:raise HTTPException(422,'Run custom experiments separately')
        cfg=settings()
        prior=(ephemeral[x.thread] if x.thread in ephemeral else get(x.thread)['turns']) if x.thread else []
        if not x.methods:x=x.model_copy(update={'top':cfg['top'],'rerank':cfg['chat_bge']})
        if x.regenerate:
            if not prior:raise HTTPException(422,'No previous question')
            x=Prompt(**prior[-1]['input']).model_copy(update={'thread':x.thread,'regenerate':True})
        if x.upload:
            if x.methods or x.policy or x.other or x.insurer or x.category or x.clause:raise HTTPException(422,'Detach the PDF before applying library filters.')
            uploads.info(sql,x.upload)
        prev=prior[-1]['previous'] if x.regenerate else prior[-1]['context'] if prior else {}
        key=x.thread or uuid.uuid4().hex
        async def events():
            cpu=time.process_time();start=time.perf_counter();runs=[];ctx={};failure=''
            if not lock.acquire(blocking=False):
                yield packet(error='Another request is running. Please retry shortly.');return
            try:
                yield packet(progress='Understanding question')
                methods=x.methods or [cfg['mode']]
                yield packet(progress='Identifying relevant policies')
                ctx=await asyncio.to_thread(routing.route,x,prev,cfg)
                if ctx.get('route')=='pdf':
                    yield packet(progress='Searching the attached PDF and checking relevant clauses…')
                    ctx['pdf']=uploads.info(sql,x.upload)
                    yield packet(progress='Ranking passages and checking the answer against the PDF…')
                    runs.append(await asyncio.to_thread(uploads.answer,sql,x,prev,ctx,cfg))
                elif ctx['status']=='ready':
                    for method in dict.fromkeys(methods):
                        g=dialog.run(x,ctx,method,cfg)
                        try:
                            while True:
                                if await request.is_disconnected():return
                                done,value=await asyncio.to_thread(step,g)
                                if done:runs.append(value);break
                                yield packet(progress=value,method=method)
                        except Exception as ex:
                            runs.append(dict(method=method,status='failed',error=type(ex).__name__+' · Check the local model, index or graph service.',documents=[],metrics=None))
                status=next((r['status'] for r in runs if r['status']!='answer'),'answer') if runs else ctx['status']
            except Exception as ex:
                failure=type(ex).__name__+' · Could not complete the request. Please try again.';status='failed'
            finally:lock.release()
            if await request.is_disconnected():return
            ctx['references']=[u['id'] for r in runs for d in r['documents'] for u in d['citations']]
            if 'state' in ctx:ctx['state']['references']=ctx['references']
            turn=dict(resources=dict(cpu_seconds=time.process_time()-cpu,rss_mb=psutil.Process().memory_info().rss/1e6),thread=key,persisted=bool(cfg['persist'] and not x.methods and key not in ephemeral),id=uuid.uuid4().hex,time=datetime.now().isoformat(timespec='milliseconds'),snapshot=dialog.live.snap,question=x.question,input=x.model_dump(),previous=prev,context=ctx,status=status,runs=runs,error=failure,ms=dialog.elapsed(start))
            if not x.methods and not turn['persisted']:
                ephemeral[key]=[*prior,turn][-30:]
                if len(ephemeral)>16:ephemeral.pop(next(iter(ephemeral)))
            elif not x.methods:
                body=json.dumps([*prior,turn])
                if x.thread:
                    sql('UPDATE dialogue SET updated=?,body=? WHERE id=?',(turn['time'],body,key))
                else:sql('INSERT INTO dialogue VALUES(?,?,?,?)',(key,x.question[:64],turn['time'],body))
            yield packet(result=turn,thread=key if not x.methods else '')
        return StreamingResponse(events(),media_type='application/x-ndjson',headers={'Cache-Control':'no-store'})

