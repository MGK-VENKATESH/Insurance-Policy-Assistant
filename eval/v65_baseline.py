"""Replay a pinned archive in a child interpreter. No workspace database or reviewer input."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

TAG = '6d11f870ed5ce663488570369146ea3124b598d9'
PREVIOUS = '19dd39fae50eef65bfce3338816c3a1e2ffb911966d3e464c3a1d7e2d8c7bfae'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replay(output):
    # Only the archive, standard library and installed packages enter this process.
    sys.path.insert(0, str(Path.cwd()))
    import app
    from agent.generation import health
    from fastapi.testclient import TestClient
    from retrieval.index import chunk
    import live_corpus as live
    if Path(app.__file__).resolve() != Path.cwd() / 'app.py':
        raise RuntimeError('Wrong application imported')
    model = app.settings()['model']
    identity = health()['models'].get(model)
    if not identity or model != 'qwen2.5:3b':
        raise RuntimeError('Start Ollama with qwen2.5:3b first')
    cases = json.loads(Path('requests.json').read_text())
    run = digest(Path('requests.json').read_bytes() + (TAG + identity + live.snap).encode())
    folder = output / run
    folder.mkdir(exist_ok=True)
    counts = Counter()
    with TestClient(app.app) as client:
        for row in cases:
            cid, p = row['id'], row['policy']
            path = folder / (cid + '.json')
            if not path.exists():
                res = client.post('/ask', json=dict(policy=p, question=row['question'], baseline=True))
                res.raise_for_status()
                result = res.json()
                if result.get('trace', {}).get('failure'):
                    raise RuntimeError('Generation failed on ' + cid)
                tmp = path.with_suffix('.part')
                tmp.write_text(json.dumps(dict(run=run, case=cid, response=result)))
                tmp.replace(path)
            record = json.loads(path.read_text())
            result = record['response']
            ranking = result.get('ranking', [])
            if record['run'] != run or record['case'] != cid:
                raise ValueError('Mismatched checkpoint')
            if ranking:
                if result['policy'] != p or len(ranking) != min(5, len(chunk(p, 'fixed', live.load))):
                    raise ValueError('Unexpected edition or depth ' + cid)
                counts['retrieved'] += 1
            elif not result.get('reason'):
                raise ValueError('Missing stop reason')
            counts['requests'] += 1
            counts['top5'] += len(ranking) == 5
            counts['short'] += 0 < len(ranking) < 5
            counts['route_stop'] += not ranking
            counts['with_prompt'] += bool(result.get('trace', {}).get('prompt'))
            counts['returned_text'] += result['answer'] != 'not found'
            counts['with_evidence'] += result['answer'] != 'not found' and bool(result.get('sources'))
            print(cid, 'checked', flush=True)
    report = dict(commit=TAG, model=model, model_sha256=identity, snapshot=live.snap,
                  baseline_sha256=digest(Path('config/baseline.yaml').read_bytes()), run=run, counts=counts)
    (output / 'run.json').write_text(json.dumps(report))


def main():
    from eval.v62_dataset import load_pack, ROOT
    import live_corpus as live
    if subprocess.check_output(['git','rev-parse','baseline^{commit}']).decode().strip() != TAG:
        raise ValueError('Verify the baseline tag')
    cases = [{k: row[k] for k in ('id', 'question', 'policy')} for row in load_pack()['gold']]
    if len(cases) != 30 or len({r['id'] for r in cases}) != 30:
        raise ValueError('Expected the complete 30-case pack')
    output = Path('.runtime/v65/baseline').resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        root = Path(tmp)
        archive = root / 'code.zip'
        subprocess.run(['git','archive','--format=zip','-o',str(archive),TAG], check=True)
        shutil.unpack_archive(archive, root)
        if (root/'config/baseline.yaml').read_bytes() != Path('config/baseline.yaml').read_bytes():
            raise ValueError('Frozen settings changed')
        for name in ('active','snapshot','manifest-'+live.snap+'.json',
                     'manifest-'+Path('data/snapshot').read_text().strip()+'.json'):
            (root/'data').mkdir(exist_ok=True)
            shutil.copyfile(Path('data')/name, root/'data'/name)
        for name in ('subset.json','lab.jsonl'):
            (root/'eval/v2').mkdir(parents=True,exist_ok=True)
            shutil.copyfile(Path('eval/v2')/name,root/'eval/v2'/name)
        # Copy only the source editions under test. Rebuild fixed chunks in isolation.
        (root/'data'/live.snap).mkdir(exist_ok=True)
        for p in {c['policy'] for c in cases}:
            shutil.copyfile(live.root/(p+'.json'),root/'data'/live.snap/(p+'.json'))
        (root/'requests.json').write_text(json.dumps(cases,sort_keys=True))
        env = dict(os.environ, POLICY_DB='isolated.sqlite', HF_HUB_OFFLINE='1', PYTHONPATH='',
                   TOKENIZERS_PARALLELISM='false', EMBED_DEVICE='cpu')
        subprocess.run([sys.executable,'-B','-I',str(Path(__file__).resolve()),str(output)],
                       env=env, cwd=root, check=True)
    report = json.loads((output/'run.json').read_text())
    previous = ROOT/'baseline63'/PREVIOUS
    if previous.is_dir():
        checks = Counter()
        for row in cases:
            name = row['id']+'.json'
            old, new = [json.loads((path/name).read_text())['response'] for path in
                        (previous, output/report['run'])]
            a,b = [[hit['ids'] for hit in r.get('ranking',[])] for r in (old,new)]
            checks['same_ordered_groups'] += bool(a) and a == b
            checks['same_stop'] += not a and not b
            checks['same_answer_string'] += old['answer'] == new['answer']
        report.update(previous_run=PREVIOUS,comparison=checks)
    Path('docs/v6.5/baseline.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) == 1:
        main()
    else:
        replay(Path(sys.argv[1]))
