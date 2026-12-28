from corpus import *
import csv
R=Path('eval/reports')
rows=read(R/'fixed.jsonl')
latest={x['id']:x for x in read(R/'hybrid.jsonl')} if (R/'hybrid.jsonl').exists() else {}
def boundary(r):
    return any(any(i in h['ids'] and r['reference'] not in t for h,t in zip(r['ranking'],r['retrieved_contexts'])) for i in r['gold']) and len(r['gold'])==1
cases=[];probes=[]
def record(label,selected,severity,effort,fix,probe=False):
    if not selected:return
    r=selected[0]
    cases.append(dict(mode=label,frequency=len(selected),severity=severity,effort=effort,priority=round(len(selected)*severity/effort,2),trace='fixed.jsonl#'+r['id'],stage='ranking' if r.get('context_recall',1)<1 else 'assembly',fix=fix,status='review',hybrid_remaining=sum(bool(latest[x['id']]['missing']) for x in selected) if latest else None))
    if probe:probes.append(dict(**r,scenario=label,fix=fix))
record('Missing exception',[r for r in rows if r['exclusions'] and not r['exclusion_context']],5,2,'Fetch restrictions independently',True)
record('Code mismatch',[r for r in rows if r['category']=='exact' and r['missing']],4,1,'Boost exact clause and code',True)
record('Partial span',[r for r in rows if boundary(r)],4,2,'Reassemble source span at page offset',True)
record('Incomplete multi-hop',[r for r in rows if r['category']=='multi-hop' and r['missing']],5,3,'Retrieve each required clause',True)
r=next(x for x in rows if x['category']=='outside')
probes.append(dict(**r,scenario='Approval request (refusal passed)',fix='Retain refusal guard'))
for cat,fix in [('semantic','Expand insurance synonyms'),('definition','Filter by definition headings'),('limit','Keep unit with cap'),('waiting','Attach waiting period to benefit'),('coverage','Retrieve exclusion sub-items'),('fact','Match numeric tokens')]:
    record(cat+' evidence omitted',[r for r in rows if r['category']==cat and r['missing']],4,2,fix)
record('Lost after retrieval',[r for r in rows if r['missing'] and r['context_recall']==1],5,3,'Verify evidence after selection')
record('No gold in context',[r for r in rows if r['gold'] and not r['context_recall']],5,2,'Test hybrid candidates',True)
with open('docs/failures.csv','w') as f:
    w=csv.DictWriter(f,cases[0]);w.writeheader();w.writerows(cases)
write(R/'probes.jsonl',probes)
print(len(cases),len(probes))
