"""Replay saved hybrid queries and check ranking identity and restriction coverage."""
import json
from pathlib import Path
from agent.dialog import restrictions,keywords,verify
import live_corpus as live
from retrieval.index import search
cfg=json.loads(Path('config/current.json').read_text())
rows=[]
for r in map(json.loads,open('eval/v2/reports/hybrid.jsonl')):
    p,q=r['policy'],r['question']
    assert live.snap==r['snapshot']
    hits=search(p,q,'hybrid','structure',cfg['k'],cfg['depth'],live.root)
    ids=lambda hits:[h['ids'] for h in hits]
    doc=live.load(p)
    pool=restrictions({u['id']:u for u in doc['units'] if verify(p,u,doc['pages'])},keywords(q))['exclusion']
    gold=set(r['gold']);ex=set(r['exclusions'])
    top={i for h in hits[:10] for i in h['ids']}
    rows.append(dict(id=r['id'],identical=ids(hits)==ids(r['ranking']),foreign=sum(h['policy']!=p or h['version']!=r['policy_version'] or h['insurer_id']!=r['insurer_id'] or h['snapshot']!=r['snapshot'] for h in hits),gold=len(gold),found=len(gold&top),exclusions=len(ex),ranked=len(ex&top),pooled=len(ex&set(pool))))
report={k:sum(r[k] for r in rows) for k in rows[0] if k!='id'}
print(report,flush=True)
Path('docs/v4/regression.json').write_text(json.dumps(dict(total=len(rows),summary=report,rows=rows),indent=2))
assert report['identical']==len(rows) and not report['foreign']
