"""Replay /ask against frozen inputs without reading or writing human labels."""
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter
from eval.v62_dataset import load_pack,ROOT
from collections import Counter

def run():
    from fastapi.testclient import TestClient
    from app import app,settings
    from agent.generation import health
    from retrieval.index import chunk
    import live_corpus as live
    model=settings()['model']
    identity=health().get('models',{}).get(model)
    if model!='qwen2.5:3b' or not identity:
        raise SystemExit('Start local Ollama with qwen2.5:3b before replay.')
    # Identify each run by the actual inputs. Interrupted runs resume per case.
    digest=hashlib.sha256(json.dumps([identity,settings()],sort_keys=True).encode())
    for file in [ROOT/'pack.json',Path('config/baseline.yaml'),Path('agent/baseline.py'),
                 Path('agent/dialog.py'),Path('agent/generation.py'),Path('retrieval/index.py'),
                 Path('agent/routing.py'),Path('app.py'),Path(__file__)]:
        digest.update(file.read_bytes())
    key=digest.hexdigest()
    folder=ROOT/'baseline63'/key
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    counts=Counter()
    with TestClient(app) as client:
        for case in load_pack()['gold']:
            cid=case['id']
            path=folder/(cid+'.json')
            if not path.exists():
                start=perf_counter()
                response=client.post('/ask',json=dict(policy=case['policy'],question=case['question'],baseline=True))
                response.raise_for_status()
                payload=response.json()
                trace=payload.get('trace',{})
                if trace.get('failure') or (payload.get('ranking') and not payload.get('trace_saved')):
                    raise RuntimeError('Local baseline failed for '+cid+'. Check Ollama and retry.')
                record=dict(case=cid,policy=case['policy'],run=key,model=model,digest=identity,
                            elapsed_ms=round(1000*(perf_counter()-start),3),response=payload)
                tmp=path.with_suffix('.part')
                tmp.write_text(json.dumps(record,ensure_ascii=False))
                tmp.replace(path)
            item=json.loads(path.read_text())
            if item['run']!=key or item['case']!=cid or item['policy']!=case['policy']:
                raise ValueError('Incompatible baseline file')
            result=item['response']
            ranked=result.get('ranking',[])
            # An edition shorter than five windows only has that many results.
            if ranked:
                maximum=min(5,len(chunk(case['policy'],'fixed',live.load)))
                if len(ranked)!=maximum:raise ValueError('Unexpected retrieval depth '+cid)
                counts['retrieved']+=1
            counts['requests']+=1
            counts['with_top5']+=len(ranked)==5
            counts['short_edition']+=0<len(ranked)<5
            counts['route_stop']+=not ranked
            counts['with_prompt']+=bool(result.get('trace',{}).get('prompt'))
            counts['returned_text']+=result['answer']!='not found'
            counts['text_with_evidence']+=result['answer']!='not found' and bool(result.get('sources'))
            print(cid,'recorded',flush=True)
    print('Private replay',folder)
    print('Observed behaviour only',dict(counts))
    (folder/'summary.json').write_text(json.dumps(dict(run=key,counts=counts),indent=2))

if __name__=='__main__':
    os.umask(0o077)
    os.environ['POLICY_DB']='v63-baseline.sqlite'
    os.environ['HF_HUB_OFFLINE']='1'
    run()
