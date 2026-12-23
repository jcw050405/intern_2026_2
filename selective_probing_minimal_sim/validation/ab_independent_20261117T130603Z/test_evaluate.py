import unittest
import tempfile
from pathlib import Path
import numpy as np
import evaluate as e


class EvaluationTests(unittest.TestCase):
    def test_design_is_reproducible_and_includes_declared_boundaries(self):
        rows=e.scenarios(2026111703)
        self.assertEqual(len(rows),98)
        self.assertEqual(rows,e.scenarios(2026111703))
        x=np.array([r['unit_properties'] for r in rows])
        self.assertEqual(len(np.unique(x,axis=0)),98)
        self.assertTrue(np.all((x>=0)&(x<=1)))
        self.assertEqual(sum(r['stratum']=='uniform' for r in rows),84)
        self.assertEqual(sum(r['stratum']=='boundary' for r in rows),14)
        self.assertTrue(np.any(x==0) and np.any(x==1))

    def test_repeated_null_guard_resets_only_with_valid_score(self):
        state={}
        row=dict(task='push',condition='C2',sample_id='a')
        self.assertFalse(e.update_guard(state,row,dict(J=None)))
        self.assertFalse(e.update_guard(state,row,dict(J=None)))
        self.assertFalse(e.update_guard(state,row,dict(J=0.)))
        self.assertEqual(state['push_C2']['consecutive_null'],0)
        for _ in range(2):self.assertFalse(e.update_guard(state,row,dict(J=None)))
        self.assertTrue(e.update_guard(state,row,dict(J=None)))
        self.assertFalse(e.update_guard(state,dict(row,condition='C1'),dict(J=None)))

    def test_only_push_null_is_imputed_pending_is_never_zero(self):
        self.assertEqual(e.analysis_score('push',None,True),(0.,True))
        self.assertEqual(e.analysis_score('lift',None,True),(None,False))
        self.assertEqual(e.analysis_score('push',None,False),(None,False))
        self.assertEqual(e.analysis_score('lift',0.,True),(0.,False))
        self.assertEqual(e.analysis_score('push',.4,True),(.4,False))

    def test_evaluation_wrapper_is_frozen_and_mutation_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for name in ('evaluate.py','test_evaluate.py','PLAN.md'):(folder/name).write_text('original')
            e.seal_sources(folder)
            e.verify_evaluation_source(folder)
            (folder/'evaluate.py').write_text('changed')
            with self.assertRaises(RuntimeError):e.verify_evaluation_source(folder)


if __name__=='__main__':unittest.main()
