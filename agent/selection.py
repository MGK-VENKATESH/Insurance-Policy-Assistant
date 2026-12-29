"""The edition/document ID is authoritative, even where two PDFs share a UIN."""
import re,unicodedata
from functools import lru_cache
from agent import dialog as d

FIELDS=('insurer','sector','category','product','policy')
def norm(v):
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',v).casefold().replace('_',' ')))

def product(r):
    # Strip only dated publication suffixes, retaining coverage variant names.
    name=re.sub(r'^policy clauses?\s+','',r.get('product_name') or r['name'],flags=re.I)
    name=re.sub(r'\s+\(?w\.?e\.?f\.?\s+\d.*$','',name,flags=re.I)
    return ':'.join([r['insurer_id'],r['sector'],r['category'],r['kind'],norm(name)]),name

@lru_cache(maxsize=1)
def catalog(snapshot):
    result={}
    for p,r in d.P.items():
        if not r.get('active',True) or not all((d.live.root/f'{p}-structure.{ext}').is_file() for ext in ('jsonl','npy')):continue
        key,name=product(r)
        result[p]=dict(insurer=r['insurer_id'],sector=r['sector'],category=r['category'],product=key,product_label=name,policy=p)
    return result

def rows():return catalog(d.live.snap)

def conflict(fields,message):
    return dict(fields=list(fields),message=message,count=0)

def validate(raw):
    records=rows()
    f={k:raw[k] for k in FIELDS if raw.get(k)}
    for k in ('insurer','sector','category'):
        if k not in f:continue
        ids=set()
        for p,r in records.items():
            names=[r[k]]
            if k=='insurer':names.extend([d.P[p]['insurer'],*d.P[p].get('aliases',[])])
            if norm(f[k]) in map(norm,names):ids.add(r[k])
        if len(ids)!=1:return {},[],conflict([k],f'Choose a listed {k} or clear this field.')
        f[k]=ids.pop()
    policy=f.get('policy')
    if policy:
        if policy not in records:return {},[],conflict(['policy'],'This edition is not indexed. Choose another document.')
        r=records[policy]
        wrong=[k for k in f if f[k]!=r[k]]
        if wrong:
            expected=', '.join(k+' = '+(r['product_label'] if k=='product' else r[k]) for k in wrong)
            return {},[],conflict(wrong+['policy'],f"{r['product_label']} requires {expected}. Change or clear the conflicting fields.")
    hits=[p for p,r in records.items() if all(r[k]==v for k,v in f.items())]
    if not hits:return {},[],conflict(f,'No indexed editions match these filters. Clear a field or choose another provider.')
    other=raw.get('other')
    if other and (not policy or other==policy or other not in records):
        return {},[],conflict(['policy','other'],'Choose two different indexed editions.')
    if other:
        if any(records[other][k]!=v for k,v in f.items() if k!='policy'):
            return {},[],conflict(f,'Clear the provider, category or product constraints to compare these two editions.')
        hits.append(other)
        f['other']=other
    if raw.get('clause') and (not policy or not raw['clause'].startswith(policy+':')):
        return {},[],conflict(['policy'],'Choose a clause from the selected edition.')
    return f,hits,None
