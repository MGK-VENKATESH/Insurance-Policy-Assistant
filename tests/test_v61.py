"""V6.1 contract tests. Live Ollama and the UI are exercised separately."""
import json,pytest
from fastapi.testclient import TestClient
import app
from agent import comparison,generation,interactive,selection,understand
from agent.conversations import Prompt

client=TestClient(app.app)
senior='2a813063bad02e'
edition='189d691d73a98d'

@pytest.fixture(autouse=True)
def database(tmp_path,monkeypatch):
    monkeypatch.setenv('POLICY_DB',str(tmp_path/'chat.sqlite'))
    for schema in ['log(kind TEXT,payload TEXT)','dialogue(id TEXT PRIMARY KEY,title TEXT,updated TEXT,body TEXT)','reactions(turn TEXT PRIMARY KEY,thread TEXT,reason TEXT,note TEXT)']:
        app.sql('CREATE TABLE '+schema)
    monkeypatch.setattr(generation,'compose',lambda *a:None)

def ask(question,**kw):
    r=client.post('/api/converse',json=dict(question=question,interactive=True,**kw))
    assert r.status_code==200,r.text
    return json.loads(r.text.splitlines()[-1])

def filters(**kw):
    return client.post('/api/filters',json=kw).json()

@pytest.mark.parametrize('alias',['NIA','New India Assurance','The New India Assurance Company Limited'])
def test_provider_alias(alias):
    r=filters(insurer=alias,sector='General',category='Senior Health',policy=senior)
    assert r['count']==1 and r['filters']['insurer']=='nia'
    assert r['filters']['category']=='senior-health'

def test_metadata():
    assert filters()['count']==len(selection.rows())
    assert filters(insurer='nia')['count']>filters(category='senior-health')['count']>0
    assert filters(policy=senior)['count']==1
    assert filters(product=selection.rows()[senior]['product'])['count']==3
    assert filters(category='home',insurer='lic')['count']==0
    assert filters(insurer='nia',category='home')['count']>0
    assert filters(policy='missing')['validation']
    assert not filters(policy=senior,category='health')['count']
    assert filters(policy=senior,category='Home')['validation']['fields']==['category','policy']
    result=ask('Explain this selection',policy=senior,category='home')
    assert result['validation']['count']==0 and 'senior-health' in result['error']

@pytest.mark.parametrize('mode',['automatic','manual','comparison'])
def test_no_search_for_chat(mode,monkeypatch):
    seen=[]
    async def model(x,ctx,cfg,prior):
        seen.append(x.question)
        ctx['message']='test double'
        yield ctx['message']
    monkeypatch.setattr(interactive,'casual',model)
    monkeypatch.setattr(comparison,'search',lambda *a:pytest.fail('Conversation invoked retrieval'))
    monkeypatch.setattr(selection,'validate',lambda *a:pytest.fail('Conversation validated irrelevant filters'))
    thread=''
    for q in ['Hi','Hello, how are you?','Need to know about you','Tell me about yourself','What can you do?','Who created you?','How do you work?','Why did you select this RAG architecture?']:
        t=ask(q,thread=thread,assistant_mode=mode,policy=senior,category='home')['result']
        thread=t['thread']
        assert seen[-1]==q and not t['runs'] and t['context']['route']=='social'
    assert len(seen)==8

def test_free_language(monkeypatch):
    def infer(system,prompt,schema,cfg):
        assert 'intent' in schema['properties']
        return json.dumps({'intent':'education' if 'insurance' in prompt else 'introduction'}),{'model':'test-double'}
    monkeypatch.setattr(generation,'infer',infer)
    assert understand.classify(Prompt(question='wna kno abt ya'),[],{})[0]=='introduction'
    assert understand.classify(Prompt(question='Tell me about insurance'),[],{})[0]=='education'
    monkeypatch.setattr(generation,'infer',lambda *a:('{"intent":"unrelated"}',{}))
    assert ask('Plan a trip to Mars')['result']['context']['route']=='redirect'

def test_recovery(monkeypatch):
    async def down(*args):
        raise ConnectionError()
        yield
    monkeypatch.setattr(interactive,'casual',down)
    t=ask('Hi')['result']
    assert t['status']=='failed' and 'Ollama' in t['context']['message']
    async def up(x,ctx,*args):
        ctx['message']='test double'
        yield ctx['message']
    monkeypatch.setattr(interactive,'casual',up)
    assert ask('Hi',thread=t['thread'])['result']['status']=='answer'

def test_scope_and_followup():
    turn=ask('Explain about this selection',policy=senior,assistant_mode='comparison')['result']
    assert turn['pick']=='method' and turn['scope']==[senior]
    assert ask('Explain this selection',product=selection.rows()[senior]['product'])['result']['status']=='clarify'
    first=ask('How long is the grace period?',policy=edition,assistant_mode='manual',retrieval='bm25',architecture='naive')['result']
    key=first['thread']
    for q in ['Tell me more','Explain this','Can you simplify the answer?','What about its exclusions?']:
        t=ask(q,thread=key,assistant_mode='comparison')['result']
        assert t.get('scope')==[edition],t
    filters(thread=key,policy=senior)
    assert client.get('/api/chats/'+key).json()['filters']['policy']==senior
    filters(thread=key,category='home',policy=senior)
    assert client.get('/api/chats/'+key).json()['filters']['policy']==senior
    filters(thread=key)
    assert client.get('/api/chats/'+key).json()['filters']=={}
    assert ask('Explain this selection',thread=key)['result']['status']=='clarify'

def test_uploaded_coverage_takes_precedence(monkeypatch):
    monkeypatch.setattr(understand,'classify',lambda *args:('technical',{}))
    prompt=Prompt(question='Is veterinary care included?',upload='pdf-'+'a'*64)
    assert understand.route(prompt,{}, {},[])['route']=='pdf'

def test_pending_product_reply(monkeypatch):
    first=ask("What is the waiting period in Star Health?")['result']
    assert first['context']['state']['pending']
    monkeypatch.setattr(generation,'infer',lambda *a:pytest.fail('Product name lost its pending question'))
    reply=ask("Family Health Optima.",thread=first['thread'])['result']
    assert reply['context']['route']!='social' and not reply['runs']

def test_scope_of_assistant():
    for question,intent in [('Which insurance companies do you support?', 'capabilities'),
                            ('Write a Python program to sort an array.', 'unrelated')]:
        assert understand.classify(Prompt(question=question),[],{})[0]==intent
