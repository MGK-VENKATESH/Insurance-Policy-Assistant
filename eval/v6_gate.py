"""Public regression checks for the saved engineering replay. No private PDF data."""
import json,math,statistics
from pathlib import Path

def check(report):
    rows=report['cases']
    assert sorted(r['id'] for r in rows)==[f'T13-{i:02}' for i in range(1,31)]
    assert all(sum(x['kind']==t for x in rows)==6 for t in ['negative','routed','visual','exact','fact'])
    assert all(x['correct'] for x in rows if x['kind']=='negative')
    answers=[x for x in rows if x['kind']!='negative']
    for method in ['fixed','overlap','structure','v6','bge']:
        for metric in ['ndcg','recall','complete']:
            scores=[r[method][metric] for r in answers]
            assert all(0<=v<=1 for v in scores)
            assert math.isclose(statistics.mean(scores),report['summary'][method][metric])
    for m,minimum in [('v6',.7906),('bge',.8399)]:
        assert report['summary'][m]['ndcg']>=minimum
        assert all(x[m]['complete'] and x[m]['recall']==1 and x[m]['hits'] for x in answers)
    print('V6 saved development checks passed. Independent human release is separate.')
if __name__=='__main__':
    check(json.loads(Path('docs/v6/replay.json').read_text()))
