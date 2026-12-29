"""Scoring and independent export. Do not overwrite V2 annotation originals."""
from agent.review import ROOT,PAIRED,records,tasks,ocr, responses
from eval.v5.validate import graph_metrics
from collections import Counter
from corpus import read
from statistics import mean
import json,re,sys,csv

def kappa(pairs):
    if not pairs:return None
    a,b=map(Counter,zip(*pairs))
    n=len(pairs)
    expected=sum(a[k]*b[k] for k in a)/n**2
    actual=sum(x==y for x,y in pairs)/n
    return dict(n=n,agreement=actual,kappa=(actual-expected)/(1-expected) if expected<1 else None)

def edits(a,b):
    # Myers bit-vector Levenshtein distance. Count every character, including digits.
    if not a:return len(b)
    masks={}
    for i,c in enumerate(a):masks[c]=masks.get(c,0)|(1<<i)
    pos,neg,score,top=~0,0,len(a),1<<(len(a)-1)
    for c in b:
        eq=masks.get(c,0)
        x=eq|neg
        y=(((eq&pos)+pos)^pos)|eq
        hp=neg|~(y|pos)
        hn=pos&y
        score+=bool(hp&top)-bool(hn&top)
        hp=(hp<<1)|1
        pos=(hn<<1)|~(x|hp)
        neg=hp&x
    return score

def metrics():
    report={'progress':{},'agreement':{},'ready_for_review':False}
    lead={}
    for q,items in tasks().items():
        lead[q]=records('Lead',q)
        counts={'Lead':len(lead[q]),'total':len(items)}
        if q in PAIRED:
            a,b=records('A',q),records('B',q)
            counts.update(A=len(a),B=len(b))
            if a.keys()==b.keys()==items.keys():
                pairs=[(a[k]['decision'],b[k]['decision']) for k in items]
                grades=[(a[k]['grades'][i],b[k]['grades'][i]) for k in items for i in items[k]['qrels']]
                report['agreement'][q]=dict(binary=kappa(pairs),grades_on_common_candidates=kappa(grades),
                    disagreements=sum(a[k]['grades']!=b[k]['grades'] or a[k]['decision']!=b[k]['decision'] or
                                      set(a[k]['exclusions'])!=set(b[k]['exclusions']) for k in items))
        report['progress'][q]=counts
    def done(q):return lead[q].keys()==tasks()[q].keys() and bool(lead[q])
    if done('graph'):
        report['relations']=graph_metrics({k:v['relations'] for k,v in lead['graph'].items()},read('eval/v2/triples.jsonl'))
    for q in ('mentions','tables','scans'):
        if done(q):report[q+'_approved_share']=mean(v['decision']=='yes' for v in lead[q].values())
    if done('transcription'):
        chars=errors=hits=total=recognized=0
        numbers=lambda s:Counter(re.findall(r'\d+(?:[.,]\d+)*%?',s))
        for k,v in lead['transcription'].items():
            a,b=[' '.join(s.split()) for s in (v['transcript'],ocr(tasks()['transcription'][k]))]
            chars+=len(a);errors+=edits(a,b)
            total+=sum(numbers(a).values());recognized+=sum(numbers(b).values())
            hits+=sum((numbers(a)&numbers(b)).values())
        report['ocr']=dict(cer=errors/chars,numeric_recall=hits/total if total else None,
                           numeric_precision=hits/recognized if recognized else None)
    if done('answers'):
        answers=lead['answers']
        # An abstention cannot earn a positive faithfulness score by making no claims.
        answered=[v for k,v in answers.items() if k.startswith('T13-') and v['capture']['status']=='answer']
        report['answered_regression']=len(answered)
        report['faithfulness']=mean(v['decision']=='yes' for v in answered) if answered else None
        report['complete_supported_share']=mean(v['decision']=='yes' and v['complete'] and v['cited']
                                                and v['capture']['status']=='answer' for v in answers.values())
        report['citation_accuracy_by_answer']=mean(v['cited'] for v in answers.values())
        eligible=[k for k,v in lead['coverage'].items() if v['decision']=='yes' and v['exclusions']]
        report['exclusion_cases']=len(eligible)
        report['all_exclusions_and_complete']=mean(answers[k]['complete'] and answers[k]['capture']['status']=='answer'
                                                    for k in eligible) if eligible else None
        report['exclusion_recall']=mean(answers[k]['exclusions_present'] and answers[k]['capture']['status']=='answer'
                                        for k in eligible) if eligible else None
    report['ready_for_review']=all(all(n==v['total'] for n in v.values()) for v in report['progress'].values())
    return report

def export():
    for role in ('A','B','Lead'):
        with (ROOT/f'{role}-benchmark.csv').open('w',newline='') as out:
            writer=csv.writer(out)
            writer.writerow(['id','answerable_0_1','evidence_ids','exclusion_ids','grades'])
            for k,v in records(role,'benchmark').items():
                writer.writerow([k,int(v['decision']=='yes'),' '.join(i for i,g in v['grades'].items() if g==3),
                                 ' '.join(v['exclusions']),json.dumps(v['grades'])])
    result=metrics()
    (ROOT/'review-report.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
    if '--strict' in sys.argv and (not result['ready_for_review'] or (result.get('faithfulness') or 0)<=.85 or
                                   result.get('exclusion_recall') is None):
        raise SystemExit('Review incomplete or below threshold.')

if __name__=='__main__':export()
