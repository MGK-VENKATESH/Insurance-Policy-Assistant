"""Reconcile release provenance and aggregate local evidence. Never infer reviewer labels."""
from corpus import read,write,Path,json
import live_corpus as live
from collections import Counter,defaultdict
import statistics,hashlib,os,csv
from agent.assistant import verify
V=Path('eval/v2');R=V/'reports';out=Path('docs/upgrade')
def save(name,obj):(out/name).write_text(json.dumps(obj,indent=2))
def summarize():
    cases={x['id']:x for x in read(V/'questions.jsonl')}
    answers=read(V/'live.jsonl');assert set(cases)=={x['id'] for x in answers}
    audits=read(out/'audit.jsonl');inactive=read(out/'inactive.jsonl')
    rows=list(live.policies.values());groups={}
    for field in ['insurer_id','sector','category','product_sector','kind']:
        groups[field]={}
        for key in sorted({r[field] for r in rows}):
            a=[r for r in rows if r[field]==key]
            groups[field][key]=dict(documents=len(a),wordings=sum(r['kind']=='wording' for r in a),pages=sum(r['pages'] for r in a),units=sum(r['units'] for r in a))
    save('distribution.json',groups)
    with open(out/'active.csv','w') as f:
        w=csv.DictWriter(f,sorted(set().union(*(r.keys() for r in rows))));w.writeheader();w.writerows(rows)
    graphed=defaultdict(list)
    for e in read(V/'triples.jsonl'):graphed[e['policy']].append(e)
    assert set(graphed)==set(live.policies)
    stats=Counter();errors=[]
    # Verify every exported graph quote, index label, and original PDF hash.
    for p,r in live.policies.items():
        assert hashlib.sha256(Path(r['file']).read_bytes()).hexdigest()==r['sha256']
        d=live.load(p);units={u['id']:u for u in d['units']}
        for e in graphed[p]:
            assert e['text']==units[e['id']]['text'] and e['term'] in e['text'].lower()
            stats['graph_mentions']+=1
        for u in units.values():
            assert verify(p,u,d['pages'])
            stats['verified_offsets']+=1;stats.update(u['tags'])
        for pg in d['pages']:
            if pg['scan'] or pg.get('review_tables'):errors.append(dict(policy=p,page=pg['page'],scan=pg['scan'],review_tables=pg.get('review_tables')))
    write(out/'review-pages.jsonl',errors)
    metrics={}
    for meth in ['bm25','dense','hybrid','split']:
        a=[x for x in read(V/'rankings.jsonl') if x['split']=='test' and x['method']==meth]
        metrics[meth]=dict(n=len(a),**{k:statistics.mean(x[k] for x in a) for k in ('ndcg10','mrr10','recall5','complete5')})
    a=[x for x in answers if x['split']=='test' and x['gold']]
    exclusions=[x for x in a if cases[x['id']]['exclusions']]
    metrics['assistant']=dict(answers=len(a),states=Counter(x['status'] for x in a),
      quotes=sum(len(x['quotes']) for x in a),reference_complete=sum(x['complete'] for x in a),
      exclusions_n=len(exclusions),exclusions_in_candidates=sum(set(cases[x['id']]['exclusions'])<=set(x['exclusions']) for x in exclusions),
      exclusion_in_primary=sum(set(cases[x['id']]['exclusions'])<=set(x['quotes']) for x in exclusions))
    metrics['snapshot']=live.snap;metrics['coverage']=stats
    metrics['storage_bytes']=sum(f.stat().st_size for f in live.root.iterdir() if f.suffix in ['.npy','.jsonl','.bm25'])
    metrics['index_seconds']=sum(float(f.read_text()) for f in live.root.glob('*.ready'))
    metrics['questions_by_insurer']=Counter(x['insurer_id'] for x in cases.values())
    metrics['document_coverage']=len(set(x['policy'] for x in cases.values()))
    metrics['subsets']={m:Counter(x['split'] for x in read(V/m)) for m in ['lab.jsonl','questions.jsonl']}
    save('checks.json',metrics)
    assert not {x['sha256'] for x in inactive}&{r['sha256'] for r in rows}
    assert len(audits)==sum(r['status']=='retained' for r in audits)+sum('dependent' in x for x in inactive)
    assert all(x['snapshot']==live.snap for x in cases.values())
    for i in range(1,7):
        b=json.loads(Path(f'notebooks/Lab_{i}.ipynb').read_text())
        assert all(c.get('execution_count') for c in b['cells'] if c['cell_type']=='code')
    print(metrics)
if __name__=='__main__':summarize()
