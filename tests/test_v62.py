"""Exercise only the versioned pack and temporary review stores."""
import json
from collections import Counter

import pytest
from agent import review
from agent.duration import calculate
from eval.v6_review import ocr_report
from eval.v62_dataset import ROOT, freeze,load_pack
from eval.v62_rank import select
from retrieval.lexical import lexical_tokens
import live_corpus as live

def test_dataset_reproducible(tmp_path):
    freeze(tmp_path)
    assert (tmp_path/'pack.json').read_bytes()==(ROOT/'pack.json').read_bytes()
    pack=load_pack(tmp_path)
    assert len(set(r['question'] for r in pack['benchmark']))==120
    assert Counter(r['proposed_check_by'] for r in pack['gold'])=={'agentic':15,'retrieval':15}
    assert not {r['policy'] for r in pack['benchmark']}&{r['policy'] for r in pack['gold']}
    (tmp_path/'gold.jsonl').write_text('[]')
    with pytest.raises(ValueError):load_pack(tmp_path)
    with pytest.raises(ValueError):freeze(tmp_path)

def test_review_safety(tmp_path,monkeypatch):
    monkeypatch.setattr(review,'ROOT',tmp_path)
    review.setup()
    for split in ('gold','benchmark'):
        with pytest.raises(SystemExit,match='Pending'):select(load_pack(),split)
    d=review.item('A','gold','T13-13')
    assert d['page_grades'] and 'reference' not in d
    (tmp_path/'review-pack.json').write_text('{}')
    with pytest.raises(RuntimeError):review.db()

def test_ocr_includes_numeric_order():
    m=ocr_report([('one','Fee 1 3 2','Fee 1 2 3'),('two','100%','100%')])
    assert m['numeric_precision']==m['numeric_recall']==1.
    assert m['numeric_accuracy']==.5 and m['cer']>0
    assert ocr_report([('a','policy','policy')])['numeric_accuracy'] is None

def test_domain_terms():
    terms=lexical_tokens('UIN LIC‑512N348V02, Section 4.2.1 बीमा। पॉलिसी బీమా')
    assert {'lic512n348v02','4.2.1','बीमा','पॉलिसी','బీమా'}<=set(terms)

@pytest.mark.parametrize('case',load_pack()['gold'][18:24],ids=lambda r:r['id'])
def test_arithmetic_cases(case):
    units=live.load(case['policy'])['units']
    result=calculate(case['question'],units)
    assert result['answered'] and result['ids']==case['gold']
    assert str(result['calculation']['remaining']) in case['reference'].split('=')[1]
    assert not calculate(case['question'],[])['answered']
    assert calculate(case['question']+' Is my claim payable?',units) is None

def test_grade_pools_do_not_mix_units():
    from fastapi import HTTPException
    task=review.item('A','gold','T13-13')
    uid=live.load(task['policy'])['units'][0]['id']
    labels=review.Label(decision='yes',grades={task['candidates'][0]:3,uid:2})
    with pytest.raises(HTTPException):review.validate('gold',task,labels)

def test_two_part_capture():
    from eval.v6_capture import capture_case
    for r in load_pack()['gold'][18:24]:
        a=capture_case(r,{'mode':'hybrid'})
        assert a['kind']=='calculation' and a['status']=='answer' and a['ids']==r['gold']
def test_a3_reference_and_safety_enforced():
    from fastapi import HTTPException
    from eval.v62_export import appendix
    r=load_pack()['gold'][0]
    question=review.item('A','gold',r['id'])
    question['pair']=[{},{}]  # No live submission. Emulate a Lead form in memory.
    x=review.Label(decision='yes',grades=r['qrels'])
    with pytest.raises(HTTPException):review.validate('gold',question,x)
    x.reference_answer='Synthetic reference used for schema validation only'
    x.expected_behaviour='answer_with_citations'
    review.validate('gold',question,x)
    row=appendix([r],{r['id']:x.model_dump()})[0]
    assert row['reference_answer']==x.reference_answer and row['status']=='adjudicated'
    with pytest.raises(ValueError):appendix([r],{})
    negative=load_pack()['gold'][-1]
    row=appendix([negative])[0]
    assert not row['answerable'] and row['reference_answer'] is None
    assert row['expected_behaviour']=='abstain' and row['status']=='draft'
