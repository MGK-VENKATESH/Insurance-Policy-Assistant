"""Generate private source and task ledgers. Never overwrite an existing human entry."""
import csv
import json
import os
from pathlib import Path
from eval.v62_dataset import ROOT,load_pack
import live_corpus as live

def write_once(name,rows):
    target=ROOT/name
    if target.exists():
        print('Preserved',target)
        return
    with target.open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),'rows prepared',target)

def main():
    profile=Path('docs/v6.2')
    counts=json.loads((profile/'DATA-COUNTS.json').read_text())
    if counts['snapshot']!=live.snap:
        raise ValueError('Use a profile for the active snapshot')
    with (profile/'PROFILE.csv').open() as stream:
        inventory={row['id']:row for row in csv.DictReader(stream)}
    if inventory.keys()!=live.policies.keys():
        raise ValueError('Manifest and profile do not match')
    cases=load_pack()['gold']
    source=[]
    for key,row in inventory.items():
        source.append(dict(edition=key,issuer=row['insurer_id'],document=row['source'],uin=row['uin'],
            version=row['version'],retrieved=row['retrieved'],effective_date=row['effective_date'],
            regression_ids=' '.join(c['id'] for c in cases if c['policy']==key),
            terms_checked_on='',permitted_scope='',verified_date='',verified_uin='',evidence='',reviewed_by=''))
    pairs=[]
    for entry in counts['review_pairs']:
        a,b=[inventory[entry[s]] for s in ('left','right')]
        pairs.append(dict(**entry,issuer_a=a['insurer_id'],issuer_b=b['insurer_id'],
                       uin_a=a['uin'],uin_b=b['uin'],pages_a=a['pages'],pages_b=b['pages'],
                       sha256_equal=a['sha256']==b['sha256'],differences='',decision='',evidence='',reviewed_by=''))
    write_once('source-checks.csv',source)
    write_once('similar-editions.csv',pairs)
    write_once('pair-work.csv',[dict(id=c['id'],proposed_owner='retrieval' if c['proposed_check_by']=='agentic' else 'agentic',
               proposed_check_by=c['proposed_check_by'],actual_author='',cross_checked_by='',date='',issue_or_revision='',evidence='') for c in cases])

if __name__=='__main__':
    os.umask(0o077)
    main()
