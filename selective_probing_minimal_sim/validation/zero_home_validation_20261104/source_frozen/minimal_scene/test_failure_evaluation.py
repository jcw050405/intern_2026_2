"""Termination/scoring contracts. Clock-only engine doubles; no physics episodes."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import research_tasks as tasks
import research_spec as spec

class FailureEvaluationTests(unittest.TestCase):
    def test_only_safe_physical_failures_continue_observation(self):
        for reason in ['bilateral_contact_lost_rise','grip_force_target_not_settled','contact_not_found','outside_aperture_before_insert','height_tracking_travel_limit']:
            self.assertTrue(tasks.can_observe_failure(reason))
        for reason in ['robot_environment_contact','geometry_blocked_insert','release_not_observed','viewer_closed','unknown']:
            self.assertFalse(tasks.can_observe_failure(reason))

    def test_failure_scores_require_valid_state_and_actual_evaluation(self):
        self.assertIsNone(tasks.observed_failure_score('lift',dict(numerically_valid=False,evaluation_complete=True,hold_fraction=1.,compression=0.)))
        self.assertIsNone(tasks.observed_failure_score('push',dict(numerically_valid=True,evaluation_complete=False,position_error_m=0.,fallen=False)))

    def test_contact_failure_does_not_overwrite_approved_observation_score(self):
        common=dict(numerically_valid=True,evaluation_complete=True,compression=.1)
        self.assertEqual(tasks.observed_failure_score('lift',dict(common,hold_fraction=.5)),.5)
        self.assertEqual(tasks.observed_failure_score('insertion',dict(common,depth_m=.0075,fully_out=False)),.5)
        score=tasks.observed_failure_score('push',dict(common,position_error_m=.07,fallen=False))
        self.assertGreater(score,0.)
        self.assertLess(score,1e-12)
        self.assertEqual(tasks.observed_failure_score('push',dict(common,position_error_m=0.,fallen=True)),0.)

    def config(self,root):
        # Synthetic material metadata tests control flow only, never calibration.
        c=json.loads(tasks.DEFAULT_CONFIG.read_text());c['properties']['mass_kg']=.08
        profile=spec.object_profile('squishy');profile['mass_kg']=.08
        cal=root/'calibration.json';cal.write_text(json.dumps(dict(status='virtual_calibrated',profile=profile,target_keff_N_mm=.5,keff_N_mm=.5,young_pa=10000.)))
        c['calibration']=str(cal);cfg=root/'config.json';cfg.write_text(json.dumps(c));return cfg

    def test_contact_loss_is_recorded_and_observed_before_lift_zero_score(self):
        sent=False
        def clock_only(model,data):
            nonlocal sent
            if not sent and data.time>=.5-1e-12:
                sent=True;raise tasks.PhysicalStop('bilateral_contact_lost_rise')
            data.time+=model.opt.timestep
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);config=self.config(root)
            with patch('research_tasks.mujoco.mj_step',side_effect=clock_only):
                result=tasks.run('lift',root/'episode',config)
            self.assertEqual(result['status'],'completed_physical_failure')
            self.assertEqual(result['J'],0.)
            self.assertTrue(result['score_valid'])
            self.assertTrue(result['numerically_valid'])
            self.assertTrue(result['evaluation_complete'])
            self.assertAlmostEqual(result['failure_observation_seconds'],4.)
            self.assertEqual(result['failure_reason'],'bilateral_contact_lost_rise')
            self.assertTrue((root/'episode/trajectory.npz').exists())

    def test_safety_stop_is_not_forced_to_an_evaluation_or_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);config=self.config(root)
            with patch('research_tasks.mujoco.mj_step',side_effect=tasks.PhysicalStop('robot_environment_contact')):
                result=tasks.run('lift',root/'episode',config)
            self.assertIsNone(result['J'])
            self.assertFalse(result['evaluation_complete'])
            self.assertFalse(result['score_valid'])

    def test_numerical_error_remains_unscored_with_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);config=self.config(root)
            with patch('research_tasks.mujoco.mj_step',side_effect=FloatingPointError('injected invalid state')):
                result=tasks.run('lift',root/'episode',config)
            self.assertEqual(result['status'],'numerical_invalid')
            self.assertIsNone(result['J'])
            self.assertFalse(result['numerically_valid'])
            self.assertFalse(result['score_valid'])
            self.assertTrue((root/'episode/numerical_diagnostics.json').exists())

    def test_numerical_error_during_failure_observation_invalidates_score(self):
        sent=False
        def clock_only(model,data):
            nonlocal sent
            if data.time>=.5-1e-12:
                if not sent:
                    sent=True;raise tasks.PhysicalStop('bilateral_contact_lost_rise')
                raise FloatingPointError('injected failure-observation invalidity')
            data.time+=model.opt.timestep
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);config=self.config(root)
            with patch('research_tasks.mujoco.mj_step',side_effect=clock_only):
                result=tasks.run('lift',root/'episode',config)
            self.assertEqual(result['status'],'numerical_invalid')
            self.assertIsNone(result['J'])
            self.assertFalse(result['evaluation_complete'])
            self.assertFalse(result['score_valid'])
            self.assertEqual(result['failure_reason'],'bilateral_contact_lost_rise')

    def test_inverted_mesh_is_invalid_even_with_finite_state_and_no_warning(self):
        from sim_observation import FlexObserver
        original=FlexObserver.detailed
        def inverted(*args,**kwargs):
            row,arrays,contacts=original(*args,**kwargs)
            row['inverted_tetrahedra']=1;row['volume_ratio_min']=-.01
            return row,arrays,contacts
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);config=self.config(root)
            with patch('sim_observation.FlexObserver.detailed',side_effect=inverted,autospec=True),patch('research_tasks.mujoco.mj_step',side_effect=AssertionError('invalid mesh must not advance')):
                result=tasks.run('lift',root/'episode',config)
            self.assertEqual(result['status'],'numerical_invalid')
            self.assertIsNone(result['J'])
            diagnostics=json.loads((root/'episode/numerical_diagnostics.json').read_text())
            self.assertTrue(diagnostics['qpos_finite'])
            self.assertEqual(sum(diagnostics['warning_counters']),0)
            self.assertEqual(diagnostics['last_recorded_metrics']['inverted_tetrahedra'],1)

if __name__=='__main__':unittest.main()
