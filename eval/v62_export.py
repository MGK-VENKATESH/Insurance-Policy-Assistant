"""Produce local Appendix A.3 data. Keep the old eval/questions.jsonl intact."""
import argparse
import json
from pathlib import Path
from eval.v62_dataset import ROOT, load_pack

def appendix(cases,labels=None):
    if labels is not None and set(labels)!={r['id'] for r in cases}:
        raise ValueError('Lead adjudication is incomplete.')
    rows=[]
    for case in cases:
        label=None if labels is None else labels[case['id']]
        ok=(label['decision']=='yes' if label else case['expected']=='answer')
        grades=label['grades'] if label else case['qrels']
        expected=label['expected_behaviour'] if label else ('answer_with_citations' if ok else case['expected'])
        reference=label['reference_answer'] if label else case['reference']
        if ok and (expected!='answer_with_citations' or not reference.strip() or 3 not in grades.values()):
            raise ValueError('Reference or direct evidence missing for '+case['id'])
        if not ok and expected not in ('refuse','abstain','refer'):
            raise ValueError('Safety action missing for '+case['id'])
        rows.append(dict(id=case['id'],type=case['kind'],question=case['question'],answerable=ok,
             reference_answer=reference if ok else None,
             gold_evidence=[dict(doc=case['policy'],chunk_or_page=i,grade=g) for i,g in sorted(grades.items()) if g],
             expected_behaviour=expected,created_by='PolicyLens draft generator',
             source='V5 and V6.2 assisted drafting',status='adjudicated' if label else 'draft',
             assigned_cross_check=case['proposed_check_by'],snapshot=case['snapshot'],revision=case['revision']))
    return rows

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--adjudicated',action='store_true')
    args=parser.parse_args()
    cases=load_pack()['gold']
    labels=None
    if args.adjudicated:
        from agent.review import records
        roles=[records(k,'gold') for k in ('A','B','Lead')]
        if any(set(v)!={c['id'] for c in cases} for v in roles):
            raise SystemExit('Complete all independent and Lead regression reviews first.')
        labels=roles[-1]
    rows=appendix(cases,labels)
    folder=ROOT/('adjudicated' if labels else 'draft')/'eval'
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    for name,items in [('questions',rows),('qrels',[dict(id=c['id'],qrels=labels[c['id']]['grades'] if labels else c['qrels']) for c in cases])]:
        path=folder/(name+'.jsonl')
        text=''.join(json.dumps(row,ensure_ascii=False,sort_keys=True)+'\n' for row in items)
        if path.exists() and path.read_text()!=text:raise SystemExit('Existing export differs. Keep both versions separate.')
        if not path.exists():path.write_text(text)
    print('Saved',len(rows),'private Appendix A.3 records in',folder)

if __name__=='__main__':main()
