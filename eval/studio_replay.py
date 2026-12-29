"""Same questions, scope, K and retrieval. No generated answer scores."""
import time,json
from pathlib import Path
from statistics import mean
import numpy as np
from corpus import read
from agent import comparison as c,dialog as d
from agent.conversations import Prompt
from app import settings

def replay(reuse=False):
    bank=[r for r in read('eval/v2/lab.jsonl') if r['snapshot']==d.live.snap and max(r['qrels'].values(),default=0)>=2]
    report=dict(snapshot=d.live.snap,dataset='eval/v2/lab.jsonl',labels='draft grade >=2, positive cases only',k=5,methods=[],rows=[])
    previous=json.loads(Path('docs/v6/studio-results.json').read_text()) if reuse else {}
    assert not previous or previous['snapshot']==report['snapshot'] and previous['k']==5
    for arch in ['naive','advanced','modular','graph','light','property','neo','microsoft']:
        sample=bank[:6]
        runs=[]
        for r in sample:
            cached=next((a for a in previous.get('rows',[]) if a['method']==arch and a['id']==r['id']),None)
            if cached and arch!='microsoft':
                runs.append(cached)
                continue
            x=Prompt(question=r['question'],policy=r['policy'],top=5,retrieval='hybrid',architecture=arch)
            t=time.perf_counter()
            trace={}
            try:
                ids,_=c.rank(x,x.policy,d.live.load(x.policy),x.question,settings(),trace)
                row=c.measures(ids,r['qrels'],5,trace['initial'],ids[:5])
            except Exception as e:
                row=dict(error=type(e).__name__)
                print(arch,type(e).__name__,str(e)[:140],flush=True)
            runs.append(dict(method=arch,id=r['id'],ms=d.elapsed(t),**row))
        report['rows']+=runs
        ok=[r for r in runs if 'error' not in r]
        summary=dict(method=arch,n=len(runs),completed=len(ok),failures=len(runs)-len(ok))
        # An unsuccessful request returns an empty ranking for this comparison.
        summary['scoring']='All attempts, empty ranking on error'
        if ok:
            summary.update({key:mean(r.get(key,0) for r in runs) for key in ['precision','recall','ndcg','hit','reciprocal_rank','average_precision']})
            summary.update(p50=float(np.median([r['ms'] for r in runs])),p95=float(np.percentile([r['ms'] for r in runs],95)))
        report['methods'].append(summary)
        print(summary,flush=True)
    dest=Path('docs/v6/studio-results.json')
    dest.with_suffix('.tmp').write_text(json.dumps(report,indent=2))
    dest.with_suffix('.tmp').replace(dest)
if __name__=='__main__':replay()
