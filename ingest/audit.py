"""Read-only review of the pre-upgrade snapshot, independent of live pointer."""
from corpus import D,read,write
from pathlib import Path
import re,json,hashlib,pymupdf as pdf
from urllib.parse import urlparse
from collections import Counter,defaultdict
import numpy as np
old='6cc97ed488cf'
report=Path('docs/upgrade')
def audit():
    rows=json.loads((D/f'manifest-{old}.json').read_text())
    seen=set();out=[];grams={};questions=read('data/history/original/eval/v2/questions.jsonl')
    for r in rows:
        p=r['id'];doc=json.loads((D/old/(p+'.json')).read_text())
        a=doc['units'];t=' '.join(x['text'] for x in doc['pages']).casefold()
        terms=re.findall('[a-z0-9]+',t)
        g=set(hash(x) for x in zip(*(terms[i:] for i in range(5))))
        similarity,peer=max([(len(g&b)/len(g|b),k) for k,b in grams.items() if min(len(g),len(b))>.85*max(len(g),len(b))],default=(0,None))
        grams[p]=g
        status='retained';why='Distinct contractual text or documented product/version'
        digest=hashlib.sha256(Path(r['file']).read_bytes()).hexdigest()
        body=hashlib.sha256(' '.join(terms).encode()).hexdigest()
        markers=[k for k in ['exclu','condition','benefit','premium','cover','claim','insurance','definition','payable','policy','insured'] if k in t]
        with pdf.open(r['file']) as f:
            valid=f.is_pdf and not f.needs_pass and len(f)==r['pages'] and not f.is_repaired
        if digest!=r['sha256'] or not valid or not a or len(markers)<3 or urlparse(r['source']).hostname not in ['www.licindia.in','www.newindia.co.in']:
            status='quarantined';why='Source, integrity or substance requires review'
        elif digest in seen or body in seen:
            status='duplicate';why='Exact PDF or normalized text'
        elif similarity>=.95:
            other=next(x for x in rows if x['id']==peer)
            if other['uin']==r['uin'] and r.get('label')==other.get('label'):
                status='duplicate';why='Same edition and >=95% five-word similarity'
            else:why='Distinct catalogue identifier or effective interval. Review high similarity'
        if p[:4] in ('2ea4','8537','7fc4','6737') and similarity>=.98:
            status='superseded';why='Reviewed archived edition, >=98% similar within product'
        if status=='retained':seen.update([digest,body])
        out.append(dict(id=p,sha256=digest,status=status,reason=why,nearest_prior=peer,jaccard=round(similarity,5),markers=markers,source=r['source'],name=r['name'],uin=r['uin'],pages=r['pages'],units=len(a),dependent=[q['id'] for q in questions if q['policy']==p]))
    write(report/'audit.jsonl',out)
    print(Counter(x['status'] for x in out))
    print([(x['name'],x['jaccard'],x['status']) for x in out if x['jaccard']>=.95 or x['status']!='retained'])
if __name__=='__main__':audit()
