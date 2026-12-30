"""Generate only the measured README block. Portable checks need no private files."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

START = '<!-- measured-v65 -->'
END = '<!-- end-measured-v65 -->'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    return json.loads(Path(name).read_text())


def scorecard():
    cfg = read('config/v65.json')
    active = read('config/current.json')
    load, quality, inventory, baseline = [read('docs/v6.5/'+name+'.json')
                                          for name in ('load','quality','inventory','baseline')]
    require(all(x['snapshot']==cfg['snapshot'] for x in (active,load,quality,inventory,baseline)), 'Stale snapshot')
    require(active['k']==cfg['retrieval']['rrf_k'] and active['depth']==cfg['retrieval']['depth'], 'RRF drift')
    require(baseline['commit']==cfg['baseline_tag'] and baseline['counts']['requests']==30 and
            baseline['baseline_sha256']==hashlib.sha256(Path('config/baseline.yaml').read_bytes()).hexdigest(),
            'Missing or changed tagged baseline')
    require(quality['labels']=='provisional' and quality['validation']['positive']==44 and
            quality['draft']['positive']==24 and quality['draft']['queries']==30,'Wrong trial size or labels')
    require(load['depth']==cfg['retrieval']['fast_depth'] and load['users']==cfg['local_load']['users']
            and load['target_rps']==cfg['local_load']['target_rps'] and not load['stagger']
            and load['threshold_ms']==cfg['local_load']['p99_below_ms'],'Wrong workload')
    for stage in ('serial','batched'):
        for method in ('tiny','hybrid'):
            for phase,n in [('startup',1),('miss',175),('repeat',300)]:
                r=load[stage][method+'_'+phase]
                require(r['requests']==n and r['failures']==0 and r['rps']>0 and
                        0<=r['p50_ms']<=r['p95_ms']<=r['p99_ms'] and math.isfinite(r['p99_ms']),'Invalid measurements')
    for section,n in [('distinct_tiny',238),('bge10',36)]:
        row=load[section]['miss']
        require(row['requests']==n and row['failures']==0 and row['rps']>0 and
                0<=row['p50_ms']<=row['p95_ms']<=row['p99_ms'] and math.isfinite(row['p99_ms']),'Invalid stress trial')
    with Path('docs/v6.5/source-register.csv').open() as stream:
        sources = list(csv.DictReader(stream))
    require(len(sources)==len({r['id'] for r in sources})==inventory['verified'] and
            sum(int(r['unheaded']) for r in sources)==inventory['unheaded'],'Incomplete register')
    paired = read('docs/v6.5/paired.json')
    require(paired['n']==quality['draft']['positive'] and paired['snapshot']==cfg['snapshot'] and
            paired['labels']=='provisional' and paired['tagged_commit']==baseline['commit'], 'Stale paired report')
    for key in ('hybrid','tiny3','bge10'):
        for metric in ('ndcg10','mrr10'):
            require(abs(paired['results'][key][metric]-quality['draft']['methods'][key][metric])<1e-6,'Scoring drift')
    workflow = Path('.github/workflows/check.yml').read_text()
    for key in ('validator_variable','required_status'):
        require(cfg['private_ci'][key] in workflow,'Missing private validator check')
    lines = ['## V6.5 measured results', '',
             f"Snapshot {cfg['snapshot']} · {inventory['verified']} PDF hashes verified · provisional labels",
             '', '| Method | Validation NDCG@10 | Validation MRR@10 | Draft NDCG@10 | Draft MRR@10 |',
             '|---|---:|---:|---:|---:|']
    tagged = paired['results']['tagged']
    lines.append(f"| Tagged baseline (up to 5) | — | — | {tagged['ndcg10']:.4f} | {tagged['mrr10']:.4f} |")
    for key,name in [('hybrid','Hybrid'),('tiny3','TinyBERT top 3'),('bge10','BGE top 10')]:
        scores=[]
        for trial in ('validation','draft'):
            row=quality[trial]['methods'][key]
            scores.extend([row['ndcg10'],row['mrr10']])
        require(all(0<=s<=1 for s in scores),'Invalid retrieval score')
        lines.append('| '+name+' | '+' | '.join(f'{s:.4f}' for s in scores)+' |')
    lines += ['', 'Validation covers 44 questions. Draft results cover 24 answerable cases. '
              f"The current router matched {quality['draft']['safe']} of 6 expected safety actions.", '',
              '| Prepared retrieval | Requests | req/s | p50 ms | p95 ms | p99 ms | Failures |',
              '|---|---:|---:|---:|---:|---:|---:|']
    batched=load['batched']
    for label,row in [('TinyBERT new',batched['tiny_miss']),('TinyBERT repeat',batched['tiny_repeat']),
                      ('Hybrid new',batched['hybrid_miss']),('Hybrid repeat',batched['hybrid_repeat']),
                      ('TinyBERT distinct editions',load['distinct_tiny']['miss']),('BGE top 10 new',load['bge10']['miss'])]:
        lines.append('| '+label+' | '+' | '.join(str(row[k]) for k in
                     ('requests','rps','p50_ms','p95_ms','p99_ms','failures'))+' |')
    lines.extend(['',f"First TinyBERT request took {batched['tiny_startup']['p50_ms']} ms. "
                  'Three concurrent clients targeted five requests per second. Hybrid ran second and could reuse embeddings. '
                  'Timings exclude generation. Independent judgments, cold-start and full BGE acceptance remain open.',
                  '', '[Load report](docs/v6.5/load.json) · [Quality trials](docs/v6.5/quality.json) · '
                  '[Tagged baseline](docs/v6.5/baseline.json) · [Paired analysis](docs/v6.5/paired.json) · [Failure catalogue](docs/v6.5/FAILURES-draft.csv)'])
    return '\n'.join(lines)


def update(check):
    path = Path('README.md')
    text = path.read_text()
    require(text.count(START)==text.count(END)==1 and text.index(START)<text.index(END),'Missing scorecard markers')
    rendered = text.split(START)[0]+START+'\n'+scorecard()+'\n'+END+text.split(END)[1]
    if check:
        require(rendered==text,'Run python -m eval.v65_report to refresh the measured section')
    else:
        path.write_text(rendered)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--check',action='store_true')
    update(cli.parse_args().check)
