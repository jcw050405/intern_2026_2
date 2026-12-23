"""Fixed-level exploratory scope; no MuJoCo stepping in these tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import research_spec as spec


class FixedStiffnessProbeTests(unittest.TestCase):
    probe = {'mode': 'fixed_keff_15cases_v1'}
    actions = [(6., .5, -15.), (4.5, .7, 0.), (3., .9, 15.)]

    def action(self, triple):
        return dict(zip(('grip_force_N', 'height_ratio', 'tilt_deg'), triple))

    def test_approved_bounds_and_default_calibration_remain_unchanged(self):
        self.assertEqual(spec.PROPERTY_BOUNDS[1].tolist(), [.3, 1.])
        spec.validate_calibration_target(.3)
        spec.validate_calibration_target(1.)
        for k in (.299, .2, .1, .05):
            with self.assertRaises(ValueError):spec.validate_calibration_target(k)

    def test_only_five_explicit_calibration_levels_are_enabled(self):
        for k in (.4, .3, .2, .1, .05):spec.validate_calibration_target(k, exploratory=True)
        for k in (.049, .07, .5, float('nan')):
            with self.assertRaises(ValueError):spec.validate_calibration_target(k, exploratory=True)

    def test_all_fifteen_scope_combinations_are_accepted(self):
        for k in (.4, .3, .2, .1, .05):
            for a in self.actions:
                self.assertTrue(spec.validate_fixed_stiffness_probe('insertion',
                    dict(mass_kg=.18, keff_N_mm=k, mu_table=.9), self.action(a), self.probe, .6))

    def test_exploratory_scope_cannot_leak_to_other_tasks_or_settings(self):
        p=dict(mass_kg=.18,keff_N_mm=.2,mu_table=.9);a=self.action(self.actions[0])
        for task,props,action,probe,scale in [
            ('lift',p,a,self.probe,.6),('insertion',dict(p,mass_kg=.19),a,self.probe,.6),
            ('insertion',dict(p,mu_table=.8),a,self.probe,.6),('insertion',p,dict(a,grip_force_N=5.),self.probe,.6),
            ('insertion',p,a,{'mode':'unknown'},.6),('insertion',p,a,self.probe,.8),('insertion',p,a,None,.6)]:
            with self.assertRaises(ValueError):spec.validate_fixed_stiffness_probe(task,props,action,probe,scale)

    def test_executor_persists_probe_and_forwards_calibration_opt_in(self):
        from collect_saltelli import EpisodeExecutor
        base=json.loads((Path(__file__).parent/'config/research_b3_b5.json').read_text())
        row=dict(sample_id='K2_A1',task='insertion',columns=['mass_kg','keff_N_mm','mu_table','grip_force_N','height_ratio','tilt_deg'],
                 values=[.18,.3,.9,6.,.5,-15.],fixed_stiffness_probe=self.probe,
                 insertion_path_search={'mode':'height_descent_search','descent_scale':.6})
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'base_config.json').write_text(json.dumps(base))
            with patch('material_calibration.calibrate',side_effect=RuntimeError('before physics')) as cal:
                with self.assertRaisesRegex(RuntimeError,'before physics'):EpisodeExecutor(root)(row)
            self.assertTrue(cal.call_args.kwargs['exploratory'])
            self.assertEqual(json.loads((root/'inputs/K2_A1.json').read_text())['fixed_stiffness_probe'],self.probe)


if __name__ == '__main__':unittest.main()
