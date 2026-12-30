"""Exercise the optional bm25s backend in isolation, including FastAPI and RRF."""
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter

from corpus import read
from eval.v64_validation import aggregate, metrics
from eval.v62_regression import require


def main():
    if os.getenv('POLICY_BM25S65') != '1':
        raise SystemExit('Set POLICY_BM25S65=1 and PYTHONPATH=.runtime/v65/tools')
    private = Path('.runtime/v65/sparse').resolve()
    private.mkdir(parents=True,exist_ok=True)
    os.environ.update(POLICY_DB=str(private/'api.sqlite'), POLICY_REVIEW_DIR=str(private/'review'),
                      HF_HUB_OFFLINE='1')
    from fastapi.testclient import TestClient
    from app import app
    from retrieval.index import index
    import live_corpus as live
    from bm25s import BM25
    trials = [r for r in read('eval/v2/lab.jsonl') if r['split']=='validation' and r['gold']]
    require(len(trials)==44 and all(r['snapshot']==live.snap for r in trials),'Stale validation')
    records, costs, size = [], [], []
    with TestClient(app) as client:
        require(client.get('/health').json()['sparse']=='bm25s','Wrong backend')
        for row in trials:
            res = client.post('/api/v6/retrieve', json=dict(policy=row['policy'],query=row['question'],k=10))
            res.raise_for_status()
            payload = res.json()
            require(payload['policy']==row['policy'] and payload['snapshot']==live.snap,'Wrong edition')
            require(isinstance(index(row['policy'],'structure',live.root)[2],BM25),'BM25s not active')
            records.append(metrics([x['id'] for x in payload['hits']],row['qrels']))
            costs.append(payload['ms'])
            size.append(len(payload['hits']))
    # Estimate the storage cost of a deterministic context prefix. It remains off.
    started = perf_counter()
    overhead, units = 0,0
    for p,meta in live.policies.items():
        for unit in live.load(p)['units']:
            prefix = ' | '.join(filter(None,[meta['name'],unit.get('section'),unit.get('clause')]))+'\n'
            units += 1
            overhead += len(prefix.encode())
    report = dict(snapshot=live.snap,split='validation',labels='provisional',backend='bm25s+RRF',
                  n=len(records),min_hits=min(size),scores=aggregate(records),
                  median_server_ms=round(median(costs),3),
                  contextual_prefix_estimate=dict(units=units,additional_utf8_bytes=overhead,
                      scan_seconds=round(perf_counter()-started,3),llm_calls=0,enabled=False))
    Path('docs/v6.5/sparse.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    os.umask(0o077)
    main()
