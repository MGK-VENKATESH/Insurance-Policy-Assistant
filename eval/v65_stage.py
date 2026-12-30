"""Build a versioned private Appendix A.3 bundle. No mutation of legacy eval/ files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

from eval.v62_dataset import load_pack, ROOT
from eval.v62_export import appendix
from eval.v62_regression import validate_cases, judgments, require


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(adjudicated=False):
    cases = validate_cases(load_pack()['gold'],ROOT.name)
    labels = None
    if adjudicated:
        from agent.review import records
        votes = {k:records(k,'gold') for k in ('A','B','Lead')}
        judgments(cases,votes)  # Existing release gate must pass before writing files.
        labels = votes['Lead']
    questions = appendix(list(cases.values()),labels)
    qrels = [dict(id=k,qrels=(labels[k]['grades'] if labels else case['qrels'])) for k,case in cases.items()]
    for item,qr in zip(questions,qrels,strict=True):
        require(item['id']==qr['id'] and item['question']==cases[qr['id']]['question'],'Changed prompt')
        require({r['chunk_or_page']:r['grade'] for r in item['gold_evidence']} ==
                {k:g for k,g in qr['qrels'].items() if g}, 'Gold mapping mismatch')
    legacy = Path('eval/questions.jsonl')
    old = fingerprint(legacy) if legacy.exists() else None
    status = 'adjudicated' if adjudicated else 'draft'
    folder = Path('.runtime/v65')/ROOT.name/'appendix'/status
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        root = Path(tmp)/'release'
        (root/'eval').mkdir(parents=True)
        hashes = {}
        for name, rows in [('questions',questions),('qrels',qrels)]:
            path = root/'eval'/(name+'.jsonl')
            path.write_text(''.join(json.dumps(row,sort_keys=True,ensure_ascii=False)+'\n' for row in rows))
            hashes[name]=fingerprint(path)
        summary = dict(snapshot=ROOT.name,status=status,records=len(questions),hashes=hashes,legacy=old)
        manifest = json.dumps(summary,sort_keys=True,indent=2)+'\n'
        (root/'manifest.json').write_text(manifest)
        dest = folder/hashlib.sha256(manifest.encode()).hexdigest()[:16]
        if dest.exists():
            require((dest/'manifest.json').read_text()==manifest and all(
                fingerprint(dest/'eval'/(k+'.jsonl'))==v for k,v in hashes.items()), 'Existing staged files changed')
        else:
            root.rename(dest)
    require(not old or fingerprint(legacy)==old,'Legacy file changed')
    print(status,len(questions),dest)


if __name__ == '__main__':
    os.umask(0o077)
    cli=argparse.ArgumentParser()
    cli.add_argument('--adjudicated',action='store_true')
    stage(cli.parse_args().adjudicated)
