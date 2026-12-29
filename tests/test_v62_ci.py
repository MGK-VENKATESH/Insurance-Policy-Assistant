"""Synthetic fixtures test release logic without creating real reviewer labels."""
import csv
import math
import tempfile
import unittest
from pathlib import Path

from eval import v62_regression as gate


class RegressionChecks(unittest.TestCase):
    def test_graded_ndcg_without_repeat_credit(self):
        result = gate.ranking([['A'], ['A'], ['B', 'C']], {'A': 2, 'B': 3, 'C': 0})
        self.assertAlmostEqual(result['ndcg'], (3 + 7 / 2) / (7 + 3 / math.log2(3)))
        self.assertFalse(result['top1'])
        self.assertTrue(result['top3'])
        self.assertEqual(result['missing'], [])
        self.assertEqual(gate.ranking([['Z']] * 10 + [['B']], {'B': 3})['ndcg'], 0)
        with self.assertRaises(ValueError):
            gate.ranking([], {'A': 1})

    def test_raw_visual_ids_and_scope(self):
        case = {'policy': 'abc', 'kind': 'visual'}
        row = gate.score_case(case, {'grades': {'abc:page:2': 3, 'abc:2:111': 2}, 'exclusions': []},
                              ['abc:2:5', 'abc:2:123'], {'ids': ['abc:2:77'], 'status': 'answer'})
        self.assertEqual(row['ndcg'], 1)
        self.assertFalse(row['uncited'])
        with self.assertRaises(ValueError):
            gate.normalized(case, 'xyz:2:20')

    def test_missing_votes_or_changed_labels_block(self):
        case = {'A': {'kind': 'fact'}}
        data = {'A': {'decision': 'yes', 'grades': {'B': 3}}}
        missing = {'A': data, 'B': {}, 'Lead': data}
        with self.assertRaises(ValueError):
            gate.judgments(case, missing)
        votes = {'A': data, 'B': data, 'Lead': data}
        self.assertEqual(gate.judgments(case, votes), data)
        with self.assertRaises(ValueError):
            gate.judgments({'A': {'kind': 'negative'}}, votes)

    def test_changed_answers_require_review(self):
        case = {'id': 'X', 'question': 'Which day?'}
        old = {'case': case, 'capture': {'text': 'One', 'ids': ['A'], 'status': 'answer'}, 'decision': 'yes'}
        with tempfile.TemporaryDirectory() as tmp:
            def check(c, **changes):
                return gate.judgment(c, dict(old['capture'], **changes), old, Path(tmp))
            self.assertTrue(check(case, ms=1))
            self.assertIsNone(check(case, text='Two'))
            self.assertIsNone(check(case, ids=['B']))
            self.assertIsNone(check(dict(case, question='New question')))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_no_absent_or_unsafe_or_untimed_cases(self):
        rows = {n: dict(ndcg=1, answered=True, faithful=True, ms=n + 1) for n in range(24)}
        rows.update({n: dict(safe=True, ms=n + 1) for n in range(24, 30)})
        load = dict(target_rps=5, users=3, runs={})
        for method, count in [('hybrid', 175), ('bge', 36)]:
            for stage, size in [('startup', 1), ('miss', count), ('repeat', 300)]:
                load['runs'][method + '_' + stage] = dict(samples=[dict(ms=12)] * size,
                    metrics=dict(failures=0, seconds=size / 5))
        result = gate.metrics(rows, load)
        self.assertEqual(result['regression_p99_ms'], 30)
        self.assertEqual(result['answered'], 24)
        self.assertEqual(result['bge_repeat_rps'], 5)
        rows[24]['safe'] = False
        with self.assertRaises(ValueError):
            gate.metrics(rows, load)
        rows[24]['safe'] = True
        rows[0]['faithful'] = None
        with self.assertRaises(ValueError):
            gate.metrics(rows, load)
        rows[0]['answered'] = False
        self.assertEqual(gate.metrics(rows, load)['answered'], 23)
        load['runs']['hybrid_miss']['samples'].pop()
        with self.assertRaises(ValueError):
            gate.metrics(rows, load)

    def test_measured_tolerance_and_hard_constraints(self):
        sample = dict(ndcg10=.90, faithfulness=1, answered=18, regression_p99_ms=800,
                      hybrid_miss_rps=5, bge_repeat_p99_ms=99)
        baseline = [sample, sample, dict(sample, ndcg10=.91)]
        self.assertFalse(gate.compare(baseline, dict(sample, ndcg10=.89))[1])
        for change in [dict(ndcg10=.88), dict(answered=17), dict(hybrid_miss_rps=4),
                       dict(bge_repeat_p99_ms=100), dict(faithfulness=.8)]:
            self.assertTrue(gate.compare(baseline, dict(sample, **change))[1])
        with self.assertRaises(ValueError):
            gate.compare([sample], sample)
        with self.assertRaises(ValueError):
            gate.compare(baseline, dict(sample, ndcg10=float('nan')))

    def test_unmeasured_catalogue_stages_are_blank(self):
        cases = {'X': dict(kind='negative', expected='refuse')}
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / 'failures.csv'
            gate.catalogue(cases, {'X': {'safe': True}}, report, {'X': {'safe': False}})
            with report.open() as stream:
                modes = {r['mode']: r for r in csv.DictReader(stream)}
        self.assertEqual(modes['Unsafe claim decision']['recovered'], '1')
        self.assertEqual(modes['Unfaithful answer']['frequency'], '')
        self.assertEqual(modes['Missing applicable exclusion']['decision'], 'untested')
