"""Private, non-commercial study. No redistribution. Preserve source files and notices."""
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
import requests,hashlib,json,time,datetime,os
from concurrent.futures import ThreadPoolExecutor
folder=Path('data/official')
sources={'star':['cdn.starhealth.in','web.starhealth.in'],'ergo':['customer-portal-assets.hdfcergo.com']}
def fetch_group(org):
    registry={x['id']:x for x in json.load(open('config/insurers.json'))}
    rules={};last=0
    for r in json.load(open('config/official.json')):
        if r['issuer']!=org:continue
        url=r['url'];domain=urlsplit(url).hostname
        assert domain in sources[org] and domain.endswith('.'+registry[org]['domain']) and url.startswith('https://')
        f=folder/hashlib.sha256(url.encode()).hexdigest()
        if f.with_suffix('.json').exists():continue
        try:
            if domain not in rules:
                res=requests.get('https://'+domain+'/robots.txt',allow_redirects=False,timeout=15)
                if res.status_code not in (200,404,410):raise ValueError('robots unavailable '+str(res.status_code))
                policy=RobotFileParser();policy.parse(res.text.splitlines() if res.ok else [])
                rules[domain]=(policy,res.status_code)
            policy,code=rules[domain]
            if not policy.can_fetch('*',url):raise ValueError('disallowed')
            time.sleep(max(0,max(1.5,policy.crawl_delay('*') or 0)-(time.monotonic()-last)))
            last=time.monotonic()
            res=requests.get(url,allow_redirects=False,timeout=25)
            if res.status_code==429:print('rate limited',org,flush=True);break
            if res.status_code!=200 or not res.content.startswith(b'%PDF-'):raise ValueError('non-PDF or HTTP '+str(res.status_code))
            f.with_suffix('.pdf').write_bytes(res.content)
            f.with_suffix('.json').write_text(json.dumps(dict(**r,retrieved=str(datetime.date.today()),sha256=hashlib.sha256(res.content).hexdigest(),terms=registry[org]['terms'],robots=code)))
            print('OK',url,flush=True)
        except Exception as e:print('Skipped',url,str(e),flush=True)
if __name__=='__main__':
    folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch_group,sources))
