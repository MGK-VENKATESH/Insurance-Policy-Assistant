"""Exercise locked modes against the release. Do not use the user's chat database."""
import json,os,tempfile
from pathlib import Path

def smoke():
    from fastapi.testclient import TestClient
    from corpus import read
    import app
    client=TestClient(app.app)
    cases={r['id']:r for r in read('eval/v2/lab.jsonl')}
    replay=json.loads(Path('docs/v6/studio-results.json').read_text())
    report=[]
    for arch in ['naive','modular','graph','property','neo','light','microsoft','advanced']:
        row=next(r for r in replay['rows'] if r['method']==arch and not r.get('error'))
        case=cases[row['id']]
        result=client.post('/api/converse',json=dict(question=case['question'],policy=case['policy'],architecture=arch,
            interactive=True,assistant_mode='manual',solo=True,retrieval='hybrid',depth=6,top=5))
        result.raise_for_status()
        turn=json.loads(result.text.splitlines()[-1])['result']
        assert 'recommendation' not in turn['context'] and len(turn['runs'])==1,turn.get('error')
        run=turn['runs'][0]
        assert run['architecture']==arch and run['method']=='hybrid'
        trace=run['traces'][0]
        report.append(dict(architecture=arch,case=case['id'],status=run['status'],ms=turn['ms'],
            rss_mb=turn['resources']['rss_mb'],tokens=run['tokens'],error=run.get('error'),
            linked=len(trace.get('graph',{}).get('linked',[])),citations=[i for doc in run['documents'] for i in doc['support']]))
        print(arch,run['status'],run.get('error'),flush=True)
        Path('docs/v6/locked-checks.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['POLICY_DB']=str(Path(tmp)/'isolated.sqlite')
        smoke()
