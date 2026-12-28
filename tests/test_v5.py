from fastapi.testclient import TestClient
import app
from agent import uploads
from test_uploads import client,upload,turn
import live_corpus as live

def test_v5_contract():
    api=TestClient(app.app)
    p='0cbb29a799a24e'
    x=dict(query='What is the waiting period?',policy=p,k=3,regions=True)
    a=api.post('/api/v5/retrieve',json=x).json()
    assert len(a['hits'])==3 and a['restrictions']['exclusion']
    assert any(h['bbox'] for h in a['hits'])
    assert all(h['acl']=='local-library' and h['id'].startswith(p+':') for h in a['hits'])
    for f in [dict(language='French'),dict(version='bad'),dict(policy='pdf-unknown'),dict(insurer_id='lic')]:
        assert api.post('/api/v5/retrieve',json={**x,**f}).status_code==404
    assert api.post('/api/v5/retrieve',json={**x,'role':'admin'}).status_code==422

def test_private_fusion(client,monkeypatch):
    from agent import generation
    monkeypatch.setattr(generation,'health',lambda:{'models':{}})
    k=upload(client,'Dental treatment is covered after a waiting period of 73 days.', 'Cosmetic dental procedures are excluded.').json()['id']
    t=turn(client,'Is dental treatment covered?',upload=k)
    assert 'RRF' in t['context']['pdf_search']
    d=t['runs'][0]['documents'][0]
    assert 'Cosmetic dental procedures are excluded' in d['response']
    assert app.sql('SELECT 1 FROM pdf_vectors WHERE id=?',(k,))
    client.delete('/api/uploads/'+k,headers={'x-confirm':'remove-pdf'})
    assert not app.sql('SELECT 1 FROM pdf_vectors WHERE id=?',(k,))
