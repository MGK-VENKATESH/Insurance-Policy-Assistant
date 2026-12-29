"""Exercise the review workflow against a disposable database only."""
import pytest
from fastapi.testclient import TestClient
from agent import review
from app import app
from ops import v63

@pytest.fixture()
def desk(monkeypatch,tmp_path):
    monkeypatch.setattr(review,'ROOT',tmp_path/'private')
    review.setup()
    with TestClient(app) as client:
        yield client

def headers(role='A',revision=0):
    return {'x-review':(review.ROOT/(role+'.key')).read_text(),'x-draft-revision':str(revision)}

case='/api/v6/review/gold/T13-01'
draft='/api/v6/drafts/gold/T13-01'

def test_frozen_questions_and_pages(desk):
    v63.audit()
    for key in review.tasks()['gold']:
        data=desk.get('/api/v6/review/gold/'+key,headers=headers()).json()
        assert not {'expected','gold','reference','pair','kind','qrels'} & data.keys()
        assert data['draft'] is None and data['saved'] is None
        rows=desk.get('/api/policies/'+data['policy']+'/clauses').json()
        assert all(i in {r['id'] for r in rows} or data['page_grades'] and
                   1<=int(i.split(':')[-1])<=data['pages'] for i in data['candidates'])

def test_private_draft_and_stale_tabs(desk):
    first=desk.get(case,headers=headers()).json()['candidates'][0]
    body=dict(revision=0,grades={first:None},notes='UNFINISHED')
    assert desk.put(draft,json=body).status_code==403
    assert desk.put(draft,json=body,headers=headers()).json()=={'revision':1}
    assert desk.put(draft,json=body,headers=headers()).status_code==409
    assert desk.get(case,headers=headers()).json()['draft']['grades']=={first:None}
    assert desk.get(case,headers=headers('B')).json()['draft'] is None
    assert desk.get(case,headers=headers('Lead')).status_code==409
    assert 'UNFINISHED' not in desk.get('/api/v6/export',headers=headers()).text
    assert not review.records('A','gold')
    assert desk.get('/api/v6/review',headers=headers('B')).json()['queues']['gold']['drafts']==[]
    for update in [dict(reference_answer='x'),dict(grades={'wrong':3}),dict(grades={first:4})]:
        assert desk.put(draft,json={**body,'revision':1,**update},headers=headers()).status_code==422

def test_seal_clears_only_current_draft(desk):
    data=desk.get(case,headers=headers()).json()
    body=dict(decision='no',grades={i:0 for i in data['candidates']},notes='TEST ONLY')
    for role in ('A','B'):
        assert desk.put(draft,json=dict(revision=0,**body),headers=headers(role)).status_code==200
    assert desk.post(case,json=body,headers=headers()).status_code==409
    assert desk.post(case,json=body,headers=headers('A',1)).status_code==200
    assert desk.put(draft,json={'revision':0},headers=headers()).status_code==409
    assert desk.post(case,json=body,headers=headers()).status_code==409
    assert review.read_draft('A','T13-01') is None and review.read_draft('B','T13-01')
    assert desk.get('/api/v6/review',headers=headers('Lead')).json()['queues']['gold']['ready']==[]
    assert desk.post(case,json=body,headers=headers('B',1)).status_code==200
    assert desk.get('/api/v6/review',headers=headers('Lead')).json()['queues']['gold']['ready']==['T13-01']
    assert desk.post(case,json=body,headers=headers('Lead')).status_code==422
    body['expected_behaviour']='abstain'
    assert desk.post(case,json=body,headers=headers('Lead')).status_code==200
    v63.backup()
    assert len(list((review.ROOT/'backups').glob('*/review.sqlite')))==1
    assert not list((review.ROOT/'backups').glob('*/*.key'))
    v63.status()

def test_page_grades_and_notes(desk):
    key='T13-13'
    url='/api/v6/drafts/gold/'+key
    task=review.item('A','gold',key)
    ident=task['policy']
    cid=review.live.load(ident)['units'][0]['id']
    assert desk.put(url,json=dict(revision=0,grades={cid:1}),headers=headers()).status_code==422
    assert desk.put(url,json=dict(revision=0,grades={ident+':page:1':0}),headers=headers()).status_code==200
    assert desk.put(url,json=dict(revision=1,notes='x'*4001),headers=headers()).status_code==422
