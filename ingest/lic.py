"""Public product catalogues from Life Insurance Corporation of India."""
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse,unquote
from concurrent.futures import ThreadPoolExecutor
import subprocess,re,hashlib,json,datetime
base='https://www.licindia.in'
cache=Path('.runtime/lic')
raw=Path('data/lic/raw')
def hashid(u):return hashlib.sha256(u.encode()).hexdigest()
def fetch(url):
    if urlparse(url).hostname not in ['www.licindia.in','licindia.in','originlic.licindia.in','web.licindia.in']:return b''
    return subprocess.run(['curl','--max-time','30','-fsSL','--proto','=https',url],capture_output=True).stdout
def html(u):
    f=cache/hashid(u)
    if not f.exists():
        b=fetch(u)
        if b:f.write_bytes(b)
    return BeautifulSoup(f.read_text(errors='replace') if f.exists() else '','html.parser')
def links(item):
    url,info=item
    out=[]
    for a in html(url).select('a[href]'):
        u=urljoin(base,a['href'].split('#')[0])
        label=a.get_text(' ',strip=True);filename=unquote(u.split('?')[0])
        if '/documents/' not in u:continue
        out.append(dict(**info,url=u,label=label,product_page=url))
    print('PAGE',url,len(out),flush=True)
    return out
def download(r):
    f=raw/hashid(r['url'])
    if f.with_suffix('.json').exists():return
    b=fetch(r['url'])
    if not b.startswith(b'%PDF-'):print('FAIL',r['url'],flush=True);return
    f.with_suffix('.pdf').write_bytes(b)
    f.with_suffix('.json').write_text(json.dumps(dict(**r,date=str(datetime.date.today()))))
    print('PDF',r['label'],flush=True)
def wording(r):
    t=r['label']+' '+unquote(r['url']).split('.pdf')[0].split('/')[-1]
    return re.search('policy|poli.cy|pol[ _+.-]*doc|bond|wording',t,re.I) and not re.search('brochure|sales|leaflet|customer information|\\bcis\\b|rider|proposal|pamphlet|prospectus|addendum|annexure|endorsement|part[ +_-]*[a-f]\\b',t,re.I)
if __name__=='__main__':
    cache.mkdir(exist_ok=True,parents=True);raw.mkdir(exist_ok=True,parents=True)
    products={}
    with ThreadPoolExecutor(5) as pool:
        urls=[base+'/web/guest/'+x for x in ['insurance-plan','endowment-plans','term-assurance-plans','whole-life-plans','money-back-plans','unit-linked-plans','micro-insurance-plans','pension-plan','pension-group-schemes-new-product','withdrawn-plans']]
        urls.insert(0,base+'/health-insurance-plans')
        tasks=[]
        for cat,s in zip(urls,pool.map(html,urls)):
            for a in s.select('table a[href]'):
                u=urljoin(base,a['href'].strip())
                name=a.get_text(' ',strip=True)
                if u in products or not name or 'rider' in name.lower() or '.pdf' in u.lower() or not u.startswith(base+'/'):continue
                line=a.find_parent('tr').get_text(' ',strip=True)
                info=dict(name=name,catalogue=cat,line=line)
                products[u]=info
                tasks.append(pool.submit(links,(u,info)))
        print('PRODUCTS',len(products),flush=True)
        docs={}
        for task in tasks:
            for r in task.result():docs[r['url']]=r
        Path('config/lic-links.json').write_text(json.dumps(list(docs.values()),indent=1))
        list(pool.map(download,[r for r in docs.values() if wording(r)]))
