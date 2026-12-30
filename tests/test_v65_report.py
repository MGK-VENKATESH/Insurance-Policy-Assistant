"""Run without a corpus or a reviewer store on hosted CI."""
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from eval.v65_load import compare
from eval.v65_report import update


def synthetic():
    runs = {}
    for method in ('tiny','hybrid'):
        for kind,count in [('startup',1),('miss',175),('repeat',300)]:
            values = [dict(id=i%175,output=str(i%175),facets='check',ms=10.,queue=0.,rerank=1.,
                           hybrid=2.,restrictions=1.) for i in range(count)]
            runs[method+'_'+kind] = dict(samples=values,metrics=dict(requests=count,seconds=count/5,failures=0))
    return dict(runs=runs,snapshot='test',users=3,target_rps=5,depth=3,seed=62,workload='tiny',stagger=False)


class V65Checks(TestCase):
    def test_miss_repeat_scope_and_facet_drift(self):
        a=synthetic()
        b=dict(deepcopy(a),batch=True)
        self.assertTrue(compare(a,b)['comparisons']['tiny']['meets_warm_target'])
        for stage,field in [('tiny_miss','output'),('tiny_repeat','output'),('hybrid_miss','facets')]:
            bad=deepcopy(b)
            bad['runs'][stage]['samples'][0][field]='changed'
            with self.assertRaises(ValueError):
                compare(a,bad)
        with self.assertRaises(ValueError):
            compare(a,dict(b,depth=5))

    def test_release_inputs_and_documentation(self):
        update(True)
        schema=json.loads(Path('docs/openapi.json').read_text())
        config=json.loads(Path('config/v65.json').read_text())
        self.assertEqual(schema['info']['version'],config['version'])
        self.assertIn('/api/v6/room-rent',schema['paths'])
        settings=schema['components']['schemas']['SearchV6']['properties']
        self.assertEqual(settings['reranker']['default'],'bge')
        self.assertFalse(settings['rerank']['default'])
        self.assertEqual(settings['rerank_depth']['default'],10)
        self.assertIn(config['retrieval']['fast_revision'],Path('ops/v65_model.sh').read_text())
        sparse=json.loads(Path('docs/v6.5/sparse.json').read_text())
        self.assertEqual(sparse['snapshot'],config['snapshot'])
        self.assertEqual(sparse['n'],44)
