"""Local reproducibility checks. Only the frozen development labels are used."""
import argparse
import json
from pathlib import Path

from eval.v62_dataset import ROOT, load_pack
from eval.v62_rank import METHODS, fingerprint, rank, save, select
from eval.v62_regression import catalogue, ranking, require, safety, validate_cases


def replay(folder, cases, stamp, name):
    # A partial run is only reusable under the same pack and code fingerprint.
    out = folder / (name + '.json')
    data = json.loads(out.read_text()) if out.exists() else {}
    require(not data or data['fingerprint'] == stamp, 'Changed inputs. Choose a fresh output directory.')
    rows = data.get('rows', {})
    for key, case in cases.items():
        if key in rows:
            continue
        if case['kind'] == 'negative':
            rows[key] = safety(case, {})
        else:
            rows[key] = rank(case)
        save(out, dict(fingerprint=stamp, rows=rows))
        print(name, len(rows), '/', len(cases), flush=True)
    require(set(rows) == set(cases), 'Incomplete replay')


def summarize(folder, cases, selected, stamp):
    # The scorer runs in the existing isolated ranx environment.
    from eval.v62_score import score
    from corpus import read
    left, right = [json.loads((folder / (name + '.json')).read_text()) for name in ('first', 'repeat')]
    require(left == right and left['fingerprint'] == stamp, 'Fresh replays differ or are out of date.')
    raw = left['rows']
    require(set(raw) == set(cases), 'Incomplete replay')
    old = {r['id']:r for r in json.loads((ROOT / 'draft-ranks.json').read_text())}
    require(set(old) == {c['id'] for c, _ in selected}, 'Different prior draft questions')
    family = {r['policy']:r['family'] for r in read('eval/v2/questions.jsonl')}
    baseline, current, rows = {}, {}, []
    unchanged = dict.fromkeys(METHODS, 0)
    for case, grades in selected:
        key = case['id']
        require(old[key]['grades'] == grades and old[key]['policy'] == case['policy'], 'Prior scope changed')
        for method in METHODS:
            unchanged[method] += int(old[key]['rankings'][method] == raw[key][method])
        rows.append(dict(id=key, family=family[case['policy']], grades=grades, rankings=raw[key]))
        baseline[key] = ranking(raw[key]['fixed'], grades)
        current[key] = ranking(raw[key]['bge'], grades)
    safety_rows = {k:raw[k] for k,c in cases.items() if c['kind']=='negative'}
    current.update(safety_rows)
    require(len(rows)==24 and len(safety_rows)==6, 'Invalid trial sizes')
    report = dict(snapshot=ROOT.name, split='draft', labels='provisional', fingerprint=stamp,
                  repeat_verified=True, n=len(rows), family_clusters=len({r['family'] for r in rows}),
                  safety_checks=len(safety_rows), safe=sum(r['safe'] for r in safety_rows.values()),
                  identical_to_previous=unchanged, results=score(rows))
    catalogue(cases, current, folder / 'FAILURES-draft.csv', baseline)
    (folder / 'draft-scores.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print('Reproduced', len(raw), 'development cases. Identical prior rankings:', unchanged)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['first', 'repeat', 'score'])
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    pack = load_pack()
    cases = validate_cases(pack['gold'], ROOT.name)
    selected = select(pack, 'draft')
    # Include safety cases and their router in the replay identity.
    stamp = fingerprint([cases, *(Path(p).read_text() for p in
        ('agent/routing.py', 'agent/assistant.py', 'eval/v64_replay.py', 'eval/v62_regression.py'))])
    if args.mode == 'score':
        summarize(args.folder, cases, selected, stamp)
    else:
        replay(args.folder, cases, stamp, args.mode)
