from ingest import collect,parse
from pathlib import Path
import json
from concurrent.futures import ThreadPoolExecutor
if __name__=='__main__':
    collect.folder=Path('data/archive')
    collect.folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:list(pool.map(collect.collect,Path('config/nia-archive.txt').read_text().splitlines()))
    with open('data/archive.jsonl','w') as f:
        for meta in sorted(collect.folder.glob('*.json')):
            row,pages,_=parse.parse(meta)
            row.update(kind='wording',name=row['name'].split('?')[0].removesuffix('.pdf'),historical=True)
            Path('data/archive/'+row['id']+'.pages').write_text(json.dumps(pages))
            print(json.dumps(row),file=f,flush=True)
