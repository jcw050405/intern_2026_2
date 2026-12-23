"""Approved units/scores/controller checks without native task episodes."""
import unittest
import numpy as np
import research_spec as r


class ResearchSpecTests(unittest.TestCase):
    def test_mass_and_geometry_profiles(self):
        p=r.object_profile('squishy')
        self.assertEqual(p['dimensions_xyz_m'],[.045,.045,.045])
        self.assertAlmostEqual(p['mass_kg'],.13275)
        self.assertTrue(r.object_profile('silicone_doll')['box_approximation'])
        self.assertEqual(r.object_profile('wood')['role'],'robustness_only')

    def test_uniform_material_sampling_respects_approved_bounds(self):
        a=r.sample_properties(16,seed=42)
        self.assertEqual(a.shape,(16,3))
        self.assertTrue(np.all(a >= [.01,.3,.1]))
        self.assertTrue(np.all(a <= [.2,1.,1.]))
        np.testing.assert_array_equal(a,r.sample_properties(16,seed=42))

    def test_uniform_stiffness_domain_respects_latest_collection_range(self):
        values=r.sample_properties(128,seed=42)
        self.assertTrue(np.any(values[:,1]<.5))
        self.assertTrue(np.any(values[:,1]<.4))
        self.assertTrue(np.all(values[:,1]>=.3))

    def test_calibration_accepts_latest_lower_bound_without_task_physics(self):
        from material_calibration import calibrate
        from unittest.mock import patch
        from pathlib import Path
        import tempfile
        # Synthetic fit checks the range gate only, not material validity.
        with tempfile.TemporaryDirectory() as tmp,patch('material_calibration.compression_trial',return_value={
                'young_pa':10000.,'keff_N_mm':.3}) as trial:
            result=calibrate('squishy',.3,Path(tmp)/'range_check',mass_kg=.08)
            self.assertEqual(result['status'],'virtual_calibrated')
            self.assertEqual(trial.call_count,1)

    def test_scores_use_measured_shape_and_mm_position(self):
        self.assertEqual(r.shape_score(.10),1.)
        self.assertLess(r.shape_score(.20),r.shape_score(.15))
        self.assertAlmostEqual(r.lift_score(.5,.10),.5*r.lift_shape_score(.10))
        self.assertAlmostEqual(r.push_score(.005), (1+np.exp(-2.5))/2)
        self.assertEqual(r.push_score(0.,fallen=True),0.)
        self.assertEqual(r.insertion_score(.0075,.10),.5)
        self.assertEqual(r.insertion_score(.020,.10),1.)
        self.assertEqual(r.insertion_score(.020,.10,fully_out=True),0.)

    def test_force_controller_closes_on_underforce_and_opens_on_overforce(self):
        c=r.NormalForceServo(1.,definition='per_finger',speed_limit=.01)
        self.assertLess(c.update(.04,[.2,.2],.001),.04)
        self.assertGreater(c.update(.04,[2.,2.],.001),.04)
        self.assertEqual(r.force_measure([.6,.6],'sum'),1.2)
        self.assertEqual(r.force_measure([.6,.6],'per_finger'),.6)

    def test_approved_grip_command_is_bilateral_sum(self):
        from pathlib import Path
        import json
        config=json.loads((Path(__file__).parent/'config/research_b3_b5.json').read_text())
        self.assertEqual(config['execution']['force_definition'],'sum')
        controller=r.NormalForceServo(1.2,'sum')
        self.assertEqual(controller.update(.04,[.6,.6],.001),.04)
        self.assertLess(controller.update(.04,[.2,.2],.001),.04)

    def test_grasp_settling_uses_actual_bilateral_sum_not_elapsed_time(self):
        self.assertFalse(r.grip_target_reached(1.2,[.47,.41]))
        self.assertTrue(r.grip_target_reached(1.2,[.58,.58]))
        self.assertFalse(r.grip_target_reached(1.2,[0.,1.2]))

    def test_research_runner_rejects_per_finger_action_convention(self):
        from research_tasks import run
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'not_started'
            with self.assertRaisesRegex(ValueError,'bilateral sum'):
                run('lift',out,force_definition='per_finger')
            self.assertFalse(out.exists())

    def test_passive_viewer_cleanup_joins_native_owner_thread(self):
        import threading
        from viewer_lifecycle import finish_passive_viewer
        before=set(threading.enumerate());stop=threading.Event()
        worker=threading.Thread(target=stop.wait,name='test (_launch_internal)',daemon=True);worker.start()
        class Handle:
            def close(self):stop.set()
        finish_passive_viewer(Handle(),before)
        self.assertFalse(worker.is_alive())

    def test_acceleration_profile_has_zero_endpoint_speed_and_distance(self):
        t,z,v,a=r.vertical_profile(.05,.1,.02,.0005)
        self.assertEqual(z[0],0.)
        self.assertAlmostEqual(z[-1],.05)
        self.assertAlmostEqual(v[0],0.)
        self.assertAlmostEqual(v[-1],0.)
        self.assertLessEqual(np.max(np.abs(a)),.1+1e-12)
        self.assertTrue(np.all(np.diff(z)>=-1e-12))

    def test_three_research_actions_and_new_ranges(self):
        r.validate_action('push',{'speed_m_s':.05,'height_ratio':.8,'lateral_offset_ratio':-.15})
        with self.assertRaises(ValueError):
            r.validate_action('push',{'speed_m_s':.02,'height_ratio':.901,'lateral_offset_ratio':0})
        with self.assertRaises(ValueError):
            r.validate_action('insertion',{'grip_force_N':1.,'height_ratio':.95,'tilt_deg':0})

    def test_aborted_or_unmeasured_failure_does_not_invent_zero_score(self):
        from research_tasks import stop_outcome
        self.assertEqual(stop_outcome('viewer_closed')['status'],'aborted')
        self.assertEqual(stop_outcome('geometry_blocked_insert')['status'],'geometry_blocked')
        self.assertIsNone(stop_outcome('bilateral_contact_lost_transport')['J'])

    def test_failed_calibration_keeps_failure_report_and_curve(self):
        from material_calibration import compression_trial
        from unittest.mock import patch
        from pathlib import Path
        import tempfile,json
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'trial'
            with patch('material_calibration.mujoco.mj_step',side_effect=FloatingPointError('injected')):
                with self.assertRaises(FloatingPointError):compression_trial(r.object_profile('squishy'),10000,out)
            self.assertTrue((out/'curve.csv').exists())
            self.assertEqual(json.loads((out/'failure.json').read_text())['status'],'numerical_invalid')

    def test_compiled_profiles_apply_total_mass_and_actual_dimensions(self):
        from research_tasks import scene_settings
        from build_piper_scene import build_scene,DEFAULT_ROBOT
        from pathlib import Path
        import tempfile,json,mujoco
        for name in ['squishy','silicone_doll','wood']:
            profile=r.object_profile(name);properties={'mass_kg':profile['mass_kg'],'keff_N_mm':.5,'mu_table':.7}
            # Synthetic calibration metadata here tests config wiring only; no
            # claim that the supplied Young's modulus is physically calibrated.
            cal={'status':'virtual_calibrated','profile':profile,'target_keff_N_mm':.5,'keff_N_mm':.5,'young_pa':10000.}
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp);settings=scene_settings(profile,cal,properties,.0005);(p/'scene.json').write_text(json.dumps(settings))
                m=mujoco.MjModel.from_xml_path(str(build_scene(DEFAULT_ROBOT,p/'scene.json',p/'scene.xml')))
                self.assertAlmostEqual(float(m.body_mass[m.flex_vertbodyid].sum()),profile['mass_kg'])
                d=mujoco.MjData(m);mujoco.mj_forward(m,d)
                np.testing.assert_allclose(np.ptp(d.flexvert_xpos,axis=0),profile['dimensions_xyz_m'],atol=1e-12)

if __name__=='__main__':unittest.main()
