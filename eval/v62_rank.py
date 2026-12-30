"""Replay from verified wordings. Checkpoint rankings after each question."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

from eval.v62_dataset import ROOT, load_pack

METHODS = ('fixed','overlap','structure','hybrid','bge')

def rank(case):
    from agent import dialog
    from retrieval.contract import Search, retrieve
    policy,question=case['policy'],case['question']
    def source_id(i):
        if not i.startswith(policy+':'):
            raise ValueError('Ranking escaped the specified edition')
        if case.get('kind')=='visual':
            return policy+':page:'+i.split(':')[1]
        return i
    rankings={}
    for mode in METHODS:
        if mode in ('hybrid','bge'):
            response=retrieve(Search(policy=policy,query=question,k=10,rerank=mode=='bge'),True)
            groups=[[source_id(h.id)] for h in response.hits]
        else:
            hits=dialog.retrieve(policy,question,'dense',mode,10)
            groups=[list(dict.fromkeys(map(source_id,h['ids']))) for h in hits[:10]]
        rankings[mode]=groups
    return rankings

def select(pack,split):
    if split=='draft':
        return [(r,r['qrels']) for r in pack['gold'] if r['expected']=='answer']
    from agent.review import records
    from eval.v6_review import kappa
    rows=pack[split]
    a,b,final=[records(role,split) for role in ('A','B','Lead')]
    required={r['id'] for r in rows}
    if not all(set(review)==required for review in (a,b,final)):
        raise SystemExit('Pending independent A/B reviews and Lead adjudication. No scores written.')
    pairs=[(a[r['id']]['grades'][i],b[r['id']]['grades'][i]) for r in rows for i in r['qrels']]
    print('Independent agreement on pooled candidates', kappa(pairs))
    selected=[(r,final[r['id']]['grades']) for r in rows if final[r['id']]['decision']=='yes']
    if split=='benchmark' and len(selected)<100:
        raise SystemExit('Fewer than 100 adjudicated positives. Extend the benchmark before release.')
    if split=='gold' and {r['id'] for r,_ in selected}!={r['id'] for r in rows if r['expected']=='answer'}:
        raise SystemExit('Adjudication changed regression answerability. Review the protocol before promotion.')
    return selected

def fingerprint(cases):
    h=hashlib.sha256(json.dumps(cases,sort_keys=True).encode())
    for path in ['config/current.json','config/baseline.yaml','agent/dialog.py','retrieval/index.py',
                 'retrieval/contract.py','retrieval/rerank.py','retrieval/lexical.py','retrieval/fusion.py',
                 'retrieval/clauses.py','retrieval/postings.py','eval/v62_rank.py']:
        h.update(Path(path).read_bytes())
    return h.hexdigest()

def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,sort_keys=True)+'\n')
    tmp.replace(path)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('split',choices=['draft','gold','benchmark'])
    ap.add_argument('--repeat',action='store_true',help='Create an independent fresh replay and check exact ranking agreement.')
    args=ap.parse_args()
    selected=select(load_pack(),args.split)
    run=fingerprint(selected)
    target=ROOT/(args.split+'-ranks.json')
    checkpoint=ROOT/(args.split+'-'+run+('-repeat' if args.repeat else '')+'.partial')
    previous=json.loads(checkpoint.read_text()) if checkpoint.exists() else []
    results={r['id']:r for r in previous}
    for case,grades in sorted(selected,key=lambda item:item[0]['policy']):
        key=case['id']
        if key in results:continue
        t=perf_counter()
        results[key]=dict(id=key,policy=case['policy'],kind=case.get('kind',case.get('category')),
                          family=case.get('family',case['policy']),grades=grades,run=run,rankings=rank(case))
        save(checkpoint,list(results.values()))
        print(f'{len(results)}/{len(selected)} {key} {perf_counter()-t:.2f}s',flush=True)
    ordered=[results[r['id']] for r,_ in selected]
    if args.repeat:
        if not target.is_file() or json.loads(target.read_text())!=ordered:
            raise SystemExit('Rerun differs. Inspect the checkpoint before publishing.')
        save(ROOT/(args.split+'-repeat.json'),dict(fingerprint=run,identical=True,questions=len(ordered)))
        print('Fresh replay matched every position and source ID.')
    else:
        save(target,ordered)
    checkpoint.unlink()

if __name__=='__main__':
    main()
