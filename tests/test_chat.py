"""V3 release checks using local models and separate throwaway dialogue storage."""
import os,json,pytest
os.environ['POLICY_DB']='tests.sqlite'
import app,live_corpus as live
from fastapi.testclient import TestClient
from agent.assistant import verify
from corpus import read
from agent import dialog
client=TestClient(app.app)
@pytest.fixture(autouse=True)
def separate_db(tmp_path,monkeypatch):
    monkeypatch.setenv('POLICY_DB',str(tmp_path/'test.sqlite'))
    for row in ['log(kind TEXT,payload TEXT)','dialogue(id TEXT PRIMARY KEY,title TEXT,updated TEXT,body TEXT)','reactions(turn TEXT PRIMARY KEY,thread TEXT,reason TEXT,note TEXT)']:
        app.sql('CREATE TABLE '+row)
def send(q,**kw):
    r=client.post('/api/converse',json=dict(question=q,**kw));assert r.status_code==200
    events=list(map(json.loads,r.text.splitlines()))
    assert events[0]['progress']=='Understanding question'
    a=events[-1];t=a['result']
    assert t['question']==q
    for run in t['runs']:
        assert run['metrics'] is None
        for d in run['documents']:
            p=d['policy'];doc=live.load(p);us={u['id']:u for u in doc['units']}
            for u in d['citations']:
                assert u['text']==us[u['id']]['text'] and verify(p,us[u['id']],doc['pages'])
            assert all(set(h['ids'])<=us.keys() for h in d['ranking'])
            assert set(d['restrictions']['exclusion'])=={i for i,u in us.items() if 'exclusion' in u['tags']}
            if d['primary']:assert d['citations'][0]['id']==d['primary']
    return t,a['thread']
def test_freeform():
    q='Under Star Health how long must I wait for a pre-existing disease?'
    assert q not in {r['question'] for r in read('eval/v2/questions.jsonl')}
    a,key=send(q);d=a['runs'][0]['documents'][0]
    assert 'optional reduction' in d['response'] and d['support']
    assert a['context']['insurers']==['star']
def test_turns():
    a,key=send('What does my Star Health insurance cover?')
    for q in ['And exclusions?', 'What is the waiting period?']:
        t,_=send(q,thread=key)
        assert t['context']['policies']==a['context']['policies'] and t['context']['references']
    t,_=send('Compare it with a similar HDFC ERGO policy.',thread=key)
    assert set(t['context']['insurers'])=={'star','ergo'}
    t,_=send('What happens if I miss a LIC premium payment?',thread=key)
    assert set(t['context']['insurers'])=={'lic'}
def test_unavailable():
    for q in ['Does SBI Life cover this?', 'Star Health Family Health Optima waiting period?', 'Does Acme Insurance pay for ambulance?', 'Which benefits are in my policy?']:
        t,_=send(q);assert not t['runs'] and t['status']=='clarify'
    assert send('Will my claim be approved?')[0]['status']=='refuse'
def test_ambiguous():
    t,_=send('How long is the PED waiting period?')
    assert t['context']['clarification'] and len(t['runs'][0]['documents'])==2
def test_product_and_typo():
    t,_=send('Does HDFC Ergo Optima Secure pay ambulanec charges?')
    assert len(t['context']['policies'])==1 and t['status']=='answer'
    assert 'Optima Secure' in live.policies[t['context']['policies'][0]]['name']
def test_storage():
    q='How is an accident defined by Star Health?'
    t,key=send(q);url='/api/chats/'+key
    assert client.post(url+'/rename',json={'title':'Reading notes'}).json()['title']=='Reading notes'
    assert TestClient(app.app).get(url).json()['turns'][0]['question']==q
    assert client.post(url+'/feedback/'+t['id'],json={'reason':'Missing exclusion'}).status_code==200
    assert client.get('/api/activity').json()['feedback']=={'Missing exclusion':1}
    assert client.delete(url).status_code==409
    assert client.delete(url,headers={'x-confirm':'delete'}).status_code==200
    assert client.get(url).status_code==404 and not client.get('/api/activity').json()['feedback']
def test_lab():
    p=json.load(open('eval/v2/subset.json'))['documents'][-1]
    t,_=send('Do hospitalisation expenses include treatment at home?',methods=['naive','bm25','dense','hybrid','bge','graph'],policy=p,top=4)
    assert len(t['runs'])==6 and not client.get('/api/chats').json()
    for a in t['runs']:
        assert a['status']!='failed' and len(a['documents'][0]['ranking'])==4 and a['ms']>0
def test_invalid_inputs_and_errors(monkeypatch):
    for body in [dict(question='  '),dict(question='test',top=0),dict(question='test',policy='invalid')]:
        assert client.post('/api/converse',json=body).status_code==422
    monkeypatch.setattr(dialog,'retrieve',lambda *args:1/0)
    assert send('What does Star Health cover?')[0]['status']=='failed'
def test_missing_evidence():
    assert send('Does Star Health cover unicorn racing?')[0]['status']=='insufficient'

