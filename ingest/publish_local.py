"""Make a content-addressed snapshot only after verifying all policy and index files."""
from ingest.expand import *
from itertools import combinations
from collections import defaultdict
import csv,shutil
def gram(r):
    pages=json.loads((work/f"{r['id']}.json").read_text())['pages']
    words=re.findall(r'[a-z0-9]+',' '.join(p['text'] for p in pages).lower())
    return set(zip(*(words[k:] for k in range(5))))
def filter_docs(docs):
    excluded=read(work/'excluded.jsonl')
    groups=defaultdict(list)
    for r in docs:
        if r['kind']=='CIS':
            excluded.append(dict(id=r['id'],reason='customer sheet, not a contract',source=r['source']))
            continue
        groups[r['uin'] or r['type']].append(r)
    drop=set();pairs=[]
    for records in groups.values():
        if len(records)<2:continue
        grams={x['id']:gram(x) for x in records}
        for x,y in combinations(records,2):
            a,b=grams[x['id']],grams[y['id']]
            sim=len(a&b)/max(1,len(a|b))
            if sim<.75:continue
            dated=bool(x.get('label')!=y.get('label') and any(re.search(r'\d{2}/\d{2}/\d{4}',r.get('label','')) for r in [x,y]))
            remove=sim>=.95 and not dated and x['id'] not in drop
            pairs.append(dict(left=x['id'],right=y['id'],similarity=round(sim,6),distinct_date_labels=dated,withhold_right=remove))
            if remove:
                drop.add(y['id'])
                excluded.append(dict(id=y['id'],reason='near duplicate of '+x['id'],source=y['source']))
    write(work/'similarity.jsonl',pairs);write(work/'withheld.jsonl',excluded)
    return [r for r in docs if r['kind']!='CIS' and r['id'] not in drop]
def publish(docs):
    import hashlib
    from agent.assistant import verify
    unique=set();all_text=set();counts=Counter();tables=0
    for r in docs:
        p=r['id']
        assert p not in unique;unique.add(p)
        doc=json.loads((work/f'{p}.json').read_text())
        units=doc['units'];v=np.load(work/f'{p}-structure.npy')
        records=read(work/f'{p}-structure.jsonl')
        assert r['sha256']==digest(Path(r['file']).read_bytes())
        assert r['unit_hash']==digest(json.dumps(units,sort_keys=True).encode())
        assert len(records)==r['units']==len(units) and v.shape==(len(units),384)
        assert np.isfinite(v).all() and np.allclose(np.linalg.norm(v,axis=1),1,atol=1e-4)
        last=defaultdict(int);seen=set()
        for h,u in zip(records,units):
            assert h['text']==u['text'] and h['ids']==[u['id']]
            assert verify(p,u,doc['pages']),u['id']
            assert last[u['page']]<=u['offset']<u['end']
            last[u['page']]=u['end']
            assert u['text'].casefold() not in seen
            seen.add(u['text'].casefold())
            tables+=int(u['table_row'] is not None)
        all_text.update(seen)
        counts[r['kind']]+=len(units)
    assert len(set(r['text_hash'] for r in docs))==len(docs)
    name=digest(json.dumps(docs,sort_keys=True).encode())[:12]
    dst=D/name;dst.mkdir(exist_ok=True)
    for r in docs:
        p=r['id']
        for ext in ['.json','-structure.jsonl','-structure.npy']:
            shutil.copyfile(work/(p+ext),dst/(p+ext))
    (D/f'manifest-{name}.json').write_text(json.dumps(docs,indent=2))
    out=Path('docs/corpus-v2');out.mkdir(exist_ok=True)
    with open(out/'profile.csv','w') as f:
        w=csv.DictWriter(f,sorted({k for r in docs for k in r}));w.writeheader();w.writerows(docs)
    for f in ['similarity.jsonl','withheld.jsonl']:shutil.copy(work/f,out/f)
    summary=dict(snapshot=name,documents=len(docs),pages=sum(r['pages'] for r in docs),units=sum(counts.values()),units_by_kind=counts,distinct_texts=len(all_text),table_rows=tables,distinct_wording_uins=len(set(r['uin'] for r in docs if r['kind']=='wording' and r['uin'])),insurers={})
    for org in sorted(set(r['insurer'] for r in docs)):
        group=[r for r in docs if r['insurer']==org]
        summary['insurers'][org]=dict(documents=Counter(x['kind'] for x in group),pages=sum(x['pages'] for x in group),units=sum(x['units'] for x in group))
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
    print(summary,flush=True)
    assert summary['distinct_wording_uins']>=100 and summary['units']>=100000
    (D/'active.next').write_text(name);(D/'active.next').replace(D/'active')
if __name__=='__main__':
    docs=filter_docs(prepare())
    build(docs)
    publish(docs)
