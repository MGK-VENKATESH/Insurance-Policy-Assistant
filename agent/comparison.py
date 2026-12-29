"""Post-retrieval selection and measurement. Never feed review labels to generation."""
from agent import dialog as d,generation,studio
from agent.interactive import search
from retrieval import architectures as graph
from retrieval.clauses import parts,topics
from retrieval.rerank import ndcg,flatten
from itertools import zip_longest
import time,re
NA='N/A — No validated relevance judgments for this question.'

def plan(x,ctx,docs,cfg):
    # Inspect local term connectivity without running either search branch.
    q=ctx['resolved']
    focus=graph.entities(q)
    sample=[]
    for p,doc in docs.items():
        terms=[u for u in doc['units'] if focus & graph.entities(u['text']) and d.verify(p,u,doc['pages'])]
        sample.append(dict(sources=terms[:3]))
    rec=recommend(x,ctx,sample)
    f=rec['features']
    heavy=f['multiple'] or f['restrictions'] or f['linked']
    split='sentence' if f['intent']=='definition' and not heavy else 'structure'
    if split=='sentence':rec['chunking']='Sentence search for short definitions, then cite the full source passage.'
    settings=dict(retrieval=rec['retrieval'],architecture=rec['architecture'],graph_mode=rec['graph_mode'],
        split=split,top=cfg['top'],depth=20,fusion_k=d.CONFIG['k'],llm=cfg['model'],temperature=cfg['temperature'],
        budget=cfg['context_size'] if heavy else min(3072,cfg['context_size']),output_limit=cfg['max_tokens'],
        graph_weight=1.,traversal=2,reranker='bge' if rec['architecture']=='advanced' else 'none')
    rec.update(selected=settings,graph_required=rec['architecture'] in ('graph','property','microsoft'),
        uncertainty='Heuristic selection using draft validation evidence. Verify the cited policy edition.',
        benchmark='eval/v2/reports/summary.json · validation only',scope=[
          {k:d.P.get(p,{}).get(k) for k in ('insurer','name','version','uin')} for p in docs])
    return x.model_copy(update=settings),rec

def configuration(x,cfg):
    result=dict(retrieval=x.retrieval,architecture=x.architecture,split=x.split,depth=x.depth,top=x.top,
        llm=cfg['model'],temperature=cfg['temperature'],budget=cfg['context_size'],output_limit=cfg['max_tokens'],
        reranker='bge' if x.architecture=='advanced' else 'none')
    if x.split in ('fixed','overlap'):result['words']=x.size
    if x.split=='overlap':result['overlap']=x.overlap
    if x.split=='semantic':result['threshold']=x.threshold
    if x.retrieval!='bm25' or x.split=='semantic' or x.architecture in ('light','microsoft'):
        result['encoder']='sentence-transformers/all-MiniLM-L6-v2 · normalized, CPU by default'
    if x.architecture not in ('naive','modular','advanced'):
        result.update(graph_weight=x.graph_weight,graph_extraction='Rule mentions with source IDs')
    if x.retrieval=='hybrid' or 'graph_weight' in result:result['fusion_k']=x.fusion_k
    if x.architecture=='property':result['traversal']=x.traversal
    if x.architecture=='microsoft':result['graph_mode']=x.graph_mode
    return result

def recommend(x,ctx,preview):
    q=ctx['resolved'].lower()
    exact=bool(re.search(r'\b(?:uin|clause|section|article)\s*[\d.:]+|\b\w{3}\d{4}\w+',x.question.lower()))
    exact=exact or any(d.P[p].get('uin') and d.P[p]['uin'].lower() in x.question.lower() for p in ctx['policies'])
    multi=len(parts(q))>1 or ctx.get('comparison')
    risk=bool(re.search('exclu|limit|condition|waiting|cover|unless|exception',q))
    linked=bool(re.search('depend|linked|relat|affect|interact|rider|reinstate',q))
    signals=set(d.tokens(q))-d.noise
    observed=set(d.tokens(' '.join(h['text'] for p in preview for h in p['sources'])))
    missing=sorted(signals-observed)
    stats={r['method']:r for r in studio.validation() if r['method'] in ('dense','bm25','hybrid','bge','graph')}
    def merit(m):
        r=stats.get(m,{})
        return r.get('ndcg10',0)-min(.1,r.get('p95',0)/20000)
    methods={m:merit(m) for m in ('bm25','dense','hybrid')}
    if exact:methods['bm25']+=.18
    if not exact and not risk and not multi and not topics(q):methods['dense']+=.09
    if risk or multi or missing:methods['hybrid']+=.05
    method=max(methods,key=methods.get)
    connected=any(graph.entities(q)&graph.entities(h['text']) for p in preview for h in p['sources'])
    if connected and re.search('summari[sz]e|overview|main themes',q):
        arch='microsoft';reason='Topic links support a global community summary, with additional model calls.'
    elif multi:arch='modular';reason='Search the requested parts or editions separately to avoid losing a clause.'
    elif linked and connected:arch='property' if 'relat' in q else 'graph';reason='Follow shared policy terms to related passages.'
    elif risk or missing and merit('bge')>merit('hybrid'):arch='advanced';reason='Rescore the shortlist for conditions or terms missing from the topic sample.'
    else:arch='naive';reason='A single focused question can use direct retrieval with no extra ranking pass.'
    why=dict(bm25='Exact identifier or strong lexical baseline.',dense='Conceptual wording favors paraphrase matching.',hybrid='Combine literal and semantic matches for coverage.')[method]
    return dict(architecture=arch,retrieval=method,reason=why+' '+reason,graph_mode='global' if arch=='microsoft' else 'local',
        chunking='structure · retain page and clause boundaries for source verification',
        reranking='BGE rescoring for qualification checks' if arch=='advanced' else 'Skip cross-encoder overhead for the chosen path',
        graph='Connected anchors detected' if connected else 'No question entity matched the sampled text',
        tradeoff='Validation utility uses NDCG@10 less a capped p95 latency penalty plus query bonuses. It is not accuracy.',
        features=dict(categories=ctx.get('categories'),editions=ctx['policies'],connected=connected,intent=ctx.get('primary_intent'),exact=exact,multiple=multi,restrictions=risk,linked=linked,missing_sample_terms=missing),
        method_utilities=methods,historical_validation={m:{k:r.get(k) for k in ('n','ndcg10','p95')} for m,r in stats.items()},
        alternatives=dict(naive='Direct lookup only',advanced='Extra BGE latency',modular='Useful with separable requests',graph='Requires a shared term',
        microsoft='Report generation overhead for a single edition',light='Needs entity and relation matches',property='Typed traversal needs reliable anchors',neo='Requires live graph and a vector stage'))

def measures(ids,grades,k,candidates,context):
    gold={i for i,v in grades.items() if v>=2}
    if not gold:return NA
    ranked=list(dict.fromkeys(ids))[:k]
    hits=[j for j,i in enumerate(ranked,1) if i in gold]
    return dict(k=k,precision=len(hits)/k,recall=len(hits)/len(gold),hit=int(bool(hits)),
        reciprocal_rank=1/hits[0] if hits else 0,ndcg=ndcg(ranked,grades,k),
        average_precision=sum(n/j for n,j in enumerate(hits,1))/min(len(gold),k),
        candidate_recall=len(gold&set(candidates))/len(gold),context_recall=len(gold&set(context))/len(gold),
        context_precision=len(gold&set(context))/len(set(context)) if context else None)

def validated(p,q,ids,k,candidates,citations):
    from agent.review import records,tasks,ROOT
    if not (ROOT/'review-pack.json').exists():return NA
    for queue in ('benchmark','gold','coverage'):
        for key,label in records('Lead',queue).items():
            item=tasks()[queue].get(key,{})
            if item.get('policy')==p and item.get('question')==q and label.get('decision')=='yes':
                if item.get('kind')=='visual':
                    def pages(group):
                        return list(dict.fromkeys(p+':page:'+i.split(':')[1] for i in group))
                    ids,candidates,citations=map(pages,(ids,candidates,citations))
                scores=measures(ids,label['grades'],k,candidates,citations)
                if isinstance(scores,dict):
                    scores.update(queue=queue,case=key,snapshot=d.live.snap,question=q,policy=p,grades=label['grades'],source='Sealed lead review')
                return scores
    return NA

def rank(x,p,doc,q,cfg,trace):
    arch=x.architecture
    queries=parts(q) if arch=='modular' else [q]
    lists=[];trace['searches']=[]
    for part in queries:
        meta=dict(query=part)
        hits,us=search(p,doc,part,x,meta)
        trace['searches'].append(meta)
        lists.append(flatten(hits))
    ids=list(dict.fromkeys(i for group in zip_longest(*lists) for i in group if i))
    trace['initial']=ids
    t=time.perf_counter()
    if arch=='advanced' and hits:
        ranked=d.rerank(q,hits)
        ids=flatten(ranked)
        trace.update(rerank_ms=d.elapsed(t),reranker='Local BGE · 192 tokens',reranked=[(h['ids'],h['rerank']) for h in ranked])
    elif arch not in ('advanced','naive','modular'):
        trace['graph']=dict(engine=arch)
        ids=graph.expand(x,p,q,us,ids,cfg,trace['graph'])
        trace['graph_ms']=d.elapsed(t)
    trace['ranking']=ids
    return ids,us

def answer(x,ctx,p,doc,cfg,trace):
    q=ctx['resolved']
    ids,us=rank(x,p,doc,q,cfg,trace)
    if ctx.get('overview'):
        # Only use source-verified edition intervals. Supplement the actual ranking
        # with operative wording, since broad queries often rank headings first.
        fields={
            'purpose':r'company undertakes|insuring clause|we (?:will|shall) (?:pay|indemnify)|shall indemnify|death benefit',
            'eligibility':r'entry age|age at entry|eligible to|eligibility|who can be insured',
            'restriction':r'waiting period.*(?:shall|apply)|shall not be (?:covered|payable)|will not (?:cover|pay)|expenses.*excluded until'}
        trace['overview_sources']={}
        for name,pat in fields.items():
            ordered=list(dict.fromkeys(ids+list(us)))
            matches=[i for i in ordered if 65<len(us[i]['text'])<=1300 and re.search(pat,us[i]['text'],re.I) and us[i]['text'].endswith('.')]
            if matches:
                if name=='purpose':matches.sort(key=lambda i:us[i]['page'])
                trace['overview_sources'][name]=matches[0]
        trace['overview_ids']=list(trace['overview_sources'].values())
    cuts=d.restrictions(us,d.keywords(q))
    intent=ctx['intent'] if not x.upload else d.topic(q.lower())
    # Arithmetic is a separate local tool. Leave manual architecture comparisons
    # unchanged and never infer claim decisions or run tools from upload text.
    if x.assistant_mode=='automatic' and not x.upload and not x.clause and not x.other:
        from agent.duration import calculate
        calc=calculate(x.question,us.values())
        if calc is not None:
            refs=calc['ids']
            trace.update(tool='elapsed duration',calculation=calc.get('calculation'),ground_truth=NA,
                         estimate={'query_term_coverage':None,'verified_source_ids':bool(refs)})
            return dict(policy=p,primary=us[refs[0]] if refs else None,verified_ids=refs,
                        restrictions=cuts,support=refs,pdf=None,citations=[us[i] for i in refs],
                        response=calc['text'],answered=calc['answered'])
    selected=ids[:x.top]
    hits=[dict(ids=[i],text=us[i]['text']) for i in selected]
    primary=d.select(hits,us,q.lower(),intent,x.clause)
    anchors=graph.entities(q)
    relevant=set().union(*(graph.entities(us[i]['text']) for i in selected))
    if x.clause and x.clause in us:
        primary=us[x.clause]
    if not x.clause and anchors and not anchors&relevant:primary=None
    if not x.clause and not anchors and not any(d.keywords(q)&d.keywords(us[i]['text']) for i in selected):primary=None
    if ctx.get('overview'):
        primary=us.get(trace['overview_sources'].get('purpose')) or next((us[i] for i in selected if 'benefit' in us[i]['tags'] and 'exclusion' not in us[i]['tags']),primary)
    sensitive=bool(re.search('cover|benefit|payable|exclu|waiting|limit|eligible',q,re.I))
    g={};response=None
    if primary:
        evidence=[primary['id'],*trace.get('overview_ids',[])]
        for part in parts(q)[1:]:
            extra=d.select(hits,us,part.lower(),d.topic(part.lower()),'')
            if extra:evidence.append(extra['id'])
        if sensitive and not ctx.get('overview'):
            for group in cuts.values():
                match=next((i for i in group if d.keywords(q)&d.keywords(us[i]['text'])),None)
                if match:evidence.append(match)
        evidence=list(dict.fromkeys(evidence+selected))[:6]
        t=time.perf_counter()
        # Edition IDs route the request. They are not quantities to describe.
        prompt='Explain the main insurance protection in plain English, including conditions and restrictions supported by the evidence.' if ctx.get('overview') else q
        if p in d.P and d.P[p].get('uin'):
            prompt=' '.join(re.sub(re.escape(d.P[p]['uin']),'',prompt,flags=re.I).split())
        if ctx.get('followup_style'):
            # Identify previous verified passages only when this run retrieved them again.
            previous=[i for i in ctx['prior_support'] if i in evidence]
            trace['revisited_sources']=previous
            style='Use simpler wording.' if ctx['followup_style']=='simplify' else 'Add a supporting condition if available.'
            prompt+=' '+style
            if previous:prompt+=' Previously cited evidence in this result: '+', '.join(previous)
        trace['generation_question']=prompt
        response=generation.compose(prompt,p,[us[i] for i in evidence],cfg,g,sensitive,doc if x.upload else None)
        # Generic exclusion follow-ups can return no claims when the remaining passages
        # discuss benefits. Retry on the retrieved exclusion without mixing other topics.
        exclusion_only=bool(re.fullmatch(r'(?:what about |what are the |show |list )?(?:the |its )?exclusions?',d.normal(q))
                            and re.search(r'\bexclud|\bexclusion',primary['text'],re.I))
        option=next((us[i] for i in evidence if re.search(r'additional premium.*reduction of waiting period',us[i]['text'],re.I)),None)
        reduced=bool(option and 'waiting period' in q.lower() and 'pre existing' in d.normal(q)
                     and re.search(r'pre[- ]existing',option['text'],re.I))
        if not response and len(evidence)>1 and len(parts(q))==1 and (
                (not sensitive or ctx.get('overview')) and g.get('rejected') or exclusion_only or reduced):
            # A narrower retry uses the very same pipeline, evidence and checks.
            trace['first_attempt']={k:v for k,v in g.items() if k not in ('system','prompt','draft','answer')}
            g={}
            retry=[primary]
            if exclusion_only:
                prompt='What does the exclusion clause explicitly exclude?'
            elif reduced:
                prompt='Explain the standard waiting period in the first clause and the optional reduction for additional premium in the second clause. Cite both separately.'
                retry=[primary,option]
            elif ctx.get('overview'):
                prompt='Describe the subject of the first clause in one short sentence beginning This clause describes. Identify the type of benefit or costs discussed. Do not promise payment or infer eligibility. Mention a restriction separately if supplied.'
                payer=re.search(r'\bthe (TPA|company|insurer) (?:will|shall) (?:pay|reimburse|indemnify)',primary['text'],re.I)
                if payer:prompt=f'What does the {payer[1]} pay for? State the exact conditions from the text.'
                retry=[us[i] for i in dict.fromkeys([primary['id'],*trace['overview_ids']])]
            trace['retry_question']=prompt
            response=generation.compose(prompt,p,retry,cfg,g,sensitive,doc if x.upload else None)
            if reduced and option['id'] not in [a['source'] for a in g.get('verified',[])]:
                response=None
        trace['generation_ms']=d.elapsed(t)
    trace['generation']={k:v for k,v in g.items() if k not in ('system','prompt','draft','answer')}
    refs=g.get('evidence',selected[:3])
    support=[v['source'] for v in g.get('verified',[])] if response else []
    trace['ground_truth']=validated(p,x.question,ids,x.top,trace['initial'],refs) if not x.upload and not x.other and not x.clause and len(ctx['policies'])==1 and not ctx.get('is_follow_up') else NA
    wanted=set(d.tokens(g.get('question',trace.get('generation_question',q))))-d.noise
    found=set(d.tokens(' '.join(us[i]['text'] for i in support)))
    claims=g.get('verified',[])
    required=set(topics(q))
    cited=' '.join(us[i]['text'] for i in support)
    trace['estimate']=dict(evaluator=g.get('model'),method='Term overlap on verified source text and same-model entailment. Limited to sampled evidence.',topic_coverage=len(required&set(topics(cited)))/len(required) if required else None,
        graph_source_overlap=len(set(support)&set(trace.get('graph',{}).get('linked',[])))/len(set(support)) if support and 'graph' in trace else None,
        claim_pass_rate=len(claims)/(len(claims)+len(g.get('rejected',[]))) if claims or g.get('rejected') else None,
        restriction_types_cited=[key for key,group in cuts.items() if set(group)&set(support)],
        citation_coverage=sum(a['source'] in refs for a in claims)/len(claims) if claims and response else None,
        correctness='No validated reference answer attached',query_term_coverage=len(wanted&found)/len(wanted) if wanted else None,
        verified_claims=len(support),rejected_claims=len(g.get('rejected',[])),verified_source_ids=all(i in refs for i in support) if support else None)
    if response and required and not required.issubset(set(topics(cited))):
        response=None
        trace['incomplete_topics']=sorted(required-set(topics(cited)))
    if response and ctx.get('overview'):
        restriction=trace['overview_sources'].get('restriction')
        if restriction in refs and restriction not in support:
            response+='\n\nRestriction to check · “'+us[restriction]['text']+'” ['+str(refs.index(restriction)+1)+']'
    if response and ctx.get('overview') and trace['overview_sources'].get('eligibility') not in support:
        response+=' I could not verify entry eligibility from the cited passages.'
    return dict(policy=p,primary=primary,verified_ids=refs,restrictions=cuts,support=support,pdf=ctx.get('pdf'),
        citations=[us[i] for i in refs],response=response or 'I could not verify an answer in this edition. Please specify the clause or narrow your question.',answered=bool(response))

def run(x,ctx,docs,cfg):
    start=time.perf_counter()
    run=dict(configuration=configuration(x,cfg),fallback=None,method=x.retrieval,architecture=x.architecture,split=x.split,documents=[],traces=[],status='failed')
    try:
        for p,doc in docs.items():
            trace=dict(policy=p)
            run['traces'].append(trace)
            run['documents'].append(answer(x,ctx,p,doc,cfg,trace))
        run['status']='answer' if all(r['answered'] for r in run['documents']) else 'insufficient'
    except Exception as error:
        run['documents']=[]
        run['error']=type(error).__name__+' · '+('No linked evidence in this scope.' if isinstance(error,LookupError) else 'Check local indexes, model and graph availability. No substitution was made.')
    traces=run['traces']
    run['timings']=dict(total=d.elapsed(start),retrieval=sum(s['retrieval_ms'] for t in traces for s in t.get('searches',[])),
        **{k:sum(t.get(k+'_ms',0) for t in traces) for k in ('generation','graph','rerank')})
    calls=[m for t in traces for m in [t.get('generation',{}),t.get('generation',{}).get('verifier',{}),t.get('first_attempt',{}),t.get('first_attempt',{}).get('verifier',{}),*[r['generation'] for r in t.get('graph',{}).get('community_reports',[])]] if m]
    run['tokens']=sum((m.get('input_tokens') or 0)+(m.get('output_tokens') or 0) for m in calls) if calls else None
    return run

def verdict(runs):
    valid=[r for r in runs if r['status']=='answer']
    if not valid:return 'No complete verified answer. Narrow the question or check the original wording.'
    def coverage(r):return min(t['estimate']['query_term_coverage'] or 0 for t in r['traces'])
    best=max(valid,key=lambda r:(coverage(r),-r['timings']['total']))
    label='Your selection' if best is runs[0] else 'AI selection'
    why='the only complete verified result' if len(valid)==1 else 'higher minimum source term coverage' if coverage(valid[0])!=coverage(valid[1]) else 'lower measured latency at equal source term coverage'
    return label+' is preferred for '+why+'. This heuristic cannot establish correctness. Check conditions in the cited pages.'
