"""Blind independent reviewer packs and real-label-only scoring."""
from corpus import read,write
import live_corpus as live
from pathlib import Path
import hashlib,math,json,random
from collections import Counter
R=Path('eval/v2')
def prepare():
    cases=[c for c in read(R/'questions.jsonl') if c['gold']]
    rng=random.Random(13);rng.shuffle(cases)
    needed=math.ceil(.20*sum(len(c['qrels']) for c in cases))
    items=[]
    for j,c in enumerate(cases):
        if len(items)>=needed and j>=.2*len(cases):break
        p=c['policy'];doc={u['id']:u for u in live.load(p)['units']}
        for i in c['qrels']:
            u=doc[i]
            items.append(dict(key=c['id']+'|'+i,question=c['question'],edition=p,source=live.policies[p]['source'],page=u['page'],passage=u['text'],grade=None))
    for tag in ['A','B']:
        rng.shuffle(items)
        f=R/f'reviewer-{tag}.jsonl'
        if not f.exists():write(f,items)
    print(len(items),'judgments',j,'questions')
def score():
    from sklearn.metrics import cohen_kappa_score
    files=[read(R/f'reviewer-{tag}.jsonl') for tag in ['A','B']]
    a,b=[{r['key']:r['grade'] for r in rows} for rows in files]
    assert a.keys()==b.keys()
    keys=[k for k in a if all(type(g)==int and g in range(4) for g in [a[k],b[k]])]
    if len(keys)!=len(a):print('Pending',len(a)-len(keys),'independent pairs');return
    print('Unweighted kappa',cohen_kappa_score([a[k] for k in keys],[b[k] for k in keys]))
if __name__=='__main__':prepare();score()
