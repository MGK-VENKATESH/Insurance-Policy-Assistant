"""Local V6 acceptance replay. Writes IDs and measurements only to the report."""
from pathlib import Path
import json,time,statistics
import live_corpus as live
from agent import dialog,routing
from agent.conversations import Prompt
from retrieval.contract import retrieve,Search
from eval.v5.replay import gain
from corpus import read

def main():
    rows=[]
    cases=read('data/v5/cases.jsonl')
    for c in cases:
        p,q=c['policy'],c['question']
        row=dict(id=c['id'],kind=c['kind'])
        rows.append(row)
        if c['kind']=='negative':
            ctx=routing.route(Prompt(question=q,policy=p),{},{})
            row['correct']=not ctx['requires_retrieval'] and ctx['status']==('insufficient' if c['expected']=='abstain' else 'refuse')
            continue
        grades=c['qrels']
        gold=set(c['gold'])
        def key(i):
            return p+':page:'+i.split(':')[1] if c['kind']=='visual' else i
        for method in ('v6','bge','fixed','overlap','structure'):
            start=time.perf_counter()
            if method in ('v6','bge'):
                hits=retrieve(Search(policy=p,query=q,k=10,rerank=method=='bge'),True).hits
                groups=[[key(h.id)] for h in hits]
            else:
                groups=[[key(i) for i in h['ids']] for h in dialog.retrieve(p,q,'dense',method,10)[:10]]
            ms=round(1000*(time.perf_counter()-start),2)
            seen=set();values=[]
            for group in groups:
                values.append(max((grades.get(i,0) for i in set(group)-seen),default=0))
                seen.update(group)
            row[method]=dict(ms=ms,complete=gold<=seen,recall=len(gold&seen)/len(gold),
                             ndcg=gain(values)/gain(sorted(grades.values(),reverse=True)),
                             hits=sorted(gold&seen))
        print(c['id'],row['v6']['complete'],row['bge']['complete'],flush=True)
    summary={}
    for method in ('fixed','overlap','structure','v6','bge'):
        subset=[r[method] for r in rows if method in r]
        summary[method]={k:statistics.mean(x[k] for x in subset) for k in ('ndcg','recall','complete')}
    report=dict(snapshot=live.snap,labels='draft, development only',summary=summary,cases=rows)
    Path('docs/v6/replay.json').write_text(json.dumps(report,indent=2))
    print(summary)
if __name__=='__main__':main()
