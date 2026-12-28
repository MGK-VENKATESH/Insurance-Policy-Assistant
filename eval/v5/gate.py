"""Recompute RRF from anonymized rankings. Timing checks use recorded warm runs."""
import json,math,statistics,os
from pathlib import Path
from collections import Counter
from retrieval.fusion import fuse

def dcg(values):return sum((2**v-1)/math.log2(i+2) for i,v in enumerate(values[:10]))
def main():
    base=Path('docs/v5')
    cases=json.loads((base/'fusion.json').read_text())
    rows=json.loads((base/'replay.json').read_text())
    assert len(rows)==len(cases)==30 and len({r['id'] for r in rows})==30
    assert Counter(r['kind'] for r in cases)==dict.fromkeys(['fact','visual','exact','routed','negative'],6)
    results=[]
    for c,r in zip(cases,rows):
        assert c['id']==r['id']
        if c['kind']=='negative':
            assert r['correct'] and r['action'] in ('refuse','insufficient')
            continue
        streams=[]
        for pair in c['ranks']:
            ids=list(dict.fromkeys(pair[0]+pair[1]))
            order,_=fuse([[ids.index(x) for x in one] for one in pair],20)
            streams.append([ids[i] for i in order[:10]])
        flat=[s for group in zip(*streams) for s in group]
        if c['kind']=='visual':flat=[s.split(':')[0]+':page:'+s.split(':')[1] for s in flat]
        grades=[c['qrels'].get(i,0) for i in dict.fromkeys(flat)]
        results.append(dcg(grades)/dcg(sorted(c['qrels'].values(),reverse=True)))
    score=statistics.mean(results);p99=max(r['ms'] for r in rows)
    print('24 retrieval + 6 safety cases. NDCG@10',score,'warm recorded p99 ms',p99)
    assert score>=.60705538337-.005 and p99<2000
    labels=base/'faithfulness.json'
    if labels.exists():
        judged=json.loads(labels.read_text())
        assert set(judged)=={r['id'] for r in rows if 'ndcg' in r}
        assert all(x in [0,1] for x in judged.values()) and statistics.mean(judged.values())>.85
    elif os.getenv('REQUIRE_JUDGED')=='1':raise SystemExit('Independent judgments are missing.')
    else:print('Judged faithfulness pending. Academic release gate remains open.')
if __name__=='__main__':main()
