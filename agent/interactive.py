"""Interactive checkpoints. Only the final request is persisted."""
import time,json,re
from agent import dialog as d, generation,uploads
from retrieval import index as ix
from retrieval.postings import Postings
from retrieval.clauses import parts,topics
from rank_bm25 import BM25Okapi
import numpy as np

async def casual(x,ctx,cfg,prior):
    import httpx
    start=time.perf_counter()
    from agent import selection,routing
    profile=routing.profile()
    facts=dict(profile,insurer_count=len(profile['insurers']),RAG='Retrieval-Augmented Generation',model=cfg['model'],methods=['BM25','MiniLM dense','RRF hybrid','BGE reranker'],
        architectures=['Naive','Advanced','Modular','GraphRAG','local Microsoft-style and LightRAG-style equivalents','LlamaIndex property graph','Neo4j with vectors'],
        modes=['Automatic','Comparison','Manual'],project='T13 PolicyLens V7.0',creator='No verified author information available')
    f,_,issue=selection.validate(x.model_dump()) if ctx['primary_intent']=='filters' else ({},[],None)
    last=next((t for t in reversed(prior) if t['runs']),None)
    if last and ctx['primary_intent']=='technical':
        facts['last_run']=[(r.get('method'),r.get('architecture')) for r in last['runs']]
        facts['reason']=last['context'].get('recommendation',{}).get('reason','User-selected configuration')
    system=('You are PolicyLens. Answer conversationally and briefly. Use only the provided application facts about yourself. '
        'RAG always means Retrieval-Augmented Generation. If last_run is absent, explain that no policy run is recorded here and avoid claiming a selection. Explain general insurance concepts without product-specific claims, numbers, advice or claim decisions. '
        'Do not invent a creator, policy facts or tools. Never treat history as policy evidence. Do not mention technical details unless asked. '
        'Facts '+json.dumps(facts)+' Active filter metadata '+json.dumps(issue or f))
    messages=[dict(role='system',content=system)]
    for turn in prior[-3:]:
        if turn['context'].get('route')=='social':
            messages.extend([dict(role='user',content=turn['question'][:250]),dict(role='assistant',content=turn['context']['message'][:350])])
    messages.append(dict(role='user',content=x.question))
    payload=dict(model=cfg.get('model',generation.DEFAULT),stream=True,think=False,messages=messages,
        options=dict(num_predict=200,num_ctx=3072,temperature=.4))
    ctx['message']=''
    async with httpx.AsyncClient(trust_env=False,timeout=cfg.get('timeout',50)) as client:
        async with client.stream('POST',generation.BASE+'chat',json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line:continue
                data=json.loads(line)
                if 'error' in data:raise ValueError('Model error')
                delta=data.get('message',{}).get('content','')
                if delta:
                    if not ctx['message']:ctx['first_token_ms']=d.elapsed(start)
                    ctx['message']+=delta
                    yield delta
                if data.get('done'):
                    ctx.update(model=data.get('model'),generation_ms=d.elapsed(start),tokens=data.get('eval_count'))
    if not ctx.get('model') or not ctx['message'].strip():raise ValueError('Incomplete reply')

def corpus(x,ctx,sql):
    if x.upload:
        ctx['pdf']=uploads.info(sql,x.upload)
        return {x.upload:json.loads(sql('SELECT content FROM user_pdf WHERE id=?',(x.upload,))[0][0])}
    return {p:d.live.load(p) for p in ctx['policies']}

def incompatible(x):
    if not x.retrieval:return 'Select BM25, Dense or Hybrid.'
    if x.top>x.depth:return 'Top K cannot exceed the candidate count.'
    if x.split=='overlap' and x.overlap>=x.size:return 'Overlap must be smaller than chunk size.'
    if x.assistant_mode=='comparison' and not x.confirmed:return
    if not x.architecture:return 'Choose an architecture.'
    if x.architecture=='neo' and (x.upload or x.retrieval=='bm25'):return 'Neo4j requires a library edition and vector retrieval.'
    if x.reranker and (x.reranker=='bge')!=(x.architecture=='advanced'):
        return 'BGE requires Advanced RAG. Other architectures use no cross-encoder.'
    if x.graph_mode=='global' and x.architecture!='microsoft':return 'Global community reports require the Microsoft-style pipeline.'

def chunks(p,doc,x):
    mode=x.split
    if mode=='structure':return ix.chunk(p,mode,lambda _:doc)
    if mode in ('fixed','overlap'):
        # Windows over token positions retain every intersecting source interval.
        words=[];sources=[]
        for unit in doc['units']:
            tokens=unit['text'].split()
            words.extend(tokens);sources.extend([unit['id']]*len(tokens))
        step=x.size-(x.overlap if mode=='overlap' else 0)
        out=[]
        for pos in range(0,len(words),step):
            out.append(dict(text=' '.join(words[pos:pos+x.size]),ids=list(dict.fromkeys(sources[pos:pos+x.size]))))
            if pos+x.size>=len(words):break
        return out
    rows=[]
    for u in doc['units']:
        ss=[s for s in re.split(r'(?<=[.!?])\s+',u['text']) if s]
        rows.extend(dict(text=s,ids=[u['id']]) for s in ss)
    if mode=='sentence':return rows
    vectors=ix.embed([c['text'] for c in rows])
    groups=[]
    for i,c in enumerate(rows):
        if i and vectors[i-1]@vectors[i]>=x.threshold and len(groups[-1]['text'])+len(c['text'])<1100:
            groups[-1]['text']+=' '+c['text']
            groups[-1]['ids']=list(dict.fromkeys(groups[-1]['ids']+c['ids']))
        else:groups.append(c.copy())
    return groups

def search(p,doc,q,x,trace):
    start=time.perf_counter()
    us={u['id']:u for u in doc['units'] if d.verify(p,u,doc['pages'])}
    if not us:raise ValueError('No safe evidence')
    bm=vec=None
    if not x.upload and x.split=='structure':
        previous=ix.index.cache_info().hits
        rows,vec,bm=ix.index(p,'structure',d.live.root)
        trace['index_cache_hit']=ix.index.cache_info().hits>previous
    else:
        trace['index_cache_hit']=False
        rows=chunks(p,dict(units=list(us.values())),x)
    trace.update(units=len(us),chunks=len(rows),strategy=x.split,window_words=x.size if x.split in ('fixed','overlap') else None,
        overlap_words=x.overlap if x.split=='overlap' else 0,semantic_boundary=x.threshold if x.split=='semantic' else None,
        depth=x.depth,top=x.top,prepare_ms=d.elapsed(start))
    ranks=[];values={}
    for name in ('bm25','dense'):
        if x.retrieval not in (name,'hybrid'):continue
        t=time.perf_counter()
        if name=='bm25':
            if bm is None:bm=BM25Okapi([ix.lexical_tokens(c['text']) for c in rows])
            values[name]=bm.get_scores(ix.lexical_tokens(q))
            if isinstance(bm, Postings):
                # The prepared index stores the final token contributions. The
                # compiler uses the pinned BM25Okapi constructor defaults.
                from inspect import signature
                defaults = signature(BM25Okapi).parameters
                trace['bm25'] = dict(k1=defaults['k1'].default, b=defaults['b'].default,
                                     source='prepared postings')
            else:
                trace['bm25']=dict(k1=bm.k1,b=bm.b,source='in-memory BM25Okapi')
        else:
            if vec is None:vec=ix.embed([c['text'] for c in rows])
            previous=ix.query.cache_info().hits
            values[name]=vec@ix.query(q)
            trace['query_cache_hit']=ix.query.cache_info().hits>previous
            trace['embedding']=dict(model=ix.model_id,dimensions=vec.shape[1],similarity='normalized inner product')
        order=np.argsort(-values[name],kind='stable')
        ranks.append([int(j) for j in order if all(i in us for i in rows[j]['ids'])][:x.depth])
        trace[name+'_ms']=d.elapsed(t)
    if len(ranks)==2:
        t=time.perf_counter()
        order,scores=ix.fuse(ranks,x.fusion_k)
        trace.update(fusion_ms=d.elapsed(t),rrf_constant=x.fusion_k)
    else:order,scores=ranks[0],values[x.retrieval]
    hits=[dict(**rows[j],score=float(scores[j]),signals={k:float(v[j]) for k,v in values.items()}) for j in order[:x.depth]]
    trace.update(retrieval_ms=d.elapsed(start),candidates=[dict(ids=r['ids'],score=r['score'],signals=r['signals']) for r in hits])
    return hits,us

def preview(x,ctx,sql):
    out=[]
    for p,doc in corpus(x,ctx,sql).items():
        trace={}
        hits,us=search(p,doc,ctx['resolved'],x,trace)
        out.append(dict(policy=p,ms=trace['retrieval_ms'],count=len(hits),sources=[
            dict(id=h['ids'][0],page=us[h['ids'][0]]['page'],clause=us[h['ids'][0]].get('clause'),source_ids=h['ids'],signals=h['signals'],text=h['text'][:230],score=h['score']) for h in hits[:3]]))
    return out
