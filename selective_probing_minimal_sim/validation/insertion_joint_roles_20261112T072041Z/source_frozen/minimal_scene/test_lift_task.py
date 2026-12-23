"""Fast event and artifact contracts; no development episodes are run here."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from lift_task import LiftEvents, validate_config, run_lift
from episode_log import EpisodeLog


class LiftTests(unittest.TestCase):
    def test_missed_target_and_late_crossing_are_not_success(self):
        e=LiftEvents(.05)
        e.observe(1.,.049,'rise',True)
        e.observe(2.,.051,'observe_failure',True)
        self.assertIsNone(e.target_in_rise_s)
        self.assertEqual(e.finish()['engineering_result'],'target_not_reached')
        self.assertEqual(e.finish()['late_target_crossing_s'],2.)
        self.assertIsNone(e.finish()['research_success'])

    def test_hold_loss_and_contact_intervals_remain_separate(self):
        e=LiftEvents(.05)
        e.observe(1.,.05,'rise',True)
        e.observe(1.1,.049,'hold',True)
        e.observe(1.2,.049,'hold',False)
        e.observe(1.3,.051,'hold',True)
        r=e.finish()
        self.assertEqual(r['engineering_result'],'height_not_maintained_raw')
        self.assertEqual(r['bilateral_contact_absence_intervals'],[[1.2,1.3]])
        self.assertIsNone(r['grasp_loss_confirmed'])

    def test_raw_hold_is_not_a_research_score(self):
        e=LiftEvents(.05);e.observe(1.,.051,'rise',True);e.observe(5.,.051,'hold',True)
        self.assertEqual(e.finish()['engineering_result'],'target_held_raw')
        self.assertIsNone(e.finish()['J_Lift'])

    def test_invalid_config_rejected_before_output(self):
        for dt in [0.,float('nan'),.001]:
            with self.assertRaises(ValueError):validate_config({'timestep_s':dt})

    def test_numerical_failure_is_saved_without_physical_failure_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch('lift_task.build_scene',side_effect=FloatingPointError('injected numerical failure')):
                r=run_lift(Path(tmp)/'failed')
            self.assertEqual(r['status'],'numerical_invalid')
            self.assertEqual(r['engineering_result'],'numerical_invalid')
            self.assertIsNone(r['research_success'])
            self.assertTrue((Path(tmp)/'failed/summary.json').exists())
            self.assertEqual(r['steps'],0)

    def test_provenance_failure_is_recorded_and_closes_handles(self):
        acquired=[]
        def acquire(path):
            log=EpisodeLog(path);acquired.append(log)
            for f in [log.events,log.metrics,log.contacts]:self.addCleanup(f.close)
            return log
        with tempfile.TemporaryDirectory() as tmp:
            with patch('lift_task.EpisodeLog',side_effect=acquire),patch('lift_task.sha256',side_effect=OSError('injected unavailable provenance')):
                r=run_lift(Path(tmp)/'failed')
            self.assertEqual(r['status'],'execution_error')
            self.assertTrue((Path(tmp)/'failed/summary.json').exists())
            self.assertTrue(all(f.closed for f in [acquired[0].events,acquired[0].metrics,acquired[0].contacts]))

    def test_log_refuses_existing_folder_and_roundtrips(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'run';log=EpisodeLog(p)
            log.write_json('config.json',{'task':'Lift'})
            log.event({'type':'phase','phase':'rise','time_s':1.})
            log.frame({'time_s':1.,'height_m':.05},{'qpos':np.array([1.,2.])})
            log.close({'status':'completed'})
            self.assertEqual(json.loads((p/'summary.json').read_text())['status'],'completed')
            np.testing.assert_array_equal(np.load(p/'trajectory.npz')['qpos'],[[1.,2.]])
            self.assertEqual(len((p/'events.jsonl').read_text().splitlines()),1)
            with self.assertRaises(FileExistsError):EpisodeLog(p)


if __name__=='__main__':unittest.main()
