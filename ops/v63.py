"""Private, resumable checkpoints for the existing V6.2 evidence pack."""
import argparse
from contextlib import closing
from datetime import datetime
from collections import Counter
from pathlib import Path
import json
import sqlite3
import shutil
import os
from agent import review as r
from eval.v62_dataset import load_pack, verify
from eval.v6_review import kappa

def backup():
    # SQLite's backup API includes committed WAL pages. Never replace a previous copy.
    r.bind_pack()
    dest = r.ROOT/'backups'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    dest.mkdir(mode=0o700, parents=True)
    source = (r.ROOT/'review.sqlite').resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(source,uri=True)) as original, closing(sqlite3.connect(dest/'review.sqlite')) as db:
        original.backup(db)
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            raise RuntimeError('Backup integrity check failed')
        print('Sealed records in backup',db.execute('SELECT COUNT(*) FROM labels').fetchone()[0])
    for filename in ('review-pack.json','answers.json','pack.json','gold.jsonl','benchmark.jsonl'):
        path=r.ROOT/filename
        if path.is_file():
            shutil.copyfile(path,dest/filename)
    print('Private checkpoint without login keys',dest)

def audit():
    cases=load_pack()['gold']
    verify(cases,30)
    if [x['id'] for x in cases]!=[f'T13-{n:02}' for n in range(1,31)]:
        raise ValueError('Check case order and IDs')
    if Counter(x['proposed_check_by'] for x in cases)!={'retrieval':15,'agentic':15}:
        raise ValueError('Check cross-review allocation')
    if Counter(x['kind'] for x in cases)!={k:6 for k in ['fact','exact','visual','routed','negative']}:
        raise ValueError('Unexpected question mix')
    for row in cases:
        meta=r.live.policies[row['policy']]
        if not Path(meta['file']).is_file():
            raise ValueError('Original missing for '+row['id'])
        for role in ('A','B'):
            task=r.item(role,'gold',row['id'])
            if {'reference','expected','qrels','pair','answer','kind'} & task.keys():
                raise ValueError('Unblinded independent task')
    print('30 questions, 15 cross-checks per engineer,',len({x['policy'] for x in cases}),
          'source editions,',sum(len(x['qrels']) for x in cases),'candidate references checked')
    print('Structural checks only. Reviewers still decide relevance and completeness.')

def status():
    tasks=r.tasks()['gold']
    a,b,lead=[r.records(role,'gold') for role in ('A','B','Lead')]
    paired=a.keys() & b.keys()
    if not lead.keys()<=paired or not (a.keys()|b.keys())<=tasks.keys():
        raise ValueError('Review identifiers or pairing do not match the current pack')
    print('PolicyLens 6.4 |',r.live.snap,'| regression pack',r.VERSION)
    for role,labels in [('A',a),('B',b),('Lead',lead)]:
        todo=[k for k in tasks if k not in labels and (role!='Lead' or k in paired)]
        print(role, len(labels),'/ 30 sealed | Next available', next(iter(todo),'none'))
    print('Paired',len(paired),'| Awaiting adjudication',len(paired)-len(lead))
    if len(paired)==30:
        print('Answerability',kappa([(a[i]['decision'],b[i]['decision']) for i in tasks]))
        print('Common candidates',kappa([(a[i]['grades'][j],b[i]['grades'][j]) for i in tasks for j in tasks[i]['qrels']]))
    if len(lead)==30:
        print('Run bash ops/v62_validate.sh gold and check the private adjudicated export.')
    else:
        print('Gold release pending independent reviews and Lead adjudication.')

if __name__=='__main__':
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('command',choices=['backup','audit','status'],default='status',nargs='?')
    command=cli.parse_args().command
    load_pack()
    {'audit':audit,'status':status,'backup':backup}[command]()
