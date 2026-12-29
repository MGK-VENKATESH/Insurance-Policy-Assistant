"""Freeze private, traceable V6.2 review sets without relabelling older snapshots."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from corpus import read
import live_corpus as live
from eval.v62_questions import VARIANTS

ROOT = Path('data/v62') / live.snap
VERSION = '6.2'
# Same policy IDs and source questions retained in the input manifest. Changing
# an item in a sealed pack requires a different release, never an in-place edit.
ROUTED = {
    19: ('After 18 months of continuous insurance, how many months of the pre-existing disease wait remain? What is the initial 30 day illness rule?', 18),
    20: ('How many days are left after 7 days of the renewal grace period? How long is the free look period?', 7),
    21: ('After 12 months of continuous insurance, how many months remain in the PED waiting period? What is the first 30 days restriction for illness?', 12),
    22: ('How many days remain after 11 days of the renewal grace period? What is the free look period in days?', 11),
    23: ('After 8 months of continuous insurance, how much of the pre-existing illness waiting period remains? What does the initial 30 day illness exclusion say?', 8),
    24: ('How many days are left after 20 days of the renewal grace period? How many days does the free look period allow?', 20),
}
TITLE_EVIDENCE = {7:'1:196',8:'1:185',11:'1:133'}

def regression():
    cases = read('data/v5/cases.jsonl')
    for r in cases:
        n = int(r['id'].split('-')[1])
        r['source_question'] = r['question']
        r['proposed_check_by'] = 'agentic' if n<=12 or 25<=n<=27 else 'retrieval'
        if n in TITLE_EVIDENCE:
            # The old UIN spans were often headers or footers. Include the
            # named product as separate evidence for the exact lookup.
            title = r['policy'] + ':' + TITLE_EVIDENCE[n]
            r['qrels'][title] = 3
            r['gold'].append(title)
            r['reference'] = live.policies[r['policy']]['name'].strip()
        if n in ROUTED:
            r['question'],elapsed = ROUTED[n]
            unit = 'months' if n%2 else 'days'
            raw = r['reference']
            pattern = r'expiry of (\d+) months' if n%2 else r'Grace Period of (\d+) days'
            duration = int(re.search(pattern,raw,re.I)[1])
            r['reference'] = f'{duration} − {elapsed} = {duration-elapsed} {unit} remaining. ' + raw
            r['tool'] = 'subtract elapsed whole units and retrieve the companion clause'
        r['revision'] = VERSION
    return cases

def benchmark(gold):
    bank = read('eval/v2/questions.jsonl')
    used = {r['policy'] for r in gold + read('eval/v2/lab.jsonl')}
    blocked = {r['family'] for r in bank if r['policy'] in used}
    pool = [r for r in bank if r['split']=='test' and r['family'] not in blocked and r['gold']]
    # Choose before running retrieval. Prefer unseen product families, then
    # unseen editions. No score or human judgement enters this selection.
    family_count, edition_count = Counter(), Counter()
    result = []
    counts = Counter(r['category'] for r in pool)
    for category in sorted(VARIANTS,key=lambda c:(counts[c],c)) + ['identifier']:
        candidates = [r for r in pool if r['category']==category]
        questions = VARIANTS.get(category, [None]*(120-len(result)))
        for text in questions[:len(candidates)]:
            r = min(candidates,key=lambda r:(family_count[r['family']],edition_count[r['policy']],r['id']))
            candidates.remove(r)
            family_count[r['family']] += 1
            edition_count[r['policy']] += 1
            result.append(dict(r,source_question=r['question'],question=text or r['question'],revision=VERSION))
    return sorted(result,key=lambda r:hashlib.sha256(r['id'].encode()).hexdigest())

def verify(rows, size):
    if len(rows)!=size or len({r['id'] for r in rows})!=size or len({r['question'].casefold() for r in rows})!=size:
        raise ValueError('Duplicate question or unexpected count')
    for r in rows:
        p=r['policy']
        if r['snapshot']!=live.snap or p not in live.policies:
            raise ValueError('Wrong snapshot or edition')
        doc=live.load(p)
        ids={u['id'] for u in doc['units']}
        if r.get('kind')=='visual':
            page=int(r['gold'][0].split(':')[-1])
            ids={f'{p}:page:{page}'}
            table=doc['pages'][page-1]['tables'][r['table']]
            if table['rows'][r['row']][r['column']]!=r['reference']:
                raise ValueError('Cell content changed '+r['id'])
        if set(r['qrels'])-ids or any(g not in (0,1,2,3) for g in r['qrels'].values()):
            raise ValueError('Invalid evidence '+r['id'])
        if set(r['gold'])!={i for i,g in r['qrels'].items() if g==3} or bool(r['gold'])!=(r['expected']=='answer'):
            raise ValueError('Check draft direct labels '+r['id'])

def digest(data):
    return hashlib.sha256(data).hexdigest()

def load_pack(root=ROOT):
    meta=json.loads((root/'pack.json').read_text())
    if meta['snapshot']!=live.snap or meta['version']!=VERSION:
        raise ValueError('Incompatible review pack')
    rows={}
    for name in ('gold','benchmark'):
        raw=(root/(name+'.jsonl')).read_bytes()
        if digest(raw)!=meta['hashes'][name]:
            raise ValueError('Review pack changed. Restore the frozen copy before reviewing.')
        rows[name]=[json.loads(line) for line in raw.splitlines()]
    return rows

def freeze(root=ROOT):
    gold=regression()
    if Counter(r['kind'] for r in gold)!={c:6 for c in ['fact','exact','visual','routed','negative']}:
        raise ValueError('Unbalanced regression set')
    bench=benchmark(gold)
    verify(gold,30)
    verify(bench,120)
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    files={}
    hashes={}
    for name,rows in [('gold',gold),('benchmark',bench)]:
        raw=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rows).encode()
        files[name+'.jsonl']=raw
        hashes[name]=digest(raw)
    meta=dict(version=VERSION,snapshot=live.snap,hashes=hashes,labels='draft, pending independent reviews',
              regression=len(gold),benchmark=len(bench),families=len({r['family'] for r in bench}),
              editions=len({r['policy'] for r in bench}),topics=dict(Counter(r['category'] for r in bench)))
    files['pack.json']=(json.dumps(meta,indent=2)+'\n').encode()
    for name,raw in files.items():
        path=root/name
        if path.exists() and path.read_bytes()!=raw:
            raise ValueError('Refusing to overwrite a frozen file: '+name)
    for name,raw in files.items():
        if not (root/name).exists():
            with (root/name).open('xb') as out:
                out.write(raw)
    load_pack(root)
    print(json.dumps(meta,indent=2))

if __name__=='__main__':
    freeze()
