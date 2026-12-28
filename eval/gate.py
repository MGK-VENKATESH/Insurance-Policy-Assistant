"""Offline regression check of the 30 frozen paired traces."""
from pathlib import Path
import json,statistics,math
def read(name):return [json.loads(line) for line in Path(name).read_text().splitlines()]
byid={r['id']:r for r in read('eval/reports/hybrid.jsonl')}
scores=[];times=[]
cases=read('eval/gold30.jsonl')
assert len(cases)==30
for c in cases:
    r=byid[c['id']]
    assert c['policy']==r['policy'] and c['snapshot']==r['snapshot']
    assert all(x.startswith(c['policy']+':') for x in r['citations'])
    times.append(r['total_ms'])
    if not c['gold']:
        assert not r['citations'] and r['abstention']==1
        continue
    assert all('['+x+']' in r['response'] for x in r['citations'])
    assert r['citation_match']==1
    def gain(a):return sum((2**x-1)/math.log2(i+2) for i,x in enumerate(a[:10]))
    grades=[c['qrels'].get(h['ids'][0],0) for h in r['ranking']]
    scores.append(gain(grades)/gain(sorted(c['qrels'].values(),reverse=True)))
print('NDCG@10',statistics.mean(scores),'nearest rank p99 ms',max(times),'n',len(cases))
assert statistics.mean(scores)>=.63 and max(times)<2000
