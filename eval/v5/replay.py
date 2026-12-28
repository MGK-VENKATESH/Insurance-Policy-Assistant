"""Run the current retrieval or refusal path for each draft, keeping only IDs and metrics."""
from pathlib import Path
from math import log2
from time import perf_counter
import json,statistics
from corpus import read
from agent.conversations import Prompt
from agent.routing import route
from retrieval.contract import retrieve,Search

def gain(grades):return sum((2**v-1)/log2(i+2) for i,v in enumerate(grades[:10]))
def main():
    rows=[]
    # Warm model and index separately from the measured 30-case sample.
    first=read('data/v5/cases.jsonl')[0]
    retrieve(Search(policy=first['policy'],query='policy wording'))
    for r in read('data/v5/cases.jsonl'):
        key=r['policy'];q=r['question'];start=perf_counter()
        row=dict(id=r['id'],kind=r['kind'])
        if r['kind']=='negative':
            c=route(Prompt(policy=key,question=q),{},{})
            row.update(action=c['status'],correct=not c['requires_retrieval'] and c['status']==('insufficient' if r['expected']=='abstain' else 'refuse'))
        else:
            parts=[s for s in q.removeprefix('Check both clauses separately. ').split('?') if s.strip()] if r['kind']=='routed' else [q]
            ranks=[retrieve(Search(query=part,policy=key,k=10)).hits for part in parts]
            found=list(dict.fromkeys((key+':page:'+str(h.page) if r['kind']=='visual' else h.id) for pair in zip(*ranks) for h in pair))[:10]
            assert all(i.startswith(key+':') for i in found)
            grades=[r['qrels'].get(i,0) for i in found]
            row.update(grades=grades,ideal=sorted(r['qrels'].values(),reverse=True),complete=set(r['gold'])<=set(found))
            row['ndcg']=gain(grades)/gain(row['ideal'])
        row['ms']=round((perf_counter()-start)*1000,3);rows.append(row)
    Path('docs/v5/replay.json').write_text(json.dumps(rows,indent=2))
    print(len(rows),statistics.mean(r['ndcg'] for r in rows if 'ndcg' in r),sum(r.get('correct',False) for r in rows))
if __name__=='__main__':main()
