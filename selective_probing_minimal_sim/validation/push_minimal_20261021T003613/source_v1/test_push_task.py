"""Fast contracts; no full physics episode is executed here."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from push_task import PushEvents, validate_config, run_push_task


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


if __name__=='__main__':unittest.main()
