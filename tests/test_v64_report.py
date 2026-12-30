"""Portable aggregate checks. No local corpus, GPU or private keys required."""
import json
from pathlib import Path
import unittest

from eval.v64_load import compare, metrics
from eval.v64_depth import compare_depths


def trial(n, duration=20):
    rows = [dict(id=str(j), output=str(j), ms=duration, hybrid=1, restrictions=1, queue=0, rerank=0)
            for j in range(n)]
    return dict(samples=rows, metrics=dict(requests=n, failures=0, seconds=n/5))


class LoadChecks(unittest.TestCase):
    def test_percentile_and_incomplete_samples(self):
        sample = trial(100)
        sample['samples'][98]['ms'] = 99
        sample['samples'][99]['ms'] = 321
        self.assertEqual(metrics(sample)['p99_ms'],99)
        sample['metrics']['seconds'] = float('nan')
        with self.assertRaises(ValueError):
            metrics(sample)
        sample['metrics']['seconds'] = 20
        sample['samples'].pop()
        with self.assertRaises(ValueError):
            metrics(sample)

    def test_misses_do_not_borrow_hit_timings(self):
        data = dict(snapshot='fixture', users=3, target_rps=5, seed=62, stagger=False, runs={})
        for method,n in [('hybrid',175),('bge',36)]:
            data['runs'][method+'_startup'] = trial(1,2000)
            data['runs'][method+'_miss'] = trial(n,100 if method=='bge' else 50)
            repeat = trial(300)
            for j, row in enumerate(repeat['samples']):
                row['id'] = row['output'] = str(j%n)
            data['runs'][method+'_repeat'] = repeat
        before = json.loads(json.dumps(data))
        status = compare(before,data)['comparison']
        self.assertTrue(status['hybrid']['meets_target'])
        self.assertFalse(status['bge']['meets_target'])
        data['runs']['hybrid_miss']['samples'][0]['output'] = 'different'
        with self.assertRaises(ValueError):
            compare(before,data)

    def test_depth_comparison_requires_the_same_queries(self):
        original = dict(snapshot='fixture',users=3,target_rps=5,seed=62,stagger=False,
                        workload='depth',depth=10,runs=dict(bge_startup=trial(1),bge_miss=trial(36)))
        original['runs']['bge_startup']['samples'][0]['id'] = 'initial'
        shorter = json.loads(json.dumps(original))
        shorter['depth'] = 3
        sample = shorter['runs']['bge_miss']['samples'][4]
        sample['output'] = 'different'
        self.assertEqual(compare_depths(original,shorter)['unchanged'],35)
        sample['id'] = 'unknown'
        with self.assertRaises(ValueError):
            compare_depths(original,shorter)

    def test_checked_in_reports_share_snapshot(self):
        folder = Path('docs/v6.4')
        load, quality, study = [json.loads((folder/name).read_text()) for name in
                                ('load.json','draft-scores.json','validation.json')]
        self.assertEqual(len({r['snapshot'] for r in (load,quality,study)}),1)
        self.assertEqual(quality['labels'],'provisional')
        self.assertTrue(quality['repeat_verified'])
        self.assertEqual(quality['n']+quality['safety_checks'],30)
        self.assertEqual(study['split'],'validation')
        self.assertEqual(len(study['fusion_grid']),27)
        for method in ('hybrid','bge'):
            sample = load['current'][method+'_miss']
            expected = sample['p99_ms']<load['threshold_ms'] and sample['rps']>=load['target_rps']
            self.assertEqual(load['comparison'][method]['meets_target'],expected)
            self.assertEqual(load['comparison'][method]['identical'],sample['requests'])
