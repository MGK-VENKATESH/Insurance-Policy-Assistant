"""Match the complete ordered responses across fresh single and batched processes."""
import argparse
import json
from pathlib import Path
from eval.v64_load import metrics, fingerprints


def compare(before, after):
    fields = ('snapshot','users','target_rps','seed','stagger','depth','workload')
    if any(before[k]!=after[k] for k in fields) or after['workload']!='tiny':
        raise ValueError('Workloads differ')
    if before.get('batch',False) or after.get('batch') is not True:
        raise ValueError('Expected serial then batched runs')
    if (after['users'],after['target_rps'],after['seed'],after['stagger']) != (3,5,62,False):
        raise ValueError('Unexpected Locust plan')
    result = dict(**{k:after[k] for k in fields},threshold_ms=100,serial={},batched={},comparisons={})
    for method in ('tiny','hybrid'):
        for stage,n in [('startup',1),('miss',175),('repeat',300)]:
            key = method+'_'+stage
            for data, label in ((before,'serial'),(after,'batched')):
                trial = data['runs'][key]
                summary = metrics(trial)
                if summary['requests']!=n:
                    raise ValueError('Wrong sample count')
                result[label][key] = summary
                if stage=='repeat':
                    expected = fingerprints(data['runs'][method+'_miss'])
                    if any(expected.get(r['id'])!=r['output'] for r in trial['samples']):
                        raise ValueError('Inconsistent response on cache hit')
            if stage!='repeat' and fingerprints(before['runs'][key])!=fingerprints(after['runs'][key]):
                raise ValueError('Batching changed results for '+key)
        m = result['batched'][method+'_miss']
        result['comparisons'][method] = dict(identical_misses=m['requests'],
             meets_warm_target=m['p99_ms'] < result['threshold_ms'] and m['rps']>=after['target_rps'])
    for stage in ('startup','miss'):
        tiny, hybrid = [after['runs'][m+'_'+stage] for m in ('tiny','hybrid')]
        def facets(run):
            return {r['id']:r['facets'] for r in run['samples']}
        if facets(tiny)!=facets(hybrid):
            raise ValueError('Restriction drift between rerankers')
        if stage=='miss':
            base = fingerprints(hybrid)
            result['changed_by_reranking'] = sum(base[i]!=v for i,v in fingerprints(tiny).items())
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('serial',type=Path)
    cli.add_argument('batched',type=Path)
    cli.add_argument('--wide',type=Path,required=True)
    cli.add_argument('--bge',type=Path,required=True)
    args=cli.parse_args()
    report=compare(*(json.loads((p/'load.json').read_text()) for p in (args.serial,args.batched)))
    if Path('data/active').read_text().strip()!=report['snapshot']:
        raise SystemExit('Wrong release')
    wide = json.loads((args.wide/'load.json').read_text())
    if (wide['workload']!='distinct_tiny' or not wide['batch'] or wide['seed']!=64 or
            any(wide[k]!=report[k] for k in ('snapshot','users','target_rps','stagger','depth'))):
        raise SystemExit('Different wide test conditions')
    first, rest = wide['runs']['wide_startup'],wide['runs']['wide_miss']
    if (len(fingerprints(first))!=1 or set(fingerprints(first)) & set(fingerprints(rest)) or
            len(fingerprints(rest))!=wide['editions']-1):
        raise SystemExit('Repeated or missing editions')
    report['distinct_tiny'] = dict(first=metrics(first),miss=metrics(rest))
    bge=json.loads((args.bge/'load.json').read_text())
    if (bge['workload']!='depth' or bge['depth']!=10 or not bge['batch'] or
            any(bge[k]!=report[k] for k in ('snapshot','users','seed','target_rps','stagger'))):
        raise SystemExit('Different BGE conditions')
    compared = json.loads((args.batched/'load.json').read_text())['runs']['tiny_miss']
    reference = {r['id']:r['facets'] for r in compared['samples']}
    probe=bge['runs']['bge_miss']
    if len(fingerprints(probe))!=36 or any(reference[r['id']]!=r['facets'] for r in probe['samples']):
        raise SystemExit('Inconsistent BGE test')
    report['bge10'] = dict(first=metrics(bge['runs']['bge_startup']),miss=metrics(probe))
    Path('docs/v6.5/load.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['comparisons'])
