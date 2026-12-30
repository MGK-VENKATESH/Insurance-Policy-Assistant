"""Local integration tests use public research editions and no reviewer database."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import pytest
from fastapi import HTTPException, Response
from pydantic import ValidationError
from retrieval import contract, tiny65
from retrieval.batch65 import MicroBatch
from agent import room65 as room


def test_batch_maps_inputs_and_propagates_errors():
    def together(encoder):
        batch = MicroBatch(encoder, wait=1)
        barrier = Barrier(3)
        def call(q):
            barrier.wait(timeout=3)
            return batch(q)
        with ThreadPoolExecutor(3) as pool:
            return list(pool.map(call,['a','b','c']))
    seen = []
    def encode(values):
        seen.append(len(values))
        return [x.upper() for x in values]
    assert together(encode)==['A','B','C'] and seen==[3]
    with pytest.raises(ValueError,match='Incomplete'):
        together(lambda _: [])


def test_reranker_isolation(monkeypatch):
    from collections import OrderedDict
    p = room.POLICY
    units = contract.checked(p)
    rows = [dict(text=u['text'],ids=[i]) for i,u in list(units.items())[:12]]
    monkeypatch.setattr(contract,'_cache',OrderedDict())
    monkeypatch.setattr(contract.d,'retrieve',lambda *args:rows)
    monkeypatch.setattr(contract.d,'rerank',lambda q,h:h)
    monkeypatch.setattr(tiny65,'rerank',lambda q,h:h[::-1])
    def request(engine,depth=3):
        return contract.retrieve(contract.SearchV6(policy=p,query='medical costs',rerank=True,
                                 reranker=engine,rerank_depth=depth),True)
    default = request('bge')
    fast = request('tiny')
    assert not fast.ranking_cache_hit and fast.restrictions==default.restrictions
    assert fast.hits[0].id==default.hits[2].id
    assert fast.hits[3:]==default.hits[3:]
    assert request('tiny').ranking_cache_hit
    def missing(*args):
        raise FileNotFoundError('test')
    monkeypatch.setattr(tiny65,'rerank',missing)
    with pytest.raises(HTTPException) as exc:
        request('tiny',5)
    assert exc.value.status_code==503
    with pytest.raises(ValidationError):
        request('unlisted')


def test_pilot_clarifies_and_rejects_wrong_inputs(monkeypatch):
    assert room.lookup(room.Request(),Response())['status']=='clarify'
    with pytest.raises(HTTPException) as error:
        room.lookup(room.Request(policy='wrong'),Response())
    assert error.value.status_code==404
    for amount in (0,-1,True,'100000',1.25,10**10):
        with pytest.raises(ValidationError):
            room.Request(sum_insured=amount)
    with pytest.raises(ValueError):
        room.parse([['Wrong headers']], 'room')
    monkeypatch.setattr(room,'DIGEST','wrong hash')
    with pytest.raises(HTTPException) as error:
        room.verified('room')
    assert error.value.status_code==503


def test_table_alignment_and_calculation():
    def call(benefit,amount=None):
        response=Response()
        result=room.lookup(room.Request(policy=room.POLICY,benefit=benefit,sum_insured=amount),response)
        assert response.headers['Cache-Control']=='no-store'
        return result
    pending=call('room')
    assert pending['status']=='clarify' and 'daily_inr' not in pending
    first,second=call('room',100001),call('icu',100001)
    assert first['daily_inr']=='1000.01' and second['daily_inr']=='2000.02'
    assert first['overall_inr']==second['overall_inr']=='25000.25'
    assert first['cell_bbox']==second['cell_bbox'] and first['phrase_bbox']!=second['phrase_bbox']
    assert {s['page'] for s in first['sources']}=={8,9,23,25}
    assert first['sources'][0]['url'].endswith('#page=8')
    assert room.preview('room').body.startswith(b'\x89PNG')
    assert room.preview('room').body!=room.preview('icu').body
