from retrieval.index import *
from itertools import chain
@lru_cache
def cross():
    from sentence_transformers import CrossEncoder
    return CrossEncoder('.runtime/bge',max_length=192)
def rerank(q,hits):
    if not hits:return []
    # The default ten candidates fit into one forward pass. Cap larger calls.
    values=cross().predict([(q,x['text']) for x in hits],batch_size=10,show_progress_bar=False)
    return sorted([dict(x,rerank=float(v)) for x,v in zip(hits,values)],key=lambda x:-x['rerank'])
def ndcg(ids,grades,k=10):
    def dcg(values):return sum((2**v-1)/np.log2(i+2) for i,v in enumerate(values[:k]))
    ideal=dcg(sorted(grades.values(),reverse=True))
    return float(dcg([grades.get(i,0) for i in ids])/ideal) if ideal else 0.
def flatten(hits):return list(dict.fromkeys(chain.from_iterable(c['ids'] for c in hits)))
if __name__=='__main__':
    cases=read('eval/questions.jsonl')
    while not all((root/f'{p}-structure.npy').exists() for p in subset):time.sleep(2)
    # RRF tuning is confined to validation. Held-out scores never enter selection.
    trials={}
    for k in (60,20,100):
        for depth in (20,30):
            trials[k,depth]=float(np.mean([ndcg(flatten(search(q['policy'],q['question'],k=k,depth=depth)),q['qrels']) for q in cases if q['gold'] and q['split']=='validation']))
    best=max(trials,key=trials.get)
    Path('config/current.json').write_text(json.dumps(dict(k=best[0],depth=best[1],validation={str(k):v for k,v in trials.items()}),indent=2))
    print(trials,flush=True)
    for c in cases:
        out=root/(c['id']+'.json')
        if out.exists():continue
        q=c['question'];hits=search(c['policy'],q,k=best[0],depth=best[1])
        t=time.perf_counter();ranked=rerank(q,hits[:10])
        out.write_text(json.dumps(dict(results=ranked,ms=1000*(time.perf_counter()-t))))
        print(c['id'],flush=True)
