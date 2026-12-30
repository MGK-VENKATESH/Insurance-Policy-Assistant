"""V6 mode contract. Use an isolated database and local release shards."""
import json,pytest
import app
from fastapi.testclient import TestClient
from agent import comparison as c, generation, interactive
from agent.conversations import Prompt
from agent import dialog as d
client=TestClient(app.app)
policy='189d691d73a98d'
question='How long is the grace period for premium payment?'

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setenv('POLICY_DB',str(tmp_path/'modes.sqlite'))
    for row in ['log(kind TEXT,payload TEXT)','dialogue(id TEXT PRIMARY KEY,title TEXT,updated TEXT,body TEXT)','reactions(turn TEXT PRIMARY KEY,thread TEXT,reason TEXT,note TEXT)']:
        app.sql('CREATE TABLE '+row)
    # Contract tests simulate model unavailability. Browser tests use Ollama.
    monkeypatch.setattr(generation,'compose',lambda *args:None)

def ask(q=question,**options):
    response=client.post('/api/converse',json=dict(interactive=True,question=q,**options))
    assert response.status_code==200,response.text[:300]
    return json.loads(response.text.splitlines()[-1])

def test_default_and_followup():
    turn=ask(policy=policy)['result']
    assert turn['input']['assistant_mode']=='automatic'
    assert len(turn['runs'])==1 and turn['context']['recommendation']
    assert turn['status']=='insufficient',turn['error']
    assert turn['runs'][0]['traces'][0]['ground_truth']==c.NA
    follow=ask('What about the free look period?',thread=turn['thread'])['result']
    assert follow['context']['policies']==[policy]
    assert len(client.get('/api/chats/'+turn['thread']).json()['turns'])==2

def test_ambiguity():
    turn=ask('What is the grace period for LIC Jeevan Azad?')['result']
    assert not turn['runs'] and turn['status']=='clarify'

@pytest.mark.parametrize('method',['bm25','dense','hybrid'])
def test_stages(method):
    options=dict(policy=policy,assistant_mode='comparison')
    assert ask(**options)['result']['pick']=='method'
    options['retrieval']=method
    sample=ask(**options)['result']
    assert sample['pick']=='architecture' and sample['preview'][0]['sources']
    r=ask(**options,architecture='naive',confirmed=True)['result']
    a,b=r['runs']
    assert a['method']==method and a['architecture']=='naive'
    assert a['traces'][0]['policy']==b['traces'][0]['policy']==policy
    assert 'agreement' in r['context']
    assert 'No complete' in r['context']['verdict']
    trace=a['traces'][0]['searches'][0]
    assert ('bm25_ms' in trace)==(method!='dense')
    if method!='dense':
        assert (trace['bm25']['k1'],trace['bm25']['b'])==(1.5,0.75)
        assert trace['bm25']['source'] in ('prepared postings','in-memory BM25Okapi')
    assert ('dense_ms' in trace)==(method!='bm25')
    assert ('fusion_ms' in trace)==(method=='hybrid')

@pytest.mark.parametrize('split',['fixed','overlap','sentence','semantic','structure'])
def test_manual(split):
    args=dict(policy=policy,assistant_mode='manual',retrieval='bm25',architecture='naive',top=3,depth=6,size=100,split=split)
    r=ask(**args)['result']
    assert len(r['runs'])==1 and 'recommendation' not in r['context']
    assert r['runs'][0]['status']=='insufficient',r['runs'][0].get('error')
    assert r['runs'][0]['configuration']['top']==3
    args['architecture']='neo'
    assert 'Neo4j' in ask(**args)['error']

def test_metrics():
    m=c.measures(['bad','a','b'],{'a':3,'b':2},2,['a','b'],['b'])
    assert m['recall']==m['precision']==m['reciprocal_rank']==.5
    assert m['average_precision']==.25 and m['candidate_recall']==1
    assert c.measures([],{},3,[],[])==c.NA

def test_selector():
    def recommend(q):
        ctx=dict(resolved=q,policies=[policy])
        return c.plan(Prompt(question=q),ctx,{policy:d.live.load(policy)},app.settings())[0]
    assert recommend('Clause 4.1').retrieval=='bm25'
    assert recommend('How long is the grace period and what is the free look period?').architecture=='modular'
    assert recommend('What happens when I miss a payment?').retrieval!='bm25'
