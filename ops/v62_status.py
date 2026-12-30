"""Read-only, aggregate checkpoint for the Mac. Does not reveal answers or keys."""
import json
import sqlite3
import socket
from contextlib import closing
from pathlib import Path

def available(port):
    try:
        with socket.create_connection(('127.0.0.1',port),timeout=.5):
            return True
    except OSError:
        return False

def review_status(root):
    from agent.review import PAIRED,tasks
    path=root/'review.sqlite'
    counts={}
    if path.exists():
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            for role,queue,count in db.execute('SELECT role,queue,COUNT(*) FROM labels GROUP BY role,queue'):
                counts[role,queue]=count
    for queue,items in tasks().items():
        roles=('A','B','Lead') if queue in PAIRED else ('Lead',)
        print(f'{queue:>15}', '  '.join(f'{role} {counts.get((role,queue),0)}/{len(items)}' for role in roles))
    answers=root/'answers.json'
    print('Private captures',len(json.loads(answers.read_text())) if answers.exists() else 0)
    return counts

def main():
    import live_corpus as live
    from eval.v62_dataset import ROOT,load_pack
    from agent import review
    print('PolicyLens 6.4 •', live.snap, '•', len(live.policies),'editions')
    print('Run from a Mac terminal for local service checks.')
    for service,port in [('Dashboard',8230),('Ollama',11435),('Neo4j',17688),('Langfuse',3000)]:
        print(service,port,'listener available' if available(port) else 'no listener')
    if not (ROOT/'pack.json').exists():
        raise SystemExit('Prepare the private pack first with python -m eval.v62_dataset')
    load_pack()
    if not (review.ROOT/'review-pack.json').exists():
        raise SystemExit('Initialize the review folder using python -m agent.review')
    if (review.ROOT/'review-pack.json').read_bytes()!=(ROOT/'pack.json').read_bytes():
        raise SystemExit('Restore the matching review pack before continuing.')
    review_status(review.ROOT)
    for split in ['draft','gold','benchmark']:
        partial=list(ROOT.glob(split+'-*.partial'))
        score=Path('docs/v6.2')/(split+'-scores.json')
        state='recorded' if score.exists() else 'pending'
        if partial:state+=f', {len(partial)} resumable run(s)'
        print(split,'scorecard',state)
    print('Check docs/v6.4/PROGRESS.md and docs/v6.3/REVIEW.md before continuing.')

if __name__=='__main__':
    main()
