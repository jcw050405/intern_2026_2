import unittest
from unittest.mock import patch
import tempfile
import json
from pathlib import Path
import numpy as np
import evaluate as e


class EvaluationTests(unittest.TestCase):
    def test_scenarios_and_pilot(self):
        scenes=e.scenarios(e.SEED)
        self.assertEqual(len(scenes),98)
        self.assertEqual(sum(s['stratum']=='uniform' for s in scenes),84)
        np.testing.assert_array_equal([s['unit_properties'] for s in scenes],
                                      [s['unit_properties'] for s in e.scenarios(e.SEED)])
        ids=e.pilot_ids(scenes)
        self.assertEqual(len(set(ids)),3)
        masses=[s['properties']['mass_kg'] for s in scenes if s['scenario_id'] in ids]
        self.assertLess(min(masses),.074)
        self.assertGreater(max(masses),.137)

    def test_only_approved_nulls(self):
        self.assertEqual(e.derived_score('lift',dict(J=.42)),(.42,False))
        for task in ('lift','push'):
            self.assertEqual(e.derived_score(task,dict(J=None,status='numerical_invalid',error="Observed tetrahedron inversion")),(0.,True))
        self.assertEqual(e.derived_score('push',dict(J=None,status='physical_stop',failure_reason='release_not_observed')),(0.,True))
        with self.assertRaises(ValueError):
            e.derived_score('lift',dict(J=None,status='worker_error'))
        with self.assertRaises(ValueError):
            e.derived_score('lift',dict(J=None,status='physical_stop',failure_reason='new_failure'))

    def test_info_keys_and_guard(self):
        theta=dict(mass_kg=.1,keff_N_mm=.6,mu_table=.5)
        self.assertEqual(e.estimates_for('C0',theta,'mass_kg'),{})
        self.assertEqual(e.estimates_for('C1',theta,'mu_table'),theta)
        self.assertEqual(e.estimates_for('C2',theta,'mu_table'),{'mu_table':.5})
        state={};row=dict(task='push',condition='C1',sample_id='test')
        self.assertFalse(e.update_guard(state,row,dict(J=None)))
        self.assertFalse(e.update_guard(state,row,dict(J=None)))
        self.assertFalse(e.update_guard(state,row,dict(J=0)))
        for _ in range(2):self.assertFalse(e.update_guard(state,row,dict(J=None)))
        self.assertTrue(e.update_guard(state,row,dict(J=None)))

    def test_sealed_receipt_recovery_without_episode(self):
        with tempfile.TemporaryDirectory() as temp,patch.object(e,'OUT',Path(temp)):
            p=Path(temp);(p/'rows').mkdir();(p/'worker_results').mkdir()
            row=dict(sample_id='lift_test',task='lift')
            (p/'collection_manifest.json').write_text(json.dumps(dict(source_fingerprints={})))
            ledger=p/'rows/lift_test.json'
            ledger.write_text(json.dumps(dict(sample=row,state='interrupted')))
            with self.assertRaises(RuntimeError):e.validate_finished([row],reconcile=True)
            result=dict(status='numerical_invalid',J=None,ended_at_unix=1)
            (p/'worker_results/lift_test.json').write_text(json.dumps(dict(sample=row,result=result,source_fingerprints={})))
            with self.assertRaises(RuntimeError):e.validate_finished([row],reconcile=True)
            (p/'evaluation_guard.json').write_text(json.dumps({'_accounted_sample_ids':['lift_test']}))
            with patch.object(e.collector,'validate_episode_completion') as seal:
                self.assertEqual(e.validate_finished([row],reconcile=True),1)
                self.assertTrue(seal.called)
            self.assertEqual(json.loads(ledger.read_text())['state'],'finished')

    def test_completed_pilot_is_audit_only(self):
        with tempfile.TemporaryDirectory() as temp,patch.object(e,'OUT',Path(temp)):
            p=Path(temp);(p/'rows').mkdir()
            rows=[dict(sample_id=f'lift_{i}',task='lift',pilot=True) for i in range(18)]
            for row in rows:
                (p/'rows'/(row['sample_id']+'.json')).write_text(json.dumps(dict(state='finished',result=dict(J=0,task_executed=True,input_verified=True))))
            with patch.object(e,'verify_protected'),patch.object(e,'designs',return_value=rows),patch.object(e,'validate_finished',return_value=18),patch.object(e,'initial_audit',return_value=dict(verified_triples=[{}]*6,unverified_triples=[])),patch.object(e.collector,'run_coordinator') as run:
                self.assertTrue(e.run_phase(True,resume=True))
                run.assert_not_called()
            self.assertTrue(json.loads((p/'pilot_verification.json').read_text())['passed'])

    def test_fixed_stratum_bootstrap(self):
        from analyze import bootstrap_mean_ci
        values=np.r_[np.ones(84),np.zeros(14)]
        labels=np.array(['uniform']*84+['boundary']*14)
        ci=bootstrap_mean_ci(values,labels,1)
        np.testing.assert_allclose(ci,[84/98,84/98],atol=1e-15)


if __name__=='__main__':unittest.main()
