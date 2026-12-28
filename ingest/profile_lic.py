"""Inspect the PDF itself before admitting any product document."""
import re,json,pymupdf as pdf
from ingest.lic import raw,hashid,Path
from ingest.parse import digest,norm
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
store=Path('data/lic/pages')
def process(f):
    meta=json.loads(f.read_text());file=f.with_suffix('.pdf')
    sha=digest(file.read_bytes());p=sha[:14]
    dest=store/(p+'.json')
    with pdf.open(file) as d:
        if not d.is_pdf or d.needs_pass or not len(d):raise ValueError(str(f))
        pages=json.loads(dest.read_text()) if dest.exists() else []
        for n,page in enumerate([] if pages else d,1):
            t=page.get_text()
            tables=[]
            if 5<len(page.get_drawings())<300 and len(t)<7000:
                try:tables=[dict(box=list(tab.bbox),rows=tab.extract()) for tab in page.find_tables(strategy='lines_strict').tables]
                except Exception:tables=[dict(error='review')]
            pages.append(dict(page=n,text=t,images=len(page.get_images()),tables=tables,review_tables=True,scan=len(norm(t))<90))
        text=norm(' '.join(x['text'] for x in pages))
        hits=Counter(re.findall(r'512[NLHGAB]\d{3}V\d\d',text.upper()))
        expected=re.search(r'512[A-Z]\d{3}V\d\d',meta['line'].upper())
        uin=expected[0] if expected else None
        flags=[word for word in ('policy','benefit','premium','exclusion','definition','surrender','grace period','annuity','nomination') if word in text.lower()]
        row=dict(id=p,file=str(file),name=meta['name'],catalogue=meta['catalogue'],line=meta['line'],product_page=meta['product_page'],label=meta['label'],source=meta['url'],retrieved=meta['date'],pages=len(d),uin=uin,found=dict(hits),chars=len(text),flags=flags,sha256=sha,text_hash=digest(text.encode()),scan_flags=sum(x['scan'] for x in pages),image_pages=sum(bool(x['images']) for x in pages),tables=sum(len(x['tables']) for x in pages),repaired=d.is_repaired)
        if not dest.exists():dest.write_text(json.dumps(pages,ensure_ascii=False))
        return row
def worker(f):
    try:return process(f)
    except Exception as e:return dict(file=str(f),error=str(e))
if __name__=='__main__':
    store.mkdir(exist_ok=True)
    with ProcessPoolExecutor(3) as pool,open('data/lic/verified.jsonl','w') as out:
        for r in pool.map(worker,sorted(raw.glob('*.json'))):
            print(json.dumps(r),file=out,flush=True)
