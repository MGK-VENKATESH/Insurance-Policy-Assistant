"""Unit tests use synthetic editions. No human decisions or model files."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock
from types import SimpleNamespace

import numpy as np
import pytest
from pydantic import ValidationError

from eval.v64_load import fingerprints, metrics
from eval.v64_validation import weighted
from retrieval import contract, postings
from retrieval.fusion import fuse
from retrieval.lexical import lexical_tokens


def test_persisted_scores_and_invalidations(tmp_path):
    chunks = [dict(text=text) for text in (
        'Clause 4.1 AB-123/01 42 42', 'Clause 4.2 refund', 'Claim अवधि 42',
        'Clause 4.3 refund refund', 'Clause 4.3 42')]
    reference = postings.reference(chunks)
    target = tmp_path / 'terms.bm25'
    assert postings.load(target, b'source', len(chunks)) is None
    postings.save(target,b'source',postings.compile_index(reference))
    bm = postings.load(target,b'source',len(chunks))
    for query in ['42 42 4.1', 'AB-123/01', 'AB12301', 'अवधि', 'Clause refund', 'unknown', '']:
        terms = lexical_tokens(query)
        np.testing.assert_array_equal(bm.get_scores(terms),reference.get_scores(terms))
    assert postings.load(target,b'changed',len(chunks)) is None
    target.write_bytes(target.read_bytes()[:-7])
    assert postings.load(target,b'source',len(chunks)) is None


def test_fusion_weight_order():
    lists = [[3,1,2], [2,1,3]]
    assert weighted(lists,20,3,.5)==fuse(lists,20)[0]
    assert weighted(lists,20,1,.25)==[2,3]
    assert weighted(lists,20,1,.75)==[3,2]


@pytest.fixture
def search(monkeypatch):
    units = {}
    for j in range(20):
        uid = f'demo64:1:{j}'
        text = 'excluded for five months' if j%3==0 else 'renewal provision'
        units[uid] = dict(id=uid, text=text, page=1, tags=['condition','limit'] if j%2 else ['exclusion'])
    monkeypatch.setitem(contract.d.P,'demo64',dict(insurer_id='demo',uin=None))
    monkeypatch.setattr(contract,'checked',lambda _:units)
    monkeypatch.setattr(contract,'_cache',contract.OrderedDict())
    calls = []

    def fetch(p,q,method,mode,depth):
        calls.append(q)
        return [dict(ids=[key],text=units[key]['text'],score=1.) for key in list(units)[:depth]]

    monkeypatch.setattr(contract.d,'retrieve',fetch)
    monkeypatch.setattr(contract.d,'rerank',lambda q,hits:list(reversed(hits)))
    contract.restriction_index.cache_clear()
    yield SimpleNamespace(params=dict(policy='demo64',query='Explain the renewal provision',k=12),
                          units=units,calls=calls)
    contract.restriction_index.cache_clear()


def test_budget_preserves_tail_and_separates_cache(search):
    ids = list(search.units)
    for depth in [3,5,10]:
        query = contract.SearchV6(**search.params,rerank=True,rerank_depth=depth)
        answer = contract.retrieve(query,True)
        assert not answer.ranking_cache_hit
        assert [h.id for h in answer.hits] == ids[:depth][::-1]+ids[depth:12]
        assert contract.retrieve(query,True).ranking_cache_hit
    for invalid in (0,1,11):
        with pytest.raises(ValidationError):
            contract.SearchV6(**search.params,rerank=True,rerank_depth=invalid)
    assert len(search.calls)==3
    assert contract.retrieve(contract.Search(**search.params,rerank=True),True).ranking_cache_hit


def test_restrictions_have_full_stable_order(search):
    for words in [set(),{'renewal'},{'excluded','months'}]:
        assert contract.ordered_restrictions('demo64',words)==contract.d.restrictions(search.units,words)


def test_concurrent_misses_and_generation_lock(search,monkeypatch):
    entered, release = Event(), Event()
    fetch = contract.d.retrieve

    def wait(*args):
        entered.set()
        assert release.wait(4)
        return fetch(*args)

    monkeypatch.setattr(contract.d,'retrieve',wait)
    query = contract.SearchV6(**search.params)
    lock = Lock()
    with ThreadPoolExecutor(max_workers=3) as pool:
        with lock:
            jobs = [pool.submit(contract.retrieve,query,True,lock=lock) for _ in range(3)]
            try:
                assert entered.wait(2)
            finally:
                release.set()
            answers = [job.result(timeout=2) for job in jobs]
    assert sum(r.ranking_cache_hit for r in answers)==2
    assert len(search.calls)==1
    assert not contract._inflight


def test_missing_or_duplicate_measurements_rejected():
    sample = dict(ms=7,hybrid=2,queue=1,rerank=0,restrictions=2,id='case',output='digest')
    run = dict(samples=[sample,sample],metrics=dict(requests=2,seconds=1,failures=0))
    assert metrics(run)['p99_ms']==7
    with pytest.raises(ValueError):
        fingerprints(run)
    run['metrics']['failures']=1
    with pytest.raises(ValueError):
        metrics(run)
