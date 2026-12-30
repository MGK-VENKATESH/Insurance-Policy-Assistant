"""Pair two Locust depth trials. Differing BGE budgets may give different hits."""
import argparse
import json
from pathlib import Path
from eval.v64_load import fingerprints, metrics


def compare_depths(before, after):
    settings = ('snapshot', 'users', 'target_rps', 'seed', 'stagger','workload')
    if before.get('workload')!='depth' or any(before[k]!=after[k] for k in settings):
        raise ValueError('Run two matched depth trials')
    if before['depth']==after['depth']:
        raise ValueError('Choose two different candidate depths')
    report = {k:after[k] for k in settings}
    report['methods'] = {}
    groups = []
    for trial in (before, after):
        cold = trial['runs']['bge_startup']
        misses = trial['runs']['bge_miss']
        if len(cold['samples'])!=1 or len(misses['samples'])!=36:
            raise ValueError('Truncated depth run')
        first, rest = fingerprints(cold), fingerprints(misses)
        if set(first) & set(rest):
            raise ValueError('A startup query was measured twice')
        groups.append((first,rest))
        report['methods']['bge'+str(trial['depth'])] = dict(
            startup_ms=metrics(cold)['p50_ms'], **metrics(misses))
    (first, a), (second, b) = groups
    if set(a)!=set(b) or set(first)!=set(second):
        raise ValueError('Mismatched sample IDs')
    # A changed top-five ordering is expected when the candidate depth changes.
    # It cannot be interpreted as a correctness judgment.
    report.update(unchanged=sum(a[k]==b[k] for k in a), n=len(a))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('trials', nargs=2, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    report = compare_depths(*(json.loads(p.read_text()) for p in args.trials))
    if report['snapshot']!=Path('data/active').read_text().strip():
        raise SystemExit('Wrong snapshot')
    with args.output.open('x') as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write('\n')
    print(report)
