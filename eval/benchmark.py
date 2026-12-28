"""Paired evidence ranking and constrained extractive answering."""
from retrieval.rerank import *
from retrieval.release_graph import connect,traverse
from live_corpus import root,load,snap
import csv,statistics
from scipy.stats import wilcoxon
R=Path('eval/v2/reports')
R.mkdir(exist_ok=True)
def ms(t):return round((time.perf_counter()-t)*1000,3)
def score(c,hits,units,budget=5):
    # Each evidence item earns credit once, at the first chunk containing it.
    gold=set(c['gold']);ex=set(c['exclusions']);seen=set();grades=[];coverage=[]
    for h in hits:
        new=set(h['ids'])-seen
        grades.append(max([c['qrels'].get(i,0) for i in new]+[0]))
        seen.update(new);coverage.append(len(seen & gold)/max(1,len(gold)))
    t=time.perf_counter()
    refused=bool(re.search('guarantee|claim.*approved',c['question'],re.I))
    unknown='personal claim' in c['question'].lower()
    ctx=hits[:budget];ids=flatten(ctx)
    # Only quote intact evidence that is present in the retrieved text.
    references=[i for i in ids if units[i]['text'] in ' '.join(h['text'] for h in ctx)]
    words=set(tokens(c['question']))-set('the and what does how is which for a of in to say about'.split())
    references.sort(key=lambda i:-len(words & set(tokens(units[i]['text']))))
    selected=[] if refused or unknown else references[:3]
    answer='\n'.join(f"{units[i]['text']} [{i}]" for i in selected) or ('Cannot predict claims.' if refused else 'Insufficient evidence.')
    out=dict(response=answer,citations=selected,generation_ms=ms(t),missing=sorted(gold-set(selected)),contamination=int(any(units[i]['policy']!=c['policy'] for i in ids)))
    if not gold:return dict(out,abstention=int(not selected and refused==(c['expected']=='refuse')))
    def recall(k):return coverage[min(k,len(hits))-1] if hits else 0
    def precision(k):return sum(bool(set(h['ids']) & gold) for h in hits[:k])/k
    def gain(k):
        dcg=sum((2**v-1)/np.log2(i+2) for i,v in enumerate(grades[:k]))
        ideal=sum((2**v-1)/np.log2(i+2) for i,v in enumerate(sorted(c['qrels'].values(),reverse=True)[:k]))
        return float(dcg/ideal)
    out.update(ndcg5=gain(5),ndcg10=gain(10),mrr10=next((1/i for i,v in enumerate(grades[:10],1) if v==3),0),precision5=precision(5),recall5=recall(5),recall10=recall(10),context_recall=recall(budget),context_precision=precision(budget),complete=int(gold<=set(selected)),completeness=len(gold&set(selected))/len(gold))
    if len(hits)>=20:out['recall20']=recall(20)
    if ex:out.update(exclusion_recall=int(ex<=set(selected)),exclusion_context=int(ex<=set(ids)))
    if selected:out['citation_match']=sum(units[i]['text'] in answer for i in selected)/len(selected)
    return out
def run(method,db=None):
    cfg=json.loads(Path('config/current.json').read_text())
    output=[]
    cached={r['id']:r for r in read(R/'hybrid.jsonl')} if method in ('bge','graph','bge5','bge3') else {}
    for c in read('eval/v2/lab.jsonl'):
        p=c['policy'];q=c['question'];us={u['id']:u for u in load(p)['units']}
        t=time.perf_counter();rank_ms=graph_ms=0
        mode=method if method in ('fixed','overlap') else 'structure'
        kind='dense' if method in ('fixed','overlap','dense') else 'bm25' if method=='bm25' else 'hybrid'
        if cached:
            hits=cached[c['id']]['ranking'];retrieval_ms=cached[c['id']]['retrieval_ms']
        else:
            hits=search(p,q,kind,mode,cfg['k'],cfg['depth'],directory=root)
            retrieval_ms=ms(t)
        if method in ('bge','bge5','graph','bge3'):
            ranked=json.loads((root/(c['id']+'.json')).read_text())
            assert ranked['original']==c['original']
            rank_ms=ranked['ms'];allowed=flatten(hits[:5 if method=='bge5' else 10])
            hits=[h for h in ranked['results'] if h['ids'][0] in allowed]
        if method=='graph':
            t=time.perf_counter()
            ids=traverse(db,p,[x for x in tokens(q) if len(x)>3])
            graph_ms=ms(t)
            hits=[dict(text=us[i]['text'],ids=[i],score=None) for i in ids]+[h for h in hits if h['ids'][0] not in ids]
        result=score(c,hits,us,3 if method=='bge3' else 5)
        result.update(retrieval_ms=retrieval_ms,rank_ms=rank_ms,graph_ms=graph_ms,total_ms=round(retrieval_ms+rank_ms+graph_ms+result['generation_ms'],3))
        output.append(dict(**c,method=method,retrieved_contexts=[h['text'] for h in hits[:5]],user_input=q,ranking=[{k:v for k,v in h.items() if k!='text'} for h in hits],**result))
    write(R/f'{method}.jsonl',output)
    return output
def summarize(rows):
    keys='ndcg5 ndcg10 mrr10 precision5 recall5 recall10 recall20 context_recall context_precision exclusion_recall exclusion_context complete completeness citation_match contamination abstention retrieval_ms rank_ms graph_ms generation_ms total_ms'.split()
    out={k:round(statistics.mean(r[k] for r in rows if k in r),5) for k in keys if any(k in r for r in rows)}
    for k,cat in [('multi_hop','multi-hop'),('waiting','waiting'),('limit','limit')]:
        values=[x['complete'] for x in rows if x['category']==cat and 'complete' in x]
        if values:out[k]=statistics.mean(values)
    for i in (50,95,99):out[f'p{i}']=round(float(np.percentile([r['total_ms'] for r in rows],i)),3)
    return out
def paired(a,b,key):
    d=np.array([x[key]-y[key] for x,y in zip(a,b) if key in x and key in y])
    low,high=np.percentile(np.random.default_rng(13).choice(d,(2000,len(d))).mean(axis=1),[2.5,97.5])
    return dict(n=len(d),delta=float(d.mean()),low=float(low),high=float(high),p=float(wilcoxon(d).pvalue) if np.any(d) else 1.)
def report(methods):
    summary=[];pairs={}
    for m in methods:
        rows=read(R/f'{m}.jsonl')
        for split in ('validation','test'):
            part=[r for r in rows if r['split']==split]
            summary.append(dict(method=m,split=split,n=len(part),**summarize(part)))
        if m!='fixed':
            base=[x for x in read(R/'fixed.jsonl') if x['split']=='test']
            pairs[m]={k:paired(part,base,k) for k in ('ndcg10','mrr10','complete')}
            pairs[m]['relative_ndcg']=pairs[m]['ndcg10']['delta']/summarize(base)['ndcg10']
    for name,obj in [('summary',summary),('paired',pairs)]: (R/f'{name}.json').write_text(json.dumps(obj,indent=2))
    with open(R/'summary.csv','w') as f:
        w=csv.DictWriter(f,sorted(set().union(*(r.keys() for r in summary))));w.writeheader();w.writerows(summary)
if __name__=='__main__':
    methods=['fixed','overlap','dense','bm25','hybrid','bge5','bge3','bge','graph']
    # Warm the model before timing. Keep initial per-shard loading in the trace.
    query('warmup')
    with connect() as db:
        for i,m in enumerate(methods):
            print(m,flush=True);run(m,db);report(methods[:i+1])
