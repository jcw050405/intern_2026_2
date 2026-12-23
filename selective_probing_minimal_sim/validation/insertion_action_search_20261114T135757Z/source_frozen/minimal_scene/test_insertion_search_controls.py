"""Validation-only controls; all checks avoid task stepping."""
import unittest
import numpy as np
import research_spec as spec


class InsertionSearchControlsTests(unittest.TestCase):
    def action(self, height=.7, force=3., tilt=0.):
        return dict(grip_force_N=force,height_ratio=height,tilt_deg=tilt)

    def test_force_above_six_is_rejected_for_regular_actions(self):
        spec.validate_action('insertion',self.action(force=6.))
        with self.assertRaises(ValueError):spec.validate_action('insertion',self.action(force=6.01))

    def test_search_height_is_opt_in_and_does_not_expand_normal_domain(self):
        for height in (1.,1.05,1.1,1.2):
            with self.assertRaises(ValueError):spec.validate_action('insertion',self.action(height))
            self.assertEqual(spec.validate_insertion_path_search('insertion',self.action(height),
                dict(mode='height_descent_search',descent_scale=.6)),(.6,True))
        self.assertEqual(spec.validate_insertion_path_search('insertion',self.action()),(1.,False))

    def test_override_cannot_escape_bounds_or_apply_to_other_tasks(self):
        override=dict(mode='height_descent_search',descent_scale=.8)
        for action in (self.action(.49),self.action(1.201),self.action(force=6.1),self.action(tilt=15.1)):
            with self.assertRaises(ValueError):spec.validate_insertion_path_search('insertion',action,override)
        for scale in (0.,.5,1.2,float('nan'),True):
            with self.assertRaises(ValueError):spec.validate_insertion_path_search('insertion',self.action(),dict(override,descent_scale=scale))
        for bad in ({},dict(override,mode='other'),dict(override,extra=True)):
            with self.assertRaises(ValueError):spec.validate_insertion_path_search('insertion',self.action(),bad)
        with self.assertRaises(ValueError):spec.validate_insertion_path_search('lift',{},override)

    def test_executor_freezes_row_override_and_rejects_invalid_before_calibration(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from collect_saltelli import EpisodeExecutor
        base=json.loads((Path(__file__).parent/'config/research_b3_b5.json').read_text())
        row=dict(sample_id='search-test',task='insertion',
                 columns=['mass_kg','keff_N_mm','mu_table','grip_force_N','height_ratio','tilt_deg'],
                 values=[.1,.8,.5,6.,1.2,0.],
                 insertion_path_search=dict(mode='height_descent_search',descent_scale=.4))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'base_config.json').write_text(json.dumps(base))
            executor=EpisodeExecutor(root)
            with patch('material_calibration.calibrate',side_effect=RuntimeError('stop before physics')):
                with self.assertRaisesRegex(RuntimeError,'stop before physics'):executor(row)
            frozen=json.loads((root/'inputs/search-test.json').read_text())
            self.assertEqual(frozen['insertion_path_search'],row['insertion_path_search'])
            bad=dict(row,sample_id='bad',task='lift')
            with patch('material_calibration.calibrate',side_effect=AssertionError('must validate first')):
                with self.assertRaises(ValueError):executor(bad)
            self.assertFalse((root/'inputs/bad.json').exists())

    def test_descent_scales_exact_negative_nominal_and_preserves_xy(self):
        for scale,expected_z in ((1.,.11),(.8,.128),(.6,.146),(.4,.164)):
            plan=spec.insertion_descent_plan([.4,.2,.2],-.09,scale)
            np.testing.assert_allclose(plan['target_world_m'],[.4,.2,expected_z],rtol=0,atol=1e-15)
            self.assertEqual(plan['evaluation_target_depth_m'],.015)
            self.assertEqual(plan['baseline_signed_descent_m'],-.09)
            self.assertEqual(plan['commanded_signed_descent_m'],-.09*scale)
        old=np.array([.4,.2,.2])+[0,0,-.09]
        np.testing.assert_array_equal(spec.insertion_descent_plan([.4,.2,.2],-.09)['target_world_m'],old)
        for baseline in (0.,.01,float('nan')):
            with self.assertRaises(ValueError):spec.insertion_descent_plan([.4,.2,.2],baseline,.8)


if __name__=='__main__':unittest.main()
