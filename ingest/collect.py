"""Collect only wording links from the insurer's public catalogue."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote,unquote,urljoin
import re,hashlib,subprocess,json,datetime,html
root='https://www.newindia.co.in'
folder=Path('data/raw')
def get(url):
    assert url.startswith(root+'/')
    return subprocess.run(['curl','--max-time','35','-fsS',url],capture_output=True).stdout
def catalogue(path):
    s=get(root+path).decode(errors='ignore')
    return [urljoin(root+'/',quote(unquote(html.unescape(p)))) for p in re.findall(r'href="/?(assets/docs/know-more/[^"]+?\.pdf)"',s,re.I) if re.search('clause|wording|policy document|policy terms',p.split('/')[-1],re.I) and not re.search('prospectus|brochure|pamphlet|proposal|cis |claim form|endorsement',p.split('/')[-1],re.I)]
def collect(url):
    path=folder/hashlib.sha256(url.encode()).hexdigest()
    if path.with_suffix('.json').exists():return
    b=get(url)
    if b'%PDF-' not in b[:64]:
        print('Unavailable',url,flush=True);return
    path.with_suffix('.pdf').write_bytes(b)
    path.with_suffix('.json').write_text(json.dumps(dict(url=url,date=str(datetime.date.today()))))
    print('PDF',url,flush=True)
if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:
        seeds=set(Path('config/seeds.txt').read_text().splitlines())
        jobs=[pool.submit(collect,u) for u in sorted(seeds)]
        home=get(root+'/health-insurance/premier-mediclaim-insurance').decode(errors='ignore')
        paths=sorted(set(re.findall('href="(/[-a-z]+insurance/[-a-z0-9]+)"',home)))
        links=set()
        for group in pool.map(catalogue,paths):links.update(group)
        Path('config/catalogue.txt').write_text('\n'.join(sorted(links)))
        for j in jobs:j.result()
        list(pool.map(collect,sorted(links-seeds)))
