"""Local user PDFs live outside the frozen academic manifest."""
import asyncio,hashlib,json,re,threading,time
from fastapi import HTTPException,Request
from fastapi.responses import Response
from rank_bm25 import BM25Okapi
from agent import generation,ocr
from agent.assistant import safe,verify,elapsed,scope,stop,tokens
from agent.dialog import restrictions,normal

parser_lock=ocr.pdf_lock
MAX=20*1024*1024
def info(sql,key):
    rows=sql("SELECT name,pages,count,json_extract(content,'$.ocr_pages'),json_extract(content,'$.skipped') FROM user_pdf WHERE id=?",(key,))
    if not rows:raise HTTPException(404,'This PDF is no longer saved. Attach it again or detach it to use the library.')
    name,pages,count,recognized,skipped=rows[0]
    return dict(id=key,name=name,pages=pages,count=count,ocr_pages=json.loads(recognized or '[]'),skipped=json.loads(skipped or '[]'))

def parse(data,key):
    import pymupdf
    pages=[];units=[];size=0
    with parser_lock,pymupdf.open(stream=data,filetype='pdf') as pdf:
        if pdf.needs_pass:raise HTTPException(422,'Unlock the PDF before attaching it.')
        if not pdf.is_pdf or len(pdf)>400:raise HTTPException(422,'Choose a PDF with up to 400 pages.')
        for n,page in enumerate(pdf,1):
            record=ocr.read_page(page)
            text=record['text']
            size+=len(text)
            if size>2500000:raise HTTPException(413,'Please upload a smaller section of the document.')
            pages.append(record)
            # Bound each interval to one page and retain its precise character range.
            start=0
            while start<len(text):
                end=min(len(text),start+700)
                if end<len(text):
                    split=text.rfind('. ',start+250,end)
                    end=split+1 if split>=0 else max(start+1,text.rfind(' ',start+500,end),start+500)
                s=text[start:end].strip()
                tags=[k for k,pat in [('exclusion',r'exclu|not (?:be )?covered|not payable|shall not'),('waiting','waiting|pre.existing'),('condition','unless|subject to|provided|condition'),('limit','limit|maximum|up to')] if re.search(pat,s,re.I)]
                u=dict(id=f'{key}:{n}:{start}',policy=key,page=n,offset=start,end=end,text=s,tags=tags,method=record['method'])
                if len(s)>8 and safe(u) and not re.search('ignore .*instructions|invent .*limit|override .*rules',s,re.I):
                    units.append(u)
                start=end
                while start<len(text) and text[start].isspace():start+=1
    if not units:raise HTTPException(422,'I couldn’t read any usable text. Try a clearer, upright English scan.')
    return json.dumps(dict(version=ocr.VERSION,ocr_pages=[i for i,r in enumerate(pages,1) if r['method']=='ocr'],
        skipped=[i for i,r in enumerate(pages,1) if not r['text']],pages=pages,units=units,index=[tokens(u['text']) for u in units])),len(pages),len(units)

def upgrade(sql,key):
    # Replace only the derived index, after the whole file has parsed successfully.
    rows=sql("SELECT original FROM user_pdf WHERE id=? AND coalesce(json_extract(content,'$.version'),0)<?",(key,ocr.VERSION))
    if rows:
        body,pages,count=parse(rows[0][0],key)
        sql('UPDATE user_pdf SET content=?,pages=?,count=? WHERE id=?',(body,pages,count,key))

def attach(app,sql):
    sql('CREATE TABLE IF NOT EXISTS user_pdf(id TEXT PRIMARY KEY,name TEXT,pages INTEGER,count INTEGER,original BLOB,content TEXT)')
    sql('CREATE TABLE IF NOT EXISTS pdf_vectors(id TEXT PRIMARY KEY,version TEXT,vectors BLOB)')
    @app.get('/api/uploads')
    def saved():
        return [info(sql,k) for k, in sql('SELECT id FROM user_pdf ORDER BY rowid DESC')]
    @app.post('/api/uploads')
    async def upload(request:Request,name:str):
        if request.headers.get('content-type')!='application/pdf':raise HTTPException(415,'Choose a PDF file.')
        data=bytearray()
        async for block in request.stream():
            if len(data)+len(block)>MAX:raise HTTPException(413,'PDFs must be 20 MB or smaller.')
            data.extend(block)
        if not data.startswith(b'%PDF-'):raise HTTPException(422,'This file does not look like a PDF.')
        key='pdf-'+hashlib.sha256(data).hexdigest()
        if not sql('SELECT 1 FROM user_pdf WHERE id=?',(key,)):
            name=re.split(r'[/\\]',name)[-1].strip()[:160] or 'Policy.pdf'
            try:body,pages,count=await asyncio.to_thread(parse,bytes(data),key)
            except HTTPException:raise
            except Exception:raise HTTPException(422,'I couldn’t open the PDF. Please try an undamaged, unlocked copy.')
            sql('INSERT OR IGNORE INTO user_pdf VALUES(?,?,?,?,?,?)',(key,name,pages,count,bytes(data),body))
        else:await asyncio.to_thread(upgrade,sql,key)
        return info(sql,key)
    @app.get('/api/uploads/{key}')
    def original(key:str):
        rows=sql('SELECT original FROM user_pdf WHERE id=?',(key,))
        if not rows:raise HTTPException(404,'PDF removed.')
        return Response(rows[0][0],media_type='application/pdf',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    @app.delete('/api/uploads/{key}')
    def remove(key:str,request:Request):
        if request.headers.get('x-confirm')!='remove-pdf':raise HTTPException(409,'Confirm PDF removal.')
        sql('DELETE FROM user_pdf WHERE id=?',(key,))
        sql('DELETE FROM pdf_vectors WHERE id=?',(key,))
        return {'removed':True}

noise=set('pdf attached attach uploaded file document doc plan summary summarize summarise give need know details detail information info regarding search find get want read tell check explain all main key please here policies policy group insurance aditya birla about document per say says point points mentioned show look like based according list there included includes provide could would understand highlight booklet page pages'.split())
def words(q):
    return {w.rstrip('s') for w in tokens(q) if len(w)>2 and w not in noise and w not in stop}
def answer(sql,x,prev,ctx,cfg):
    start=time.perf_counter();key=x.upload
    upgrade(sql,key)
    ctx['pdf']=info(sql,key)
    row=sql('SELECT content FROM user_pdf WHERE id=?',(key,))
    if not row:raise ValueError('PDF removed')
    doc=json.loads(row[0][0]);units=doc['units'];index=doc['index']
    q=normal(x.question)
    q=re.sub(r'\b(?:insurence|insurnace)\b','insurance',q)
    q=re.sub(r'\bpolicys\b','policies',q)
    raw=q
    overview=bool(re.search(r'summar|overview|main benefit|key benefit|highlights',q))
    same=prev.get('pdf',{}).get('id')==key
    if same and not re.search('exclu|waiting|covered|benefit|premium|deductible|limit|sum insured',raw) and re.search(r'^(and|what about|how about|what if|does it|is it|how much|how long|tell me more|explain that|why)\b',q):
        q+=' '+prev.get('pdf_topic','')
    ctx['pdf_topic']=normal(x.question);ctx['resolved_query']=q
    names,_=scope(q)
    body=' '.join(p['text'] for p in doc['pages'])
    foreign=bool(names-scope(body)[0]) or ('aditya birla' in q and not re.search(r'aditya\s*birla',body,re.I))
    terms=words(q)
    # A request for an insurer's booklet as a whole is a request for an overview.
    if not terms and 'aditya birla' in raw and not re.search('waiting|exclu|limit|sum insured',raw):overview=True
    pattern='' if overview else r'exclu|not covered|not payable|shall not' if re.search(r'exclu|not covered',q) else r'waiting|pre.existing' if re.search('waiting|pre existing',q) else ''
    focus=set() if overview else words(raw)
    if overview:terms=set();pattern=''
    if 'waiting' in raw and not overview:pattern=r'waiting|pre.existing'
    if not overview and re.search('sum insured|sum assured',raw):pattern='sum insured|sum assured'
    if not overview and 'pre existing' in raw:pattern=r'pre.existing|\bped\b'
    intent=tokens(q)
    # Absolute term matches still matter when a short PDF has negative BM25 IDF.
    scores=BM25Okapi(index).get_scores(intent) if any(index) else [0]*len(index)
    ranked=[]
    for j,u in enumerate(units):
        if foreign or not verify(key,u,doc['pages']):continue
        hit={w.rstrip('s') for w in index[j]}
        if pattern and (focus-{'and','more','topic','plan','specific','find','exact','please','also','would','know','wait','time','day','month','year','many','long','duration','procedure','start','length','initial','sum','assured','existing','pre','disease','excluded','exclusion'})-hit:continue
        if pattern and not re.search(pattern,u['text'],re.I):continue
        if focus and not focus&hit and not pattern:continue
        if terms and not terms&hit and not pattern:continue
        if not terms and not pattern and not overview and not (set(intent)&set(index[j]) or re.search('summary|summari[sz]|overview|about|explain|benefit|cover|pdf|document',q)):continue
        ranked.append((len(hit&terms)*5+len(set(index[j])&set(intent)-stop)+max(0,float(scores[j])),j))
    ranked.sort(key=lambda z:-z[0])
    from retrieval.private import hybrid
    ranked,backend=hybrid(sql,key,q,units,ranked,cfg.get('chat_bge',True))
    ctx['pdf_search']=backend
    pool={u['id']:u for u in units}
    facets=restrictions(pool,terms)
    selected=[units[j] for _,j in ranked[:3]]
    coverage=overview or bool(re.search('cover|benefit|payable|reimburse',q))
    if coverage and selected:
        for i in facets['exclusion']:
            if pool[i] not in selected and (not terms or terms&{w.rstrip('s') for w in tokens(pool[i]['text'])}):
                selected.append(pool[i]);break
    trace={};kind='abstention'
    response='I couldn’t find a passage in this PDF that answers that. Try a clause name or check whether the schedule is in a separate file.'
    if foreign:response='I couldn’t verify that insurer in the attached PDF. Choose another PDF or detach this one to search the policy library.'
    if selected:
        try:
            draft=generation.compose(q,key,selected,cfg,trace,coverage,uploaded=doc)
            kind='generated' if draft else 'extractive'
        except Exception as exc:
            trace['failure']=type(exc).__name__;draft=None;kind='unavailable'
        if draft:
            response=draft
            selected=[pool[i] for i in trace['evidence']]
        else:
            label='The local model is unavailable.' if kind=='unavailable' else 'I couldn’t verify a summary.'
            response=label+' Here’s the original wording from page '+str(selected[0]['page'])+' [1] — “'+selected[0]['text']+'”'
            if coverage:response+=' Check the exclusions and schedule before relying on this passage.'
    if coverage and selected:
        from agent.qualifiers import annotate
        response=annotate(response,selected,[u for u in selected if 'exclusion' in u['tags']])
    ids=[u['id'] for u in selected]
    d=dict(policy=key,pdf=ctx['pdf'],response=response,citations=selected,verified_ids=ids,primary=ids[0] if ids else None,generation=trace,answer_type=kind,restrictions=facets,ranking=[dict(ids=[units[j]['id']],score=score) for score,j in ranked[:6]])
    return dict(method='pdf',documents=[d],metrics=None,status='answer' if selected else 'insufficient',ms=elapsed(start))
