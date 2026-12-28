"""Explicitly separate contractual riders and customer information sheets."""
from ingest.lic import *
from ingest.profile_lic import worker,store
if __name__=='__main__':
    store.mkdir(exist_ok=True,parents=True)
    items=[]
    for cat in ['riders','withdrawn-plans']:
        u=base+'/web/guest/'+cat
        for a in html(u).select('table a[href]'):
            name=a.get_text(' ',strip=True)
            if 'rider' in name.lower():
                items.append((urljoin(base,a['href']),dict(name=name,catalogue=u,line=a.find_parent('tr').get_text(' ',strip=True))))
    with ThreadPoolExecutor(4) as pool:
        data=[r for batch in pool.map(links,items) for r in batch if re.search(r'policy|rider document',r['label'],re.I)]
        data.extend(x for x in json.loads(Path('config/lic-links.json').read_text()) if re.match('CIS|Customer Information',x['label'],re.I))
        data=list({x['url']:x for x in data}.values())
        Path('config/lic-supplements.json').write_text(json.dumps(data,indent=1))
        list(pool.map(download,data))
    with open('data/lic/supplements.jsonl','w') as out:
        for x in data:
            f=raw/(hashid(x['url'])+'.json')
            if f.exists():print(json.dumps(worker(f)),file=out,flush=True)
