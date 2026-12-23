"""Fast contracts; no full physics episode is executed here."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from push_task import PushEvents, validate_config, run_push_task
from push_observation import PushObserver


class PushTests(unittest.TestCase):
    def test_no_contact_is_physical_failure_not_execution_error(self):
        e=PushEvents();e.observe(1.,'approach',0,0)
        self.assertEqual(e.finish()['engineering_result'],'contact_not_found')
        self.assertIsNone(e.finish()['research_success'])

    def test_other_robot_contact_prevents_false_release(self):
        e=PushEvents();e.observe(1.,'approach',2,0);e.observe(2.,'release',0,1)
        self.assertIsNone(e.release_s)
        self.assertEqual(e.finish()['engineering_result'],'release_not_observed')

    def test_release_clock_and_recontact_invalidate_measurement(self):
        e=PushEvents();e.observe(1.,'approach',1,0);e.observe(2.,'release',0,0)
        e.observe(2.1,'post_release',1,0);e.observe(2.2,'post_release',0,0)
        self.assertEqual(e.release_s,2.)
        self.assertFalse(e.finish()['post_release_valid'])
        self.assertEqual(e.finish()['engineering_result'],'release_recontacted')

    def test_early_contact_loss_is_not_late_retract_release(self):
        e=PushEvents();e.observe(1.,'approach',1,0);e.observe(1.5,'push',0,0)
        self.assertEqual(e.release_s,1.5)
        self.assertEqual(e.finish()['engineering_result'],'push_contact_lost')

    def test_completed_observation_is_not_approved_success(self):
        e=PushEvents();e.observe(1.,'approach',1,0);e.observe(2.,'release',0,0);e.observe(2.3,'post_release',0,0)
        self.assertTrue(e.finish()['post_release_valid'])
        self.assertEqual(e.finish()['engineering_result'],'observation_completed')
        self.assertIsNone(e.finish()['Q_pos'])

    def test_invalid_config_fails_before_creating_directory(self):
        for dt in [0.,.001,float('nan')]:
            with self.assertRaises(ValueError):validate_config({'timestep_s':dt})

    def test_initialization_failure_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch('push_task.sha256',side_effect=OSError('injected provenance failure')):
                s=run_push_task(Path(tmp)/'run')
            self.assertEqual(s['status'],'execution_error')
            self.assertEqual(json.loads((Path(tmp)/'run/summary.json').read_text())['status'],'execution_error')

    def test_fixed_development_goal_and_observation_cannot_silently_change(self):
        config=json.loads((Path(__file__).parent/'config/push_task_development.json').read_text())
        for field,value in [('target_translation_m',.01),('post_release_observation_s',.0001)]:
            with self.subTest(field=field),self.assertRaises(ValueError):validate_config({**config,field:value})

    def test_warning_classification_precedes_invalid_force_recording(self):
        real=PushObserver.detailed
        def detailed(observer,d,state,*args,**kwargs):
            if state['warning_total']:raise ValueError('injected invalid warned force serialization')
            return real(observer,d,state,*args,**kwargs)
        def fake_step(m,d):
            d.time+=m.opt.timestep;d.warning.number[0]=1
        with tempfile.TemporaryDirectory() as tmp:
            with patch('push_task.mujoco.mj_step',side_effect=fake_step),patch.object(PushObserver,'detailed',detailed):
                s=run_push_task(Path(tmp)/'warning')
            self.assertEqual(s['status'],'numerical_invalid')


if __name__=='__main__':unittest.main()
