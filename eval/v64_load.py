"""Compare fresh Locust runs, publishing only aggregated retrieval timings."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean


def metrics(run):
    rows = run['samples']
    seconds = run['metrics']['seconds']
    if not rows or not math.isfinite(seconds) or seconds <= 0 or len(rows) != run['metrics']['requests']:
        raise ValueError('Incomplete sample set')
    if run['metrics']['failures'] or any('failure' in x for x in rows):
        raise ValueError('Investigate failed responses before reporting results')
    durations = sorted(x['ms'] for x in rows)
    if any(not math.isfinite(ms) or ms < 0 for ms in durations):
        raise ValueError('Invalid duration')
    result = dict(requests=len(rows), failures=0, rps=round(len(rows)/seconds, 3))
    for p in (50, 95, 99):
        result[f'p{p}_ms'] = durations[math.ceil(p*len(rows)/100)-1]
    for stage in ('hybrid', 'queue', 'rerank', 'restrictions'):
        values = [s[stage] for s in rows]
        if any(not math.isfinite(x) or x < 0 for x in values):
            raise ValueError('Invalid stage timing: '+stage)
        result[f'mean_{stage}_ms'] = round(mean(values), 3)
    return result


def fingerprints(run):
    outputs = {}
    for row in run['samples']:
        if not row.get('output') or row['id'] in outputs:
            raise ValueError('Missing fingerprint or duplicate miss')
        outputs[row['id']] = row['output']
    return outputs


def compare(before, after):
    settings = ('snapshot', 'users', 'target_rps', 'seed', 'stagger')
    if any(before[k] != after[k] for k in settings):
        raise ValueError('Mismatched workload or snapshot')
    report = {k:after[k] for k in settings}
    report.update(threshold_ms=100, baseline={}, current={}, comparison={})
    for method, count in [('hybrid', 175), ('bge', 36)]:
        for stage, n in [('startup', 1), ('miss', count), ('repeat', 300)]:
            name = f'{method}_{stage}'
            run = after['runs'][name]
            result = metrics(run)
            if result['requests'] != n:
                raise ValueError('Unexpected sample count: '+name)
            report['current'][name] = result
            if stage == 'repeat':
                expected = fingerprints(after['runs'][method+'_miss'])
                if any(expected.get(row['id']) != row['output'] for row in run['samples']):
                    raise ValueError('Inconsistent cached response')
                continue
            old = before['runs'][name]
            base = metrics(old)
            report['baseline'][name] = base
            if fingerprints(old) != fingerprints(run):
                raise ValueError('Different ranked evidence or restrictions: '+name)
            if stage == 'miss':
                report['comparison'][method] = dict(
                    identical=n, p99_reduction_pct=round(100*(1-result['p99_ms']/base['p99_ms']), 2),
                    meets_target=n / run['metrics']['seconds'] >= after['target_rps'] and result['p99_ms'] < 100)
    return report


def compare_editions(before, after):
    settings = ('snapshot','users','target_rps','seed','stagger','editions','workload')
    if before.get('workload') != 'distinct_editions' or any(before[k]!=after[k] for k in settings):
        raise ValueError('Mismatched edition workload')
    report = {key:after[key] for key in settings}
    report.update(lazy={}, prepared={})
    for name,n in [('wide_startup',1), ('wide_miss',report['editions']-1)]:
        left, right = before['runs'][name], after['runs'][name]
        if len(right['samples']) != n or fingerprints(left) != fingerprints(right):
            raise ValueError('Wide response mismatch')
        report['lazy'][name] = metrics(left)
        report['prepared'][name] = metrics(right)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline', type=Path)
    parser.add_argument('current', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    before, after = [json.loads(p.read_text()) for p in (args.baseline, args.current)]
    result = compare_editions(before, after) if 'workload' in after else compare(before, after)
    if result['snapshot'] != Path('data/active').read_text().strip():
        raise SystemExit('Wrong active snapshot')
    with args.output.open('x') as target:
        json.dump(result, target, indent=2)
        target.write('\n')
    print(result.get('comparison', result.get('prepared')))
