"""Exercise the running assistant. Measure source-ID inclusion separately from ranking."""
from corpus import read,write
import live_corpus as live
import requests,time,statistics,json
import numpy as np
from pathlib import Path
R=Path('eval/v2')
service='http://127.0.0.1:8230'
with requests.Session() as s:
    assert s.get(service+'/health').json()['snapshot']==live.snap
    checks=[]
    for c in read(R/'questions.jsonl'):
        start=time.perf_counter()
        response=s.post(service+'/ask',json=dict(policy=c['policy'],question=c['question']),headers={'X-Lab':'expanded'},timeout=45)
        response.raise_for_status();r=response.json()
        ids=[u['id'] for u in r['primary']]
        assert all(i.startswith(c['policy']+':') for i in ids)
        assert all(u['policy']==c['policy'] for group in r['related'].values() for u in group)
        checks.append(dict(id=c['id'],split=c['split'],source=c['insurer'],category=c['category'],gold=c['gold'],quotes=ids,status=r['status'],ms=1000*(time.perf_counter()-start),complete=set(c['gold'])<=set(ids) if c['gold'] else None,verified=r['citations_verified'],exclusions=[u['id'] for u in r['related'].get('exclusion',[])],correct_guard=r['status']==c['expected'] if not c['gold'] else None))
write(R/'live.jsonl',checks)
a=[r for r in checks if r['split']=='test' and r['gold']]
report=dict(snapshot=live.snap,n=len(checks),sample_test=len(a),primary_complete=statistics.mean(x['complete'] for x in a),multi_complete=statistics.mean(x['complete'] for x in a if x['category'].startswith('multi')),guard_pass=sum(x['correct_guard'] for x in checks if not x['gold']),latency_ms=np.percentile([x['ms'] for x in checks],[50,95,99]).tolist())
(R/'live-summary.json').write_text(json.dumps(report,indent=2))
print(report)
