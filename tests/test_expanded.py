import os
os.environ['POLICY_DB']='tests.sqlite'
from fastapi.testclient import TestClient
import app,live_corpus as live,corpus as lab
from agent.assistant import ask
from retrieval.index import search
import json,numpy as np,hashlib
from collections import Counter
client=TestClient(app.app)
lic=next(p for p,r in live.policies.items() if 'Jan Suraksha' in r['name'])
nia=lab.subset[4]
def test_live_snapshot_and_filters():
    v=client.get('/api/overview').json()
    assert v['lab_snapshot']!=v['snapshot']==live.snap
    assert len(v['insurers'])>=2
    a=client.get('/api/policies?kind=wording').json()
    assert len(set(r['uin'] for r in a if r['uin']))>=100
    assert sum(r['units'] for r in a)>=100000
    assert all(r['indexed'] and r['kind']=='wording' for r in a)
    assert all(r['insurer'].startswith('Life') for r in client.get('/api/policies?insurer=Life').json())
def test_deployed_records():
    for p,r in live.policies.items():
        assert hashlib.sha256(lab.Path(r['file']).read_bytes()).hexdigest()==r['sha256']
        doc=live.load(p)
        rows=lab.read(live.root/f'{p}-structure.jsonl')
        vectors=np.load(live.root/f'{p}-structure.npy')
        assert len(rows)==len(doc['units'])==len(vectors)==r['units']
        assert np.allclose(np.linalg.norm(vectors,axis=1),1,atol=.0001)
        seen=set()
        for h,u in zip(rows,doc['units']):
            assert h['ids']==[u['id']] and h['text']==u['text']
            assert app.verify(p,u,doc['pages'])
            assert u['text'].casefold() not in seen
            seen.add(u['text'].casefold())
def test_two_part_and_isolation():
    q='How long is the grace period for premium payment? How long is the free look period?'
    result=client.post('/api/compare',json=dict(policy=lic,other=nia,question=q)).json()
    for p,x in zip([lic,nia],result):
        assert len(x['parts'])==2 and all(y['primary'] for y in x['parts'])
        assert all(u['policy']==p for u in x['primary'])
        assert all(u['policy']==p for items in x['related'].values() for u in items)
        assert x['insurer']==live.policies[p]['insurer']
    assert ask(lic,'What is the grace period? Unicorn racing?')['status']=='abstain'
    assert ask(lic,'What is the grace period? Will my claim be approved?')['status']=='refuse'
def test_automated_cases():
    cases=lab.read('eval/v2/questions.jsonl')
    assert all(c['snapshot']==live.snap and c['human']=='pending' for c in cases)
    assert len({c['id'] for c in cases})==len(cases)
    assert len([c for c in cases if not c['gold']])>=20
    for x in lab.read('eval/v2/rankings.jsonl'):
        assert all(i.startswith(x['id'].split('-')[0]+':') for i in x['ranking'])
