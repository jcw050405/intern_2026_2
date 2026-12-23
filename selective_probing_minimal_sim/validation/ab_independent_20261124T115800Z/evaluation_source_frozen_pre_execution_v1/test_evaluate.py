import unittest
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


if __name__=='__main__':unittest.main()
