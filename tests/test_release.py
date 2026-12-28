"""Regression checks for the versioned corpus, graph and local UI contract."""
import os
os.environ['POLICY_DB']='tests.sqlite'
import json,hashlib
from collections import defaultdict
from urllib.parse import urlparse
from fastapi.testclient import TestClient
import app, live_corpus as live
from corpus import read,Path
from retrieval.release_graph import connect,traverse
from agent.assistant import ask,verify
client=TestClient(app.app)
a=list(live.policies.values())
star=next(x for x in a if x['insurer_id']=='star')
ergo=next(x for x in a if x['insurer_id']=='ergo' and x['category']=='health')
def test_registry_and_levels():
    registry={x['id']:x for x in json.load(open('config/insurers.json'))}
    assert len({x['insurer_id'] for x in a})>=4
    assert len({x['category'] for x in a})>=12
    assert ergo['sector']=='general' and ergo['product_sector']=='health'
    for x in a:
        r=registry[x['insurer_id']]
        assert x['insurer']==r['name'] and x['sector']==r['sector']
        assert urlparse(x['source']).hostname.endswith('.'+r['domain'])
        assert x['snapshot']==live.snap and x['active']
def test_release_uniqueness_and_exclusions():
    for key in ['sha256','text_hash','id']:
        assert len(set(r[key] for r in a))==len(a)
    for x in read('docs/upgrade/inactive.jsonl'):
        p=x['sha256'][:14]
        assert p not in live.policies and not list(live.root.glob(p+'*'))
        assert client.get('/api/pdf/'+p).status_code==404
def test_dashboard_filters():
    for k in ['insurer_id','category','sector','version','uin','kind']:
        b=client.get('/api/policies',params={k:ergo[k]}).json()
        assert b and all(x[k]==ergo[k] for x in b)
    b=client.get('/api/policies?sort=pages&limit=4&offset=1').json()
    assert len(b)==4 and [x['pages'] for x in b]==sorted(r['pages'] for r in a)[1:5]
    b=client.get('/api/policies/'+star['id']+'/clauses?tag=exclusion').json()
    assert b and all('exclusion' in x['tags'] for x in b)
def test_scope_conflict_and_detection():
    assert ask(star['id'],'LIC grace period?')['status']=='abstain'
    assert ask(star['id'],'How does HDFC ERGO define accident?')['status']=='abstain'
    assert client.post('/ask',json=dict(question='Which waiting period?')).status_code==422
    b=client.post('/ask',json=dict(question='Which wording identifies UIN '+star['uin']+'?')).json()
    assert b['policy']==star['id'] and b['source']==star['source']
def test_comparison_citations():
    b=client.post('/api/compare',json=dict(policy=ergo['id'],other=star['id'],question='What waiting period applies to pre-existing diseases?')).json()
    for r,x in zip(b,[ergo,star]):
        assert r['insurer_id']==x['insurer_id'] and r['citations_verified']
        assert r['related']['exclusion'] and r['related']['waiting']
        d=live.load(x['id']);us={u['id']:u for u in d['units']}
        for u in r['primary']+sum(r['related'].values(),[]):
            assert u['policy']==x['id'] and verify(x['id'],us[u['id']],d['pages']) and us[u['id']]['text']==u['text']
def test_graph_resolution():
    edges=read('eval/v2/triples.jsonl')
    assert all(e['entity'].startswith(e['policy']+':') and e['policy'] in live.policies and e['snapshot']==live.snap for e in edges)
    with connect() as db:
        for x in [star,ergo]:
            ids=traverse(db,x['id'],['period','claim','accident','hospital'])
            assert ids and all(i.startswith(x['id']+':') for i in ids)
def test_label_integrity():
    families=defaultdict(set);groups=defaultdict(list)
    for c in read('eval/v2/questions.jsonl'):
        families[c['family']].add(c['split']);groups[c['policy']].append(c)
    assert all(len(v)==1 for v in families.values())
    for p,b in groups.items():
        units={u['id']:u for u in live.load(p)['units']}
        for c in b:
            assert set(c['qrels'])<=units.keys() and c['reference']==' '.join(units[i]['text'] for i in c['gold'])
            assert c['insurer_id']==live.policies[p]['insurer_id']
def test_settings_roundtrip():
    old=client.get('/api/settings').json()
    try:
        b=dict(count=2,insurer='star',category='health',mode='bge')
        assert client.post('/api/settings',json=b).status_code==200
        assert client.get('/api/settings').json().items()>=b.items()
        assert client.post('/api/settings',json=dict(insurer='unknown')).status_code==422
    finally:client.post('/api/settings',json=old)
def test_release_indexes():
    for x in a:
        p=x['id'];a1=read(live.root/f'{p}-structure.jsonl')
        assert len(read(live.root/f'{p}.bm25'))==len(a1)
        assert all(h['snapshot']==live.snap and h['policy']==p and h['version']==x['version'] and h['insurer_id']==x['insurer_id'] for h in a1)
def test_executed_release():
    for i in range(1,7):
        text=Path(f'notebooks/Lab_{i}.ipynb').read_text()
        assert live.snap in text and '"output_type": "error"' not in text
    for m in ['fixed','hybrid','graph','bge']:
        assert all(x['snapshot']==live.snap for x in read(f'eval/v2/reports/{m}.jsonl'))
