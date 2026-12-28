"""Verify an existing release or rebuild in a clean copy from pinned PDF checksums."""
from ingest.expand import D,Path,work,build,json,digest,segment
from ingest.lic import fetch
from ingest.collect import get
from ingest.publish_local import publish
import gzip,shutil
from urllib.parse import urlparse
evidence=Path('docs/corpus-v2')
rows=json.loads((evidence/'manifest.json').read_text())
snapshot=json.loads((evidence/'summary.json').read_text())['snapshot']
assert digest(json.dumps(rows,sort_keys=True).encode())[:12]==snapshot
def restore():
    work.mkdir(exist_ok=True,parents=True)
    for f in ['similarity.jsonl','withheld.jsonl']:shutil.copy(evidence/f,work/f)
    for r in rows:
        original=Path(r['file'])
        if original.is_absolute() or '..' in original.parts or original.parts[0]!='data' or original.suffix!='.pdf':raise ValueError(original)
        if not original.exists():
            url=r['source'];domain=urlparse(url).hostname
            assert url.startswith('https://') and domain in {'www.licindia.in','licindia.in','originlic.licindia.in','web.licindia.in','www.newindia.co.in'}
            b=get(url) if domain=='www.newindia.co.in' else fetch(url)
            if digest(b)!=r['sha256']:raise ValueError('Source changed or unavailable: '+url)
            original.parent.mkdir(exist_ok=True,parents=True);original.write_bytes(b)
        assert digest(original.read_bytes())==r['sha256']
    with gzip.open(evidence/'page-map.jsonl.gz','rt') as f:
        for r,line in zip(rows,f,strict=True):
            entry=json.loads(line);p=r['id'];assert entry['id']==p
            import pymupdf
            with pymupdf.open(r['file']) as pdf:
                pages=entry['pages'];assert len(pages)==len(pdf)
                for pg,page in zip(pages,pdf):pg['text']=page.get_text()
            units=segment(p,pages)
            assert digest(json.dumps(units,sort_keys=True).encode())==r['unit_hash'],p
            if not (D/snapshot).exists():(work/f'{p}.json').write_text(json.dumps(dict(pages=pages,units=units)))
    if not (D/snapshot).exists():
        build(rows);publish(rows)
    else:
        assert (D/'active').read_text().strip()==snapshot
    print('Verified all PDF and unit hashes',snapshot,len(rows))
if __name__=='__main__':restore()
