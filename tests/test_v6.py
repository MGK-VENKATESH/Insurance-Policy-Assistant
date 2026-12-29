from fastapi.testclient import TestClient
import pytest
from agent import review
from app import app
from eval.v6_review import kappa,edits
from retrieval.clauses import parts
from retrieval.contract import Search,retrieve
from agent.conversations import Prompt
from agent.routing import route

@pytest.fixture
def desk(tmp_path,monkeypatch):
    monkeypatch.setattr(review,'ROOT',tmp_path/'sandbox')
    review.setup()
    return TestClient(app)

def headers(role):
    return {'x-review':(review.ROOT/(role+'.key')).read_text()}

def test_independent(desk):
    root='/api/v6/review'
    assert desk.get(root).status_code==403
    path=root+'/gold/T13-01'
    def case(r):return desk.get(path,headers=headers(r))
    a=case('A').json()
    assert 'gold' not in a and 'reference' not in a and not a.get('pair')
    data=dict(decision='yes',grades={i:3 for i in a['candidates']})
    assert desk.post(path,headers=headers('A'),json=dict(data,grades={'other':3})).status_code==422
    assert desk.post(path,headers=headers('A'),json=data).status_code==200
    assert desk.post(path,headers=headers('A'),json=data).status_code==409
    assert case('B').json()['saved'] is None
    assert case('Lead').status_code==409
    assert desk.post(path,headers=headers('B'),json=data).status_code==200
    assert len(case('Lead').json()['pair'])==2
    assert desk.get(root+'/answers/T13-01',headers=headers('A')).status_code==404
    assert desk.get('/api/v6/metrics',headers=headers('Lead')).json()['ready_for_review'] is False

def test_ocr_blind(desk):
    key=next(iter(review.tasks()['transcription']))
    url='/api/v6/review/'
    assert desk.get(url+'scans/'+key,headers=headers('Lead')).status_code==409
    assert 'text' not in desk.get(url+'transcription/'+key,headers=headers('Lead')).json()
    assert edits('kitten','sitting')==3
    assert edits('123','123')==0
    assert kappa([(1,1),(2,2),(0,0)])['kappa']==1
    assert kappa([(1,1)])['kappa'] is None

def test_duration_coverage():
    assert len(parts('Grace period and free look period?'))==2
    for r in review.tasks()['gold'].values():
        if r['kind']=='routed':
            result=retrieve(Search(policy=r['policy'],query=r['question'],k=10),True)
            assert set(r['gold'])<={h.id for h in result.hits}
        if r['id']=='T13-13':
            assert route(Prompt(policy=r['policy'],question=r['question']),{},{})['status']=='ready'
