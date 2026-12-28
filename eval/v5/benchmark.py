"""Recompute paired metrics from immutable local runs with ranx 0.3.x."""
import json,os
os.environ.setdefault('NUMBA_NUM_THREADS','2')
from pathlib import Path
import numpy as np
from scipy.stats import wilcoxon
from ranx import Qrels,Run,evaluate
out={};paired={};samples={}
for method in ['fixed','hybrid','bge']:
    rows={r['id']:r for r in map(json.loads,open(f'eval/v2/reports/{method}.jsonl')) if r['split']=='test' and r['gold']}
    ranks={};grades={};exact={}
    for key,r in rows.items():
        grades[key]={k:v for k,v in r['qrels'].items() if v>0}
        exact[key]={k:1 for k in r['gold']}
        seen=set();rank={}
        for i,h in enumerate(r['ranking']):
            # Existing harness credits the highest new grade once per window.
            new=set(h['ids'])-seen;seen.update(new)
            best=max(sorted(new),key=lambda k:r['qrels'].get(k,0),default='miss'+str(i))
            rank[best]=float(100-i)
        ranks[key]=rank
    run=Run(ranks)
    nd=evaluate(Qrels(grades),run,'ndcg_burges@10',make_comparable=True,return_mean=False)
    em=evaluate(Qrels(exact),run,['mrr@10','recall@5','recall@10'],make_comparable=True,return_mean=False)
    values={'ndcg10':np.asarray(nd), 'mrr10':np.asarray(em['mrr@10']),'projected_recall5':np.asarray(em['recall@5']),'projected_recall10':np.asarray(em['recall@10'])}
    if method=='fixed':keys=sorted(rows)
    assert sorted(rows)==keys
    out[method]={k:float(v.mean()) for k,v in values.items()}
    for k in ['ndcg10','mrr10']:
        expected=np.array([rows[i][k] for i in keys])
        assert np.allclose(expected,values[k]),(method,k,expected.mean(),values[k].mean())
    samples[method]=values
    if method!='fixed':
        paired[method]={}
        for k in ('ndcg10','mrr10'):
            d=values[k]-samples['fixed'][k]
            rng=np.random.default_rng(13)
            ci=np.percentile(rng.choice(d,(3000,len(d))).mean(axis=1),[2.5,97.5])
            paired[method][k]=dict(delta=d.mean(),ci95=ci.tolist(),p=wilcoxon(d).pvalue,wins=int(sum(d>1e-10)),losses=int(sum(d< -1e-10)))
result=dict(n=len(keys),metrics=out,vs_fixed=paired,labels='draft, repeated templates; query bootstrap; one best new ID per rank')
print(result)
Path('docs/v5/paired.json').write_text(json.dumps(result,indent=2))
