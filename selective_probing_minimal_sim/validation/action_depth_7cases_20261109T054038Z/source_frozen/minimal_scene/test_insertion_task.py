"""Fast state and failure contracts; no physics episodes."""
import unittest,json,tempfile
from pathlib import Path
from unittest.mock import patch
from insertion_task import InsertionEvents,validate_config,run_insertion

class InsertionTests(unittest.TestCase):
    def test_depth_outside_opening_is_not_target(self):
        e=InsertionEvents(.015)
        e.observe(1,'insert',.020,None,2,0)
        self.assertIsNone(e.target_s)
    def test_raw_depth_does_not_assign_research_success(self):
        e=InsertionEvents(.015);e.observe(1,'insert',.020,.016,2,0)
        self.assertEqual(e.finish()['inside_leading_target_crossing_s'],1)
        self.assertIsNone(e.finish()['research_success'])
    def test_fixture_robot_collision_has_distinct_reason(self):
        e=InsertionEvents(.015)
        self.assertEqual(e.observe(1,'insert',.01,.01,2,1),'robot_fixture_interference_raw')
    def test_loss_does_not_restart_grasp(self):
        e=InsertionEvents(.015);e.observe(1,'grasp_settle',-.01,-.01,2,0)
        self.assertEqual(e.observe(2,'transfer_up',-.01,-.01,0,0),'tool_contact_absent_raw')
        self.assertEqual(e.finish()['contact_absent_first_s'],2)
    def test_protocol_numbers_not_silently_changed(self):
        c=json.loads((Path(__file__).parent/'config/insertion_development.json').read_text())
        for field,value in [('target_depth_m',.02),('insertion_speed_m_s',.02),('closing_gap_speed_m_s',.007),('timestep_s',.001)]:
            with self.subTest(field=field),self.assertRaises(ValueError):validate_config({**c,field:value})
    def test_setup_failure_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch('insertion_task.sha256',side_effect=OSError('provenance failure')):
                s=run_insertion(Path(tmp)/'run')
            self.assertEqual(s['status'],'execution_error')
            self.assertTrue((Path(tmp)/'run/summary.json').exists())


class FailureRecordingTests(unittest.TestCase):
    def test_nonfinite_clock_keeps_numerical_failure_summary(self):
        import numpy as np
        def bad_step(m,d):d.time=float('nan')
        with tempfile.TemporaryDirectory() as tmp,patch('insertion_task.mujoco.mj_step',side_effect=bad_step):
            s=run_insertion(Path(tmp)/'clock')
            self.assertEqual(s['status'],'numerical_invalid')
            self.assertIsNone(s['simulated_seconds'])
            self.assertEqual(json.loads((Path(tmp)/'clock/summary.json').read_text())['status'],'numerical_invalid')
    def test_final_archive_error_does_not_erase_summary(self):
        import numpy as np
        real=np.savez_compressed;calls=[]
        def save(path,*args,**kwargs):
            calls.append(str(path))
            if str(path).endswith('final_state.npz'):raise OSError('archive injection')
            return real(path,*args,**kwargs)
        def warning(m,d):d.time+=m.opt.timestep;d.warning.number[0]=1
        with tempfile.TemporaryDirectory() as tmp,patch('insertion_task.mujoco.mj_step',side_effect=warning),patch('insertion_task.np.savez_compressed',side_effect=save):
            s=run_insertion(Path(tmp)/'archive')
            self.assertEqual(s['status'],'numerical_invalid')
            self.assertIn('archive injection',s['state_archive_error'])
            self.assertTrue((Path(tmp)/'archive/summary.json').exists())

if __name__=='__main__':unittest.main()
