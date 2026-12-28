"""Build version two without modifying the frozen lab corpus or its evidence IDs."""
from corpus import D,read,write
from ingest.units import segment
from ingest.parse import digest,norm
from pathlib import Path
import json,re,time,os
from collections import Counter
import numpy as np
old='1f9dc4dfc5e0'
work=D/'expanded'
def candidates():
    for r in json.loads((D/f'manifest-{old}.json').read_text()):
        yield r,json.loads((D/'processed'/f"{r['id']}.json").read_text())['pages']
    for r in read('data/lic/verified.jsonl'):
        pages=json.loads((D/'lic/pages'/f"{r['id']}.json").read_text())
        kind='rider' if 'rider' in r['name'].lower() else 'CIS' if re.match('CIS|Customer',r['label'],re.I) else 'wording'
        category='health' if re.search('health|cancer|arogya|critical illness',r['name'],re.I) else 'group' if 'group' in r['name'].lower() else 'pension' if re.search('pension|annuity|shanti|akshay',r['name'],re.I) else 'life'
        r.update(kind=kind,insurer='Life Insurance Corporation of India',type=category,version=r['uin'][-3:],effective_date=None,historical='withdrawn-plans' in r['catalogue'],license='LIC conditional reproduction (docs/DATA.md)',language='English detected' if r['chars'] else None,uin_basis='PDF and catalogue' if r['uin'] in r['found'] else 'catalogue only')
        yield r,pages
    if (D/'archive.jsonl').exists():
        for r in read(D/'archive.jsonl'):yield r,json.loads((D/'archive'/f"{r['id']}.pages").read_text())
def prepare():
    work.mkdir(exist_ok=True)
    docs=[];reject=[];seen=set()
    for r,pages in candidates():
        p=r['id'];reason=None
        if r['kind']=='CIS':reason='customer sheet, not a contract'
        elif not r.get('chars',1) or not r.get('units',1):reason='scan or no usable text'
        elif r.get('chars',10000)<6000 and r['kind']=='wording':reason='short or incomplete wording'
        elif r['text_hash'] in seen:reason='duplicate text'
        elif r.get('found') and r['uin'] not in r['found'] and any(x.startswith(r['uin'][:-3]) for x in r['found']):reason='version mismatch'
        elif r['kind']=='wording' and len(r.get('flags',list(range(5))))<4:reason='insufficient contract markers'
        if reason:
            reject.append(dict(source=r['source'],reason=reason,id=p));continue
        assert digest(Path(r['file']).read_bytes())==r['sha256']
        seen.add(r['text_hash'])
        units=segment(p,pages)
        if not units:reject.append(dict(source=r['source'],reason='empty',id=p));continue
        r.update(units=len(units),status='parsed',unit_hash=digest(json.dumps(units,sort_keys=True).encode()))
        docs.append(r)
        (work/f'{p}.json').write_text(json.dumps(dict(pages=pages,units=units),ensure_ascii=False))
    write(work/'excluded.jsonl',reject);write(work/'draft.jsonl',docs)
    for k in ['wording','rider','CIS']:
        rows=[r for r in docs if r['kind']==k]
        print(k,len(rows),sum(r['units'] for r in rows),flush=True)
    return docs
def build(docs):
    from retrieval.index import embed
    cache={}
    for r in sorted(docs,key=lambda r:r['kind']=='CIS'):
        p=r['id'];start=time.perf_counter()
        units=json.loads((work/f'{p}.json').read_text())['units']
        chunks=[dict(ids=[u['id']],text=u['text']) for u in units]
        vectors=work/f'{p}-structure.npy';records=work/f'{p}-structure.jsonl'
        if vectors.exists() and records.exists() and read(records)==chunks:
            v=np.load(vectors)
            for c,x in zip(chunks,v):cache[c['text']]=x
            continue
        # Identical contractual language in separate policies shares computation only.
        missing=sorted({c['text'] for c in chunks if c['text'] not in cache},key=lambda x:(len(x),x))
        if missing:cache.update(zip(missing,embed(missing)))
        v=np.stack([cache[c['text']] for c in chunks])
        assert v.shape==(len(chunks),384) and np.isfinite(v).all()
        write(records,chunks)
        tmp=work/'building.npy';np.save(tmp,v);tmp.replace(vectors)
        print(p,r['kind'],len(v),len(missing),round(time.perf_counter()-start,2),flush=True)
if __name__=='__main__':build(prepare())
