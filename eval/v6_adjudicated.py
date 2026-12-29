"""Paired evaluation after independent human review. Separate from draft V5/V6 results."""
import json
import numpy as np
from scipy.stats import wilcoxon
from agent.review import ROOT,records,tasks
from retrieval.contract import retrieve,Search
from agent.dialog import retrieve as windows
from eval.v5.replay import gain

def score(groups,labels):
    # Credit each evidence ID once. A direct citation is required for reciprocal rank.
    gold={i for i,g in labels.items() if g==3}
    seen=set();rr=0;values=[]
    for rank,ids in enumerate(groups[:10],1):
        new=set(ids)-seen
        values.append(max((labels.get(i,0) for i in new),default=0))
        if not rr and gold&new:rr=1/rank
        seen.update(ids)
    return [gain(values)/gain(sorted(labels.values(),reverse=True)),rr,len(seen&gold)/len(gold)]

def main():
    labels=records('Lead','benchmark')
    if labels.keys()!=tasks()['benchmark'].keys():raise SystemExit('Finish all independent reviews and adjudication first.')
    rows=[]
    for key,label in labels.items():
        if label['decision']!='yes':continue
        task=tasks()['benchmark'][key]
        p,q=task['policy'],task['question']
        row={'id':key}
        for mode in ['fixed','overlap','structure']:
            hits=windows(p,q,'dense',mode,10)
            row[mode]=score([h['ids'] for h in hits],label['grades'])
        for name in ['hybrid','bge']:
            hits=retrieve(Search(policy=p,query=q,k=10,rerank=name=='bge'),True).hits
            row[name]=score([[h.id] for h in hits],label['grades'])
        rows.append(row)
    if not rows:raise SystemExit('No adjudicated positives.')
    result={'answerable':len(rows),'rows':rows,'summary':{}}
    rng=np.random.default_rng(13)
    for mode in ['fixed','overlap','structure','hybrid','bge']:
        summary={}
        for j,metric in enumerate(['ndcg10','mrr10','recall10']):
            delta=np.asarray([r[mode][j]-r['fixed'][j] for r in rows])
            summary[metric]=dict(mean=float(np.mean([r[mode][j] for r in rows])),
                delta=float(delta.mean()),ci95=np.percentile(rng.choice(delta,(3000,len(rows))).mean(axis=1),[2.5,97.5]).tolist(),
                p=float(wilcoxon(delta).pvalue) if delta.any() else 1.,wins=int(sum(delta>0)),losses=int(sum(delta<0)))
        result['summary'][mode]=summary
    (ROOT/'adjudicated.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result['summary'],indent=2))
if __name__=='__main__':main()
