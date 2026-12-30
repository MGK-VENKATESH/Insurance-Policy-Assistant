"""Reconcile the three source registers without promoting guesses to the active edition."""
from collections import Counter
import csv
import json
import os
from pathlib import Path
import sqlite3
from contextlib import closing
from ingest.provenance62 import read_manifest, require, sha


def register(path):
    with Path(path).open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    records = {r['id']: r for r in rows}
    require(len(records) == len(rows), 'Repeated register entry')
    return records


def audit():
    snapshot, rows = read_manifest()
    active = register('docs/upgrade/active.csv')
    profile = register('docs/v6.2/PROFILE.csv')
    previous = json.loads(Path('docs/v6.2/DATA-COUNTS.json').read_text())
    require(set(active) == set(profile) == {r['id'] for r in rows} and
            previous['snapshot'] == snapshot, 'Different release or edition set')
    pairs = previous['review_pairs']
    similar = Counter(p[key] for p in pairs for key in ('left','right'))
    require(set(similar) <= set(active), 'Unknown pair member')
    fields = ('source','retrieved','sha256','issuer','uin','version','effective_date','pages','units','kind')
    private = Path('.runtime/v65') / snapshot
    private.mkdir(parents=True, exist_ok=True)
    out, discrepancies = [], []
    db = Path('data/v62') / snapshot / 'elements.sqlite'
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as con:
        require(con.execute('SELECT snapshot FROM release').fetchall()==[(snapshot,)], 'Stale elements')
        for row in rows:
            p = row['id']
            for field in fields:
                k = 'insurer_id' if field == 'issuer' else field
                require(active[p][k] == profile[p][k] == ('' if row[k] is None else str(row[k])),
                        'Source register mismatch '+p+' '+k)
            require(sha(Path(row['file']).read_bytes()) == row['sha256'], 'Changed PDF '+p)
            require(active[p]['tables'] == str(row['tables']), 'Table manifest differs '+p)
            totals = con.execute("SELECT page,count(*) FROM elements WHERE kind='table' AND policy=? GROUP BY page",(p,)).fetchall()
            tables = sum(n for _,n in totals)
            missing = [k for k in ('retrieved','uin','version','effective_date') if not row[k]]
            gaps = con.execute("SELECT count(*) FROM spans WHERE policy=? AND coalesce(section,'')=''",(p,)).fetchone()[0]
            require(gaps==int(profile[p]['unheaded_units']), 'Section count mismatch '+p)
            if tables != row['tables']:
                import pymupdf
                pages = json.loads((Path('data')/snapshot/(p+'.json')).read_text())['pages']
                with pymupdf.open(row['file']) as doc:
                    # A detector can mistake a ruled form or illustration for a table.
                    # Compare fresh PDF geometry and grid values. Keep semantic review open.
                    for page in doc:
                        saved = pages[page.number]['tables']
                        fresh = page.find_tables(strategy='lines_strict').tables
                        same = len(saved)==len(fresh) and all(
                            t.extract()==old['rows'] and max(abs(a-b) for a,b in zip(t.bbox,old['box']))<1
                            for t,old in zip(fresh,saved))
                        if saved or fresh:
                            discrepancies.append(dict(id=p,page=page.number+1,manifest_total=row['tables'],
                                indexed=len(saved),redetected=len(fresh),same_grid_and_box=same))
            out.append(dict(id=p,issuer=row['insurer_id'],missing=','.join(missing),
                            unheaded=gaps,review_pairs=similar[p],tables_manifest=row['tables'],
                            grids=tables,rights='private study' if row['insurer_id'] in ('star','ergo')
                            else 'verify edition before release'))
        # Local work list contains only IDs and source spans. Do not invent section names.
        tmp = private/'unheaded.part'
        with tmp.open('w',newline='') as file:
            writer = csv.writer(file)
            writer.writerow(['id','page','start','end'])
            writer.writerows(con.execute("SELECT id,page,start,end FROM spans WHERE coalesce(section,'')='' ORDER BY policy,page,start"))
        tmp.replace(private/'unheaded.csv')
    dest = Path('docs/v6.5')
    with (dest/'source-register.csv').open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=list(out[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    report = dict(detector='lines_strict',snapshot=snapshot,verified=len(out),missing=Counter(k for r in out for k in r['missing'].split(',') if k),
                  undated=[r['id'] for r in out if 'retrieved' in r['missing']],similar_pairs=len(pairs),
                  unheaded=sum(r['unheaded'] for r in out),grids=sum(r['grids'] for r in out),
                  discrepancies=discrepancies)
    (dest/'inventory.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__ == '__main__':
    os.umask(0o077)
    audit()
