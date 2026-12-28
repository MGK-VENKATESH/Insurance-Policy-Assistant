"""Restore only exact manifest PDFs into an empty working copy."""
from pathlib import Path
from ingest.collect import get
import csv,hashlib,json
with open('docs/profile.csv') as f:rows=list(csv.DictReader(f))
for row in rows:
    path=Path(row['file'])
    assert path==Path('data/raw')/(hashlib.sha256(row['source'].encode()).hexdigest()+'.pdf')
    path.parent.mkdir(parents=True,exist_ok=True)
    blob=path.read_bytes() if path.exists() else get(row['source'])
    if hashlib.sha256(blob).hexdigest()!=row['sha256']:raise ValueError('Unavailable or changed: '+row['source'])
    if not path.exists():path.write_bytes(blob)
    meta=path.with_suffix('.json')
    if not meta.exists():meta.write_text(json.dumps(dict(url=row['source'],date=row['retrieved'])))
Path('data/processed').mkdir(exist_ok=True)
