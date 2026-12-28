"""Build a deterministic corpus. Page offsets remain independent of retrieval chunks."""
from pathlib import Path
import pymupdf as pdf, re,json,hashlib,csv
from urllib.parse import unquote
from collections import Counter
D=Path('data')
def digest(b):return hashlib.sha256(b).hexdigest()
def norm(t):return ' '.join(t.split())
types={'waiting':r'waiting period|Excl0[123]\b','exclusion':r'exclu[ds]|not (?:cover|pay|liable)|Excl\d','definition':r'\bmeans\b|definition|refers to','limit':r'limit|maximum|up to|capped','condition':r'condition|provided that|subject to|eligibil','benefit':r'benefit|reimburs|expenses|payable|cover'}
def tags(t):return [k for k,v in types.items() if re.search(v,t,re.I)]
def parse(f):
    meta=json.loads(f.read_text());url=meta['url']
    raw=f.with_suffix('.pdf');sha=digest(raw.read_bytes());pid=sha[:14]
    with pdf.open(raw) as doc:
        if not doc.is_pdf or doc.needs_pass or not len(doc):raise ValueError('Unreadable')
        pages=[];units=[];section='';clause=''
        for n,p in enumerate(doc,1):
            t=p.get_text()
            tables=[]
            if len(p.get_drawings())>3:
                try:tables=[dict(box=list(tab.bbox),rows=tab.extract()) for tab in p.find_tables(strategy='lines_strict').tables]
                except Exception:tables=[dict(error='review')]
            pages.append(dict(page=n,text=t,scan=len(norm(t))<90,tables=tables,images=len(p.get_images()),review_tables=bool(tables or re.search(r'\d\s{3,}\d',t))))
            # Split at numbered clauses and list items, retaining the exact source span.
            starts=[0]+[m.start() for m in re.finditer(r'(?m)^(?:\d{1,2}(?:\.\d{1,3})*\.?\s+|\(?[a-zA-Z][.)]\s+|[A-Z][A-Z /-]{6,}:?\s*$)',t)]+[len(t)]
            for a,b in zip(starts,starts[1:]):
                txt=norm(t[a:b])
                if not txt:continue
                m=re.match(r'^(\d{1,2}(?:\.\d{1,3})*)\.?\s',txt)
                if m:clause=m[1]
                h=t[a:b].strip().splitlines()[0]
                if 4<len(h)<95 and re.search(r'definitions|exclusions|coverage|conditions|benefits|waiting periods',h,re.I):section=h
                if len(txt)<28 or re.fullmatch(r'(?i)(?:NIA\w+ )?page \d+ of \d+',txt):continue
                units.append(dict(id=f'{pid}:{n}:{a}',policy=pid,page=n,offset=a,end=b,clause=clause,section=section,text=txt,tags=tags(txt)))
        full='\n'.join(p['text'] for p in pages)
        uin=re.search(r'\bNIA[A-Z]{3,6}\d{4,6}V\d{5,7}\b',full)
        version=re.search(r'V\d{2}',uin[0]) if uin else None
        row=dict(id=pid,insurer='The New India Assurance Co. Ltd.',name=unquote(url.split('/')[-1])[:-4],type=url.split('/know-more/')[1].split('/')[0] if '/know-more/' in url else ('travel' if 'overseas' in url.lower() else 'health'),uin=uin[0] if uin else None,version=version[0] if version else None,effective_date=None,source=url,retrieved=meta.get('date',meta.get('retrieved')),sha256=sha,text_hash=digest(norm(full).encode()) if len(norm(full))>500 else sha,file=str(raw),pages=len(doc),scan_flags=sum(p['scan'] for p in pages),tables=sum(len(p['tables']) for p in pages),image_pages=sum(bool(p['images']) for p in pages),language='English detected' if 'the' in full.lower().split() else None,units=len(units),license='NIA conditional reproduction (docs/DATA.md)',status='review' if doc.is_repaired or not units else 'parsed')
        return row,pages,units
def worker(f):
    try:return parse(f)
    except Exception as e:return None,str(e),None
def main():
    from concurrent.futures import ProcessPoolExecutor
    rows=[];seen=set();reject=[]
    files=sorted((D/'raw').glob('*.json'))
    pool=ProcessPoolExecutor(3)
    for f,(r,p,u) in zip(files,pool.map(worker,files)):
        if not r:reject.append([str(f),p]);continue
        if 'agreed' in r['name'].lower():reject.append([r['source'],'standalone clause']);continue
        r['kind']='rider' if 'rider' in r['source'].lower() else 'wording'
        if r['text_hash'] in seen:reject.append([r['source'],'duplicate']);continue
        seen.add(r['text_hash']);rows.append(r)
        (D/'processed'/r['id']).with_suffix('.json').write_text(json.dumps(dict(pages=p,units=u),ensure_ascii=False))
    assert rows
    rows.sort(key=lambda r:r['id'])
    snap=digest(json.dumps(rows,sort_keys=True).encode())[:12]
    (D/f'manifest-{snap}.json').write_text(json.dumps(rows,indent=2))
    (D/'snapshot').write_text(snap)
    Path('docs/rejected.json').write_text(json.dumps(reject,indent=2))
    with open('docs/profile.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print(snap,len(rows),Counter(r['type'] for r in rows),len(reject),{k:sum(r[k] for r in rows) for k in ['pages','units','tables','scan_flags']})
if __name__=='__main__':main()
