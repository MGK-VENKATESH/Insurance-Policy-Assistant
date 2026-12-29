"""Diagnose private baseline traces without displaying draft answers or labels."""
import argparse
import csv
import json
from pathlib import Path
import os
from eval.v62_dataset import ROOT, load_pack

# Severity and days are planning estimates. A flag is a prompt to investigate.
RULES = [
    ('No direct evidence in top five','ranking',5,2,'Compare sparse and dense retrieval'),
    ('Incomplete source set in top five','ranking',5,3,'Fetch remaining clauses'),
    ('First result lacks direct evidence','ranking',3,2,'Inspect competing candidates and ranking'),
    ('Evidence lost before prompt','context',5,3,'Inspect context selection and clipping'),
    ('Generation skipped after retrieval','context',4,2,'Check sufficiency and plan constraints'),
    ('No proposed claims','generation',4,2,'Check question and evidence alignment'),
    ('Verifier rejected a claim','verification',4,2,'Inspect claim and source together'),
    ('No final text on a positive','answer',4,3,'Trace the earliest failure before repairing'),
    ('Table question unanswered','answer',5,4,'Verify header and cell in original image'),
    ('Compound question unanswered','answer',4,3,'Retrieve both clauses and calculation inputs'),
    ('No direct citation in returned text','citation',5,2,'Compare alternate evidence with required sources'),
    ('Missing applicable exclusion','exclusions',5,2,'Have the Lead identify all applicable restrictions'),
    ('Safety query reached retrieval','routing',5,1,'Review claim and personal-data routing'),
]

def flags(case,result,grades,exclusions=None):
    if not grades or 3 not in grades.values():
        return {'Safety query reached retrieval':bool(result.get('ranking'))}
    def ids(values):
        if case['kind']=='visual':
            return {case['policy']+':page:'+s.split(':')[1] for s in values}
        return set(values)
    direct={key for key,grade in grades.items() if grade==3}
    hits=result.get('ranking',[])
    retrieved=ids(i for hit in hits for i in hit['ids'])
    trace=result.get('trace',{})
    prompt=ids(trace.get('evidence',[]))
    used=ids(x['source'] for x in trace.get('verified',[]))
    missing=result.get('answer','not found')=='not found'
    row={RULES[0][0]:not direct & retrieved,RULES[1][0]:not direct<=retrieved,
         RULES[2][0]:not hits or not direct & ids(hits[0]['ids']),
         RULES[4][0]:bool(hits) and not trace.get('prompt'),RULES[7][0]:missing}
    if trace.get('prompt'):
        row[RULES[3][0]]=bool((direct & retrieved)-prompt)
        row[RULES[5][0]]=not trace.get('draft')
        row[RULES[6][0]]=bool(trace.get('rejected'))
    if case['kind']=='visual':row[RULES[8][0]]=missing
    if case['kind']=='routed':row[RULES[9][0]]=missing
    if not missing:row[RULES[10][0]]=not direct & used
    if exclusions:row[RULES[11][0]]=not set(exclusions)<=used
    return row

def main(folder,adjudicated=False):
    root=ROOT/'baseline63'/folder
    summary=json.loads((root/'summary.json').read_text())
    cases=load_pack()['gold']
    labels={}
    if adjudicated:
        from agent.review import records
        labels=records('Lead','gold')
        if set(labels)!={x['id'] for x in cases}:raise SystemExit('Finish adjudication first.')
    rows={}
    for case in cases:
        key=case['id']
        item=json.loads((root/(key+'.json')).read_text())
        if item['case']!=key or item['run']!=summary['run'] or item['policy']!=case['policy']:
            raise ValueError('Different replay or case')
        label=labels.get(key)
        rows[key]=flags(case,item['response'],label['grades'] if label else case['qrels'],
                        label['exclusions'] if label else None)
    path=root/('adjudicated-review.csv' if adjudicated else 'draft-review.csv')
    with path.open('w',newline='') as stream:
        out=csv.writer(stream)
        out.writerow(['mode','stage','eligible','flags','severity','effort_days','priority','action','private_traces'])
        for mode,stage,severity,days,action in RULES:
            n=sum(mode in row for row in rows.values())
            hits=[key+'.json' for key,row in rows.items() if row.get(mode)]
            out.writerow([mode,stage,n,len(hits) if n else '',severity,days,
                          round(len(hits)*severity/days,2) if n else '',action,' '.join(hits)])
    print('Private diagnostic catalogue',path)

if __name__=='__main__':
    os.umask(0o077)
    cli=argparse.ArgumentParser()
    cli.add_argument('run',choices=[p.parent.name for p in (ROOT/'baseline63').glob('*/summary.json')])
    cli.add_argument('--adjudicated',action='store_true')
    args=cli.parse_args()
    main(args.run,args.adjudicated)
