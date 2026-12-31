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
    interactive:bool=False
    visual:bool=False
    assistant_mode:Literal['automatic','comparison','manual']='automatic'
    size:int=Field(default=256,ge=32,le=512)
    overlap:int=Field(default=32,ge=0,le=256)
    threshold:float=Field(default=.45,ge=0,le=1)
    traversal:int=Field(default=2,ge=1,le=3)
    graph_weight:float=Field(default=1,gt=0,le=5)
    llm:str=Field(default='',max_length=120)
    temperature:float=Field(default=0,ge=0,le=.5)
    budget:int=Field(default=3072,ge=2048,le=4096)
    output_limit:int=Field(default=256,ge=96,le=512)
    reranker:Literal['','none','bge']=''
    retrieval:Literal['','bm25','dense','hybrid']=''
    architecture:Literal['','naive','advanced','modular','graph','microsoft','light','property','neo']=''
    solo:bool=False
    confirmed:bool=False
    split:Literal['structure','fixed','overlap','sentence','semantic']='structure'
    fusion_k:int=Field(default=20,ge=1,le=200)
    depth:int=Field(default=20,ge=1,le=40)
    graph_mode:Literal['local','global']='local'
    thread:str=''
    upload:str=Field(default='',pattern=r'^(?:pdf-[0-9a-f]{64})?$')
    policy:str=''
    other:str=''
    clause:str=''
    category:str=''
    sector:str=''
    product:str=Field(default='',max_length=600)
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
    from agent import selection,understand
    @app.get('/filters.js')
    def filter_script():return FileResponse('web/filters.js',media_type='text/javascript')
    @app.post('/api/filters')
    def validate_filters(values:dict[str,str]):
        f,hits,issue=selection.validate(values)
        if not issue and values.get('thread'):
            thread=values['thread']
            get(thread)
            sql('CREATE TABLE IF NOT EXISTS chat_scope(thread TEXT PRIMARY KEY, body TEXT)')
            sql('INSERT OR REPLACE INTO chat_scope VALUES(?,?)',(thread,json.dumps(f)))
        return dict(filters=f,count=len(hits),validation=issue)
    @app.get('/chat.js')
    def script():return FileResponse('web/chat.js',media_type='text/javascript')
    @app.get('/chat.css')
    def css():return FileResponse('web/chat.css',media_type='text/css')
    @app.get('/api/chats')
    def chats():
        return [dict(id=i,title=t,updated=u) for i,t,u in sql('SELECT id,title,updated FROM dialogue ORDER BY updated DESC')]
    def history(key):
        a=sql('SELECT title,body FROM dialogue WHERE id=?',(key,))
        if not a:raise HTTPException(404,'Chat unavailable')
        turns=json.loads(a[0][1])
        sql('CREATE TABLE IF NOT EXISTS chat_scope(thread TEXT PRIMARY KEY, body TEXT)')
        saved=sql('SELECT body FROM chat_scope WHERE thread=?',(key,))
        raw=json.loads(saved[0][0]) if saved else turns[-1]['input'] if turns else {}
        return a[0][0],turns,raw
    @app.get('/api/chats/{key}')
    def get(key:str):
        title,turns,raw=history(key)
        filters,_,issue=selection.validate(raw)
        return dict(id=key,title=title,turns=turns,filters=filters,filter_issue=issue,feedback=dict(sql('SELECT turn,reason FROM reactions WHERE thread=?',(key,))))
    @app.post('/api/chats/{key}/rename')
    def rename(key:str,x:Title):
        if not x.title.strip():raise HTTPException(422,'Enter a title')
        sql('UPDATE dialogue SET title=? WHERE id=?',(x.title.strip(),key));return get(key)
    @app.delete('/api/chats/{key}')
    def delete(key:str,request:Request):
        if request.headers.get('x-confirm')!='delete':raise HTTPException(409,'Confirmation required')
        get(key);sql('DELETE FROM chat_scope WHERE thread=?',(key,))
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
                a.append(dict(thread=key,mode=t['input'].get('assistant_mode','legacy'),
                        retrieval=[r['method'] for r in t['runs']],architecture=[r.get('architecture','legacy') for r in t['runs']],
                        models=[r.get('configuration',{}).get('llm') for r in t['runs']] or [t['context'].get('model')],
                        measured=any(isinstance(v.get('ground_truth'),dict) for r in t['runs'] for v in r.get('traces',[])),**{k:t[k] for k in ('time','question','status','ms','id')}))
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
        if x.visual and (not x.interactive or x.assistant_mode != 'automatic' or x.upload or x.other or x.methods or x.solo):
            raise HTTPException(422,'Visual search needs Automatic chat and one library edition.')
        if not x.interactive:
            clean,_,problem=selection.validate(x.model_dump())
            if problem:raise HTTPException(422,problem)
            x=x.model_copy(update=clean)
        if x.thread and x.methods:raise HTTPException(422,'Run custom experiments separately')
        cfg=settings()
        # Loading history is independent of filter validation. Only a policy turn needs that check.
        prior,saved=[],{}
        if x.thread in ephemeral:
            prior=ephemeral[x.thread]
            saved=prior[-1]['input']
        elif x.thread:
            _,prior,saved=history(x.thread)
        if x.interactive and x.thread and not x.regenerate and not x.upload and not x.model_fields_set.intersection(selection.FIELDS):
            x=x.model_copy(update={k:saved[k] for k in (*selection.FIELDS,'other') if saved.get(k)})
        if x.methods and x.interactive:raise HTTPException(422,'Interactive mode cannot run a legacy batch')
        if not x.methods and not x.interactive:x=x.model_copy(update={'top':cfg['top'],'rerank':cfg['chat_bge']})
        if x.regenerate:
            if not prior:raise HTTPException(422,'No previous question')
            x=Prompt(**prior[-1]['input']).model_copy(update={'thread':x.thread,'regenerate':True})
        if x.upload:
            if x.methods or x.policy or x.other or x.insurer or x.category or x.sector or x.product or x.clause:raise HTTPException(422,'Detach the PDF before applying library filters.')
            uploads.info(sql,x.upload)
        prev=prior[-1]['previous'] if x.regenerate else prior[-1]['context'] if prior else {}
        key=x.thread or uuid.uuid4().hex
        async def events():
            cpu=time.process_time();start=time.perf_counter();runs=[];ctx={};failure=''
            if not lock.acquire(blocking=False):
                from agent.observe82 import chat_result
                chat_result("busy","other")
                yield packet(error='Another request is running. Please retry shortly.');return
            try:
                yield packet(progress='Understanding question')
                methods=x.methods or [cfg['mode']]
                yield packet(progress='Identifying relevant policies')
                if x.interactive:
                    ctx=await asyncio.to_thread(understand.route,x,prev,cfg,prior[:-1] if x.regenerate else prior)
                    if ctx.get('validation'):
                        yield packet(error=ctx['message'],validation=ctx['validation']);return
                else:ctx=await asyncio.to_thread(routing.route,x,prev,cfg)
                if x.interactive and not x.methods:
                    from agent import interactive as ui,comparison
                    from agent import automatic8
                    if automatic8.eligible(x,ctx):
                        yield packet(progress='Checking the sources, exclusions and supporting evidence…')
                        try:
                            runs=await asyncio.to_thread(automatic8.handle,x,ctx,cfg)
                        except PermissionError:
                            ctx.pop('room',None)
                            ctx.update(status='clarify',message='Please check the selected edition and filters. I could not verify this evidence.')
                    elif ctx['route']=='social' or x.question.lower().strip('!. ') in ('ok','okay','how are you','nice','cool','great'):
                        ctx.update(route='social',status='answer',requires_retrieval=False,message='')
                        yield packet(progress='Writing a reply with the local model…')
                        try:
                            async for delta in ui.casual(x,ctx,cfg,prior[:-1] if x.regenerate else prior):
                                yield packet(delta=delta)
                        except Exception:
                            ctx.update(status='failed',message='The local chat model did not respond. Check Ollama and the installed model in Settings.')
                    elif ctx.get('clarification') and ctx['status']=='ready':
                        ctx.update(status='clarify',route='clarify',message='Which edition matches your policy? Choose its UIN below.')
                    elif ctx['status']=='ready':
                        mode=x.assistant_mode
                        if x.solo and mode!='manual':
                            yield packet(error='Architecture pages require a locked manual configuration.');return
                        if mode!='automatic':
                            if mode=='comparison' and not x.retrieval:
                                yield packet(result=dict(pick='method',scope=ctx['policies']));return
                            issue=ui.incompatible(x)
                            if issue:
                                yield packet(error=issue);return
                            if mode=='comparison' and not x.confirmed:
                                yield packet(progress='Retrieving evidence with '+x.retrieval)
                                samples=await asyncio.to_thread(ui.preview,x,ctx,sql)
                                yield packet(result=dict(pick='architecture',preview=samples));return
                        docs=await asyncio.to_thread(ui.corpus,x,ctx,sql)
                        plans=[] if mode=='automatic' else [x]
                        if mode!='manual':
                            yield packet(progress='Checking the question and available evidence')
                            auto,rec=await asyncio.to_thread(comparison.plan,x,ctx,docs,cfg)
                            ctx['recommendation']=rec
                            plans.append(auto)
                        ctx['execution_order']=['selected','recommended'] if mode=='comparison' else [mode]
                        for plan in plans:
                            if await request.is_disconnected():return
                            yield packet(progress='Checking sources · '+plan.retrieval+' / '+plan.architecture)
                            options=dict(cfg,model=plan.llm or cfg['model'],temperature=plan.temperature,context_size=plan.budget,max_tokens=plan.output_limit)
                            runs.append(await asyncio.to_thread(comparison.run,plan,ctx,docs,options))
                            if mode=='comparison' and len(runs)==1:
                                yield packet(verified_branch=runs[0])
                        if mode=='comparison':
                            ctx['agreement']=runs[0]['configuration']==runs[1]['configuration']
                            ctx['verdict']=comparison.verdict(runs)
                elif ctx.get('route')=='pdf':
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
            if ctx.get('room'):
                ctx['references']=[source['id'] for source in ctx['room']['sources']]
            if ctx.get('visual'):
                v=ctx['visual']
                ctx['references']=[r['id'] for r in [v.get('citation'),*v.get('other_regions',[]),*v.get('exclusions',[])] if r]
            if ctx.get('agent') and not ctx.get('room'):
                ctx['references']=list(dict.fromkeys(ctx['references']+[
                    u['id'] for a in ctx['agent'] for u in a['sources']]+[
                    u['id'] for a in ctx['agent'] for c in a['checks'] for u in c.get('exclusions',[])]))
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
            if turn['persisted'] and x.interactive and not x.regenerate and ctx.get('route')!='social':
                f,_,issue=selection.validate(x.model_dump())
                if not issue:
                    sql('CREATE TABLE IF NOT EXISTS chat_scope(thread TEXT PRIMARY KEY, body TEXT)')
                    sql('INSERT OR REPLACE INTO chat_scope VALUES(?,?)',(key,json.dumps(f)))
            from agent.observe82 import chat_result
            chat_result(status,ctx.get('route'))
            yield packet(result=turn,thread=key if not x.methods else '')
        return StreamingResponse(events(),media_type='application/x-ndjson',headers={'Cache-Control':'no-store'})
