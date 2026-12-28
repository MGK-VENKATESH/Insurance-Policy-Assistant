"""Audit frozen draft labels and sample a paired, product-disjoint laboratory."""
from eval.expanded import *
from collections import defaultdict,Counter
import random,csv
from retrieval.index import chunk,embed,np,time
from retrieval.rerank import rerank,flatten
def prepare():
    rng=random.Random(13)
    draft=cases();old=read('data/history/original/eval/v2/questions.jsonl')
    audit=[];rows={x['id']:x for x in draft}
    for x in old:
        c=rows.get(x['id'])
        reason='inactive edition' if x['policy'] not in live.policies else 'unsupported or replaced'
        if c and c['gold']==x['gold'] and c['reference']==x['reference']:reason='matched active spans'
        elif not x['gold'] and x['policy'] in live.policies:
            rows[x['id']]=x;reason='retained guard'
        audit.append(dict(id=x['id'],reason=reason))
    write(out/'question-audit.jsonl',audit)
    groups=defaultdict(list);seen=set()
    for c in rows.values():
        p=c['policy'];r=live.policies[p]
        key=(p,c['question'].casefold())
        if key in seen:continue
        seen.add(key)
        # Avoid splitting UIN revisions and aliases with identical product titles.
        family=r['insurer_id']+':'+re.sub(r'V\d+$','',r['uin'] or re.sub(r'\W+','',r['name'].lower()))
        bucket=int(hashlib.sha256(family.encode()).hexdigest()[:8],16)%10
        split='test' if r['insurer_id']=='star' or bucket>=4 else 'development' if bucket==0 else 'validation'
        c.update(snapshot=live.snap,insurer_id=r['insurer_id'],insurer=r['insurer'],insurance_category=r['category'],policy_version=r['version'],family=family,split=split)
        groups[p].append(c)
    full=sum(groups.values(),[])
    write(out/'questions.jsonl',full)
    lab=[];selected=[]
    for insurer in ['lic','nia','ergo','star']:
        for split,n in [('validation',2),('test',4)]:
            pool=[p for p,a in groups.items() if a[0]['insurer_id']==insurer and a[0]['split']==split and len(a)>=2]
            rng.shuffle(pool)
            # Prefer topic diversity and include both multi-part and exclusion questions.
            pool.sort(key=lambda p:-sum(x['category'].startswith('multi') for x in groups[p]))
            cats=set()
            for j in range(min(n,len(pool))):
                p=next((p for p in pool if live.policies[p]['category'] not in cats),pool[0])
                pool.remove(p);cats.add(live.policies[p]['category'])
                selected.append(p)
                for c in groups[p]:
                    lab.append(dict(c,id=f'Q{len(lab)+1:03}',original=c['id'],category='multi-hop' if c['category'].startswith('multi') else c['category']))
    write(out/'lab.jsonl',lab)
    (out/'subset.json').write_text(json.dumps(dict(snapshot=live.snap,seed=13,selection='per insurer up to two validation and four test editions with >=2 cases, prioritize multi-part then distinct categories',documents=selected,insurers=Counter(live.policies[p]['insurer_id'] for p in selected),questions=len(lab)),indent=2))
    # Pair the two policy-scoped legs only when both have relevant annotations.
    comparisons=[]
    for i,a in enumerate(lab):
        if not a['gold'] or a['split']!='test':continue
        for b in lab[i+1:]:
            if b['split']=='test' and b['question']==a['question'] and b['insurer_id']!=a['insurer_id'] and a['insurance_category']==b['insurance_category']:
                comparisons.append(dict(arms=[a['id'],b['id']],question=a['question'],snapshot=live.snap))
    write(out/'comparisons.jsonl',comparisons)
    sample=rng.sample(full,min(120,len(full)))
    for reviewer in 'AB':
        dest=out/f'annotation-{reviewer}.csv'
        if not dest.exists():
            with dest.open('w') as f:
                w=csv.writer(f);w.writerow(['snapshot','id','document','question','answerable_0_1','evidence_ids','exclusion_ids','notes'])
                for c in sample:w.writerow([live.snap,c['id'],c['policy'],c['question'],'','','',''])
    print(len(full),Counter(x['split'] for x in full),len(lab),len(comparisons),Counter(x['category'] for x in lab),flush=True)
    return lab,selected
def windows(selected):
    with open(out/'index.tsv','w') as f:
        print('policy mode chunks seconds vector_bytes split_boundaries',file=f)
        for p in selected:
            for mode in ('fixed','overlap','structure'):
                t=time.monotonic();base=live.root/f'{p}-{mode}'
                cache=Path('data/93c74444424e')/base.name
                if mode!='structure' and not base.with_suffix('.npy').exists() and cache.with_suffix('.npy').exists():
                    import shutil
                    a=read(cache.with_suffix('.jsonl'))
                    assert a==[dict(c,snapshot='93c74444424e',policy=p,chunk=f'{p}:{mode}:{j}') for j,c in enumerate(chunk(p,mode,live.load))]
                    write(base.with_suffix('.jsonl'),[dict(c,snapshot=live.snap) for c in a])
                    for ext in ('.npy','.time'):shutil.copyfile(cache.with_suffix(ext),base.with_suffix(ext))
                if not base.with_suffix('.npy').exists():
                    a=chunk(p,mode,live.load)
                    for j,h in enumerate(a):h.update(snapshot=live.snap,policy=p,chunk=f'{p}:{mode}:{j}')
                    write(base.with_suffix('.jsonl'),a)
                    np.save(base,embed([c['text'] for c in a]))
                    base.with_suffix('.time').write_text(str(time.monotonic()-t))
                a=read(base.with_suffix('.jsonl'))
                sec=float((live.root/f'{p}.ready' if mode=='structure' else base.with_suffix('.time')).read_text())
                us={u['id']:u['text'] for u in live.load(p)['units']}
                print(p,mode,len(a),round(sec,3),base.with_suffix('.npy').stat().st_size,sum(us[i] not in h['text'] for h in a for i in h['ids']),file=f,flush=True)
def tune(lab):
    trials={}
    for k in (60,20,100):
        for depth in (20,30):
            trials[k,depth]=statistics.mean(ndcg(flatten(search(c['policy'],c['question'],k=k,depth=depth,directory=live.root)),c['qrels']) for c in lab if c['gold'] and c['split']=='validation')
    k,d=max(trials,key=trials.get)
    Path('config/current.json').write_text(json.dumps(dict(snapshot=live.snap,k=k,depth=d,validation={str(t):v for t,v in trials.items()}),indent=2))
    print(trials,flush=True)
    for c in lab:
        target=live.root/(c['id']+'.json');q=c['question']
        hits=search(c['policy'],q,k=k,depth=d,directory=live.root)
        t=time.perf_counter();ranked=rerank(q,hits[:10])
        target.write_text(json.dumps(dict(results=ranked,ms=1000*(time.perf_counter()-t),original=c['original'])))
        print(c['id'],flush=True)
if __name__=='__main__':
    lab,selected=prepare();windows(selected);tune(lab);evaluate(read(out/'questions.jsonl'))
