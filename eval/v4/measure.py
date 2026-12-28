"""Measure routing on authored splits, separately exercise real generation on paired requests."""
import os,json,statistics,time,sys,psutil
os.environ['POLICY_DB']='v4-eval.sqlite'
from corpus import read,write,Path
import app
from agent import routing,dialog
from agent.conversations import Prompt
from fastapi.testclient import TestClient
from collections import Counter
import numpy as np
R=Path('docs/v4')
def pct(rows):return dict(n=len(rows),p50=round(float(np.median(rows)),2),p95=round(float(np.percentile(rows,95)),2),p99=round(float(np.percentile(rows,99)),2)) if rows else {}
def rate(a):return dict(n=len(a),passed=sum(map(bool,a)),rate=round(sum(map(bool,a))/len(a),4) if a else None)
def score():
    # Freeze at the routing boundary so costly inference cannot alter context labels.
    rows=[];prev={}
    import importlib.util
    spec=importlib.util.spec_from_file_location('v3','data/history/before-v4/agent/dialog.py')
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    for r in read('eval/v4/cases.jsonl'):
        if r['step']==0:prev={};last={}
        q=Prompt(question=r['question']);cur=routing.route(q,prev,{})
        baseline=old.resolve(q,last)
        original=baseline['status']=='ready'
        rows.append(dict(**r,actual=cur['primary_intent'],actual_route=cur['route'],actual_retrieve=cur['requires_retrieval'],confirmed=cur['state']['confirmed'],prior=prev.get('state',{}).get('confirmed',[]),actual_insurers=cur.get('insurers',[]),old_insurers=baseline.get('insurers',[]),old_retrieve=original,old_policies=baseline.get('policies',[]),old_intent=baseline['intent'],ms=cur['timings']['routing_total']))
        last=baseline;prev=cur
    write(R/'routing.jsonl',rows)
    test=[r for r in rows if r['split']=='test']
    results={}
    for name,prefix in [('V3','old_'),('V4','actual_')]:
        results[name]=dict(retrieval_decision=rate([r[prefix+'retrieve']==r['retrieval'] for r in test]),unnecessary_retrieval=rate([r[prefix+'retrieve'] for r in test if not r['retrieval']]),context_contamination=rate([bool(r['old_policies' if name=='V3' else 'confirmed']) for r in test if not r['retrieval'] and not r['step']]),
            follow_up=rate([set(r[prefix+'insurers'])=={r['insurer']} for r in test if r['step']==2 and r['insurer']]),switch=rate([set(r[prefix+'insurers'])=={'lic'} for r in test if r['step']==3]))
    results['V4'].update(intent=rate([r['actual']==r['intent'] for r in test]),route=rate([r['actual_route']==r['route'] for r in test]),routing_ms=pct([r['ms'] for r in test]),by_intent={k:rate([r['intent']==r['actual'] for r in test if r['intent']==k]) for k in sorted({r['intent'] for r in test})})
    return results
def paired():
    client=TestClient(app.app);before=read(R/'before.jsonl')
    after=[];key=''
    f=open(R/'after.jsonl','w')
    for i,old in enumerate(before):
        res=client.post('/api/converse',json=dict(question=old['question'],thread=key if i in (1,7,9,17) else ''))
        z=json.loads(res.text.splitlines()[-1]);key=z['thread'];turn=z['result']
        print(i,turn['status'],turn['ms'],[d['answer_type'] for r in turn['runs'] for d in r['documents']],flush=True)
        print(json.dumps(turn),file=f,flush=True);after.append(turn)
    f.close()
    return after
def metrics():
    report=score()
    for k,file in [('V3','before'),('V4','after')]:
        a=read(R/(file+'.jsonl'));docs=[d for t in a for r in t['runs'] for d in r['documents']]
        ids=[u for d in docs for u in d['citations']]
        checks=[]
        for u in ids:
            doc=dialog.live.load(u['policy']);src=next(v for v in doc['units'] if v['id']==u['id'])
            checks.append(u['text']==src['text'] and dialog.verify(u['policy'],src,doc['pages']))
        report[k].update(latency=pct([x['ms'] for x in a]),requests=len(a),source_integrity=rate(checks),retrieved=sum(bool(t['runs']) for t in a),states=Counter(t['status'] for t in a))
        if k=='V4':
            report[k].update(answer_types=Counter(d['answer_type'] for d in docs),by_route={key:pct([x['ms'] for x in a if x['context']['route']==key]) for key in set(t['context']['route'] for t in a)},peak_rss_mb=max(t['resources']['rss_mb'] for t in a),cpu_seconds=sum(t['resources']['cpu_seconds'] for t in a),model_ms=pct([d['generation']['ms'] for d in docs if 'ms' in d['generation']]),generated_claims=sum(len(d['generation'].get('verified',[])) for d in docs if d['answer_type']=='generated'))
    (R/'metrics.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':
    if 'rescore' not in sys.argv:paired()
    metrics()

