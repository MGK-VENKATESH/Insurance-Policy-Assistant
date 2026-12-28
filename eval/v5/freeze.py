"""Export just the ordinal inputs to RRF for a public offline gate."""
import json
from pathlib import Path
from corpus import read
from retrieval.index import search
import live_corpus as live

def main():
    out=[]
    for r in read('data/v5/cases.jsonl'):
        p=r['policy'];q=r['question'];ranks=[]
        parts=[s for s in q.removeprefix('Check both clauses separately. ').split('?') if s.strip()] if r['kind']=='routed' else [q]
        if r['kind']!='negative':
            for part in parts:
                pair=[]
                for method in ['dense','bm25']:
                    pair.append([h['ids'][0] for h in search(p,part,method,depth=20,directory=live.root)])
                ranks.append(pair)
        out.append(dict(id=r['id'],kind=r['kind'],qrels=r['qrels'],ranks=ranks))
    Path('docs/v5/fusion.json').write_text(json.dumps(out))
if __name__=='__main__':main()
