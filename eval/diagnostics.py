"""Distinguish observed misses from deliberately corrupted contexts."""
from eval.benchmark import *
from collections import defaultdict,Counter
import live_corpus as live
def diagnose():
    methods=['fixed','dense','bm25','hybrid','bge','graph']
    cases=read(R.parent/'comparisons.jsonl');test={}
    diagnostics={};breakdown=[]
    for m in methods:
        a={r['id']:r for r in read(R/f'{m}.jsonl') if r['split']=='test' and r['gold']}
        test[m]=a
        diagnostics[m]=dict(comparisons=len(cases),both_complete=sum(all(a[i]['complete'] for i in c['arms']) for c in cases))
        for col in ['insurer_id','insurance_category','category']:
            for v in sorted({x[col] for x in a.values()}):
                b=[x for x in a.values() if x[col]==v]
                breakdown.append(dict(method=m,dimension=col,group=v,n=len(b),**{k:round(statistics.mean(x[k] for x in b),4) for k in ['complete','ndcg10','mrr10','contamination']}))
    write(R/'groups.jsonl',breakdown)
    for m,base in [('bge','hybrid'),('graph','bge'),('graph','hybrid')]:
        a=list(test[m].values());b=list(test[base].values())
        assert [x['id'] for x in a]==[x['id'] for x in b]
        diagnostics[m+' vs '+base]=dict(paired=paired(a,b,'ndcg10'),wins=sum(x['ndcg10']>y['ndcg10'] for x,y in zip(a,b)),losses=sum(x['ndcg10']<y['ndcg10'] for x,y in zip(a,b)))
    (R/'diagnostics.json').write_text(json.dumps(diagnostics,indent=2))
    probes=[]
    for name,pred in [('Missing exclusion',lambda x:x.get('exclusion_recall')==0),('Incomplete multi-hop',lambda x:x['category']=='multi-hop' and not x['complete']),('Missing primary reference',lambda x:not x['complete'])]:
        hit=next((x for x in test['fixed'].values() if pred(x)),None)
        if hit:probes.append(dict(scenario='Observed · '+name,**hit))
    a=next(iter(test['fixed'].values()))
    for name,condition in [('Wrong insurer',lambda p,r:r['insurer_id']!=a['insurer_id']),('Wrong policy',lambda p,r:p!=a['policy'] and r['insurer_id']==a['insurer_id']),('Wrong version',lambda p,r:r['uin'] and p!=a['policy'] and r['uin'].split('V')[0]==a['version'].split('V')[0])]:
        p=next((p for p,r in live.policies.items() if condition(p,r)),None)
        if not p:continue
        hit=search(p,a['question'],'dense','structure',directory=root)[0]
        probes.append(dict(scenario='Constructed · '+name,question=a['question'],missing=a['gold'],response=hit['text'],foreign=hit['ids'],detected=hit['policy']!=a['policy']))
    from agent.assistant import verify
    d=load(a['policy']);u=dict(d['units'][0],text='Unsupported claim')
    probes.append(dict(scenario='Constructed · unsupported quotation',question=a['question'],missing=a['gold'],response='Rejected' if not verify(a['policy'],u,d['pages']) else 'Unexpected acceptance'))
    write(R/'probes.jsonl',probes)
    print(diagnostics)
if __name__=='__main__':diagnose()
