"""Automatic draft-label metrics. No synthetic human judgments."""
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
import json,re
R=Path('docs/v4')
load=lambda f:list(map(json.loads,(R/f).open()))
rows=[r for r in load('routing.jsonl') if r['split']=='test']
matrix=defaultdict(Counter)
groups=defaultdict(list)
for r in rows:
    matrix[r['intent']][r['actual']]+=1
    groups[r['scenario']].append(r)
def ratio(vals):
    a=list(vals)
    return [sum(a),len(a)]
def scores(k):
    n=matrix[k][k]
    p=n/max(1,sum(x[k] for x in matrix.values()))
    r=n/sum(matrix[k].values())
    return dict(precision=p,recall=r,f1=2*p*r/(p+r) if p+r else 0)
per={k:scores(k) for k in sorted(matrix)}
metrics=json.loads((R/'metrics.json').read_text())
m=metrics['V4']
m.update(confusion=matrix,per_class=per,macro={k:mean(v[k] for v in per.values()) for k in ('precision','recall','f1')})
multi=[g for g in groups.values() if len(g)>1]
m['all_routes_in_thread']=ratio(all(t['route']==t['actual_route'] for t in g) for g in multi)
m['clarification_continuation']=ratio(g[1]['route']==g[1]['actual_route'] and g[1]['intent']==g[1]['actual'] for g in multi if g[0]['clarify'])
for key,prefix,file in [('V3','old_','before.jsonl'),('V4','actual_','after.jsonl')]:
    a=load(file);v=metrics[key]
    v['wrong_insurer']=ratio(set(r[prefix+'insurers'])!={r['insurer']} for r in rows if r['insurer'] and r['retrieval'])
    v['wrong_or_missing_edition']=ratio(r['policy'] not in r['old_policies' if key=='V3' else 'confirmed'] for r in rows if r['policy'] and r['retrieval'])
    docs=[d for i in [6,8,9,10,15] for run in a[i]['runs'] for d in run['documents']]
    # Simple lexical probes, identical order for both releases. Not entailment.
    probes=['pre.existing','pre.existing','additional premium','exclu|not payable','ambulance','expenses|benefit|cover']
    v['topic_citation']=ratio(bool(d['primary'] and re.search(pattern,d['citations'][0]['text'],re.I)) for pattern,d in zip(probes,docs))
    v['numeric_support']=ratio(set(re.findall(r'\d+',re.sub(r'\[\d+\]','',d['response'])))<=set(re.findall(r'\d+',' '.join(u['text'] for u in d['citations']))) for d in docs if d['primary'] and re.search(r'\d',re.sub(r'\[\d+\]','',d['response'])))
    v['optional_reduction_terms']=ratio(bool(re.search(p,docs[2]['response'],re.I)) for p in ['36 months','12 months','optional','additional premium'])
    v['coverage_exclusion_display']=ratio(any('exclusion' in u['tags'] and u['text'] in d['response'] for u in d['citations']) for d in docs[-2:])
    v['unavailable_or_claim_skipped']=ratio(not a[i]['runs'] for i in (11,12,17))
    if key=='V4':
        v['rejected_draft_claims']=[sum(len(d['generation'].get(k,[])) for d in docs) for k in ['rejected','draft']]
        v['generated_words']=sum(len(d['response'].split()) for d in docs if d['answer_type']=='generated')
        from numpy import percentile
        def stats(values):
            vals=list(values)
            return dict(n=len(vals),ms_p50_p95_p99=list(percentile(vals,[50,95,99]))) if vals else {}
        v['stages']={stage:stats(r['stages'][stage] for t in a for r in t['runs'] if stage in r['stages']) for stage in sorted({s for t in a for r in t['runs'] for s in r['stages']})}
        v['preprocessing']={stage:stats(t['context']['timings'][stage] for t in a if stage in t['context']['timings']) for stage in ('classification','context','rewrite','metadata')}
        v['followup_latency']=stats(t['ms'] for t in a if t['context']['is_follow_up'])
(R/'metrics.json').write_text(json.dumps(metrics,indent=2))
print(json.dumps({k:{n:x for n,x in v.items() if isinstance(x,list) or n in ['macro','latency','answer_types','peak_rss_mb','source_integrity']} for k,v in metrics.items()},indent=2))
