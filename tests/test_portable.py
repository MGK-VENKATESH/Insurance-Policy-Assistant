"""Checks requiring neither the private corpus nor a model server."""
import unittest
from agent.telemetry import summary
from agent.qualifiers import annotate
from retrieval.fusion import fuse
from eval.v5.validate import agreement,graph_metrics

class Portable(unittest.TestCase):
    def test_fusion(self):
        ids,s=fuse([[1,2,3],[2,1,4]],20)
        self.assertEqual(set(ids[:2]),{1,2})
        self.assertAlmostEqual(s[2],1/21+1/22)
    def test_privacy(self):
        t=summary(dict(question='CANARY',prompt='CANARY',ms=12,ranking=['CANARY'],stages={'CANARY':1,'retrieval':3}))
        self.assertNotIn('CANARY',str(t))
    def test_restriction(self):
        e={'id':'a','text':'Dental implants are excluded.','tags':['exclusion']}
        a=annotate('One benefit [1]',[{'id':'x'},e],[e])
        self.assertIn('Dental implants are excluded.” [2]',a)
        self.assertNotIn(e['text'],annotate('A',[],[e]))
    def test_kappa(self):
        self.assertEqual(agreement({'a':'0','b':'1'},{'a':'0','b':'1'})['kappa'],1)
        self.assertRaises(ValueError,agreement,{'i':''},{'i':''})
    def test_graph(self):
        g=graph_metrics({'s':['COVERS','EXCLUDES']},[dict(id='s',rel='COVERS')])
        self.assertEqual(g['recall'],.5)
        self.assertRaises(ValueError,graph_metrics,{'s':None},[])
