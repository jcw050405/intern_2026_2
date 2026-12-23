"""Initial-pose capture tests: FK only, never integrate physics."""
import tempfile
from pathlib import Path
import unittest
import numpy as np
from build_piper_scene import DEFAULT_ROBOT


class PoseCaptureTests(unittest.TestCase):
    def test_default_is_model_qpos0_not_home_keyframe(self):
        import initial_pose_capture as capture
        m,d=capture.load_state(DEFAULT_ROBOT/'scene.xml')
        np.testing.assert_array_equal(d.qpos,m.qpos0)
        np.testing.assert_array_equal(d.qpos[:6],np.zeros(6))
        _,home=capture.load_state(DEFAULT_ROBOT/'scene.xml','home')
        self.assertGreater(np.linalg.norm(d.qpos[:6]-home.qpos[:6]),1.)

    def test_saved_actual_pose_and_ctrl_are_distinct_and_never_overwritten(self):
        import initial_pose_capture as capture
        scene=DEFAULT_ROBOT/'scene.xml';m,d=capture.load_state(scene)
        d.qpos[0]=.1;d.ctrl[0]=0.
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'pose.json'
            saved=capture.save_pose(output,scene,m,d,'model_default')
            self.assertEqual(saved['arm_qpos_rad'][0],.1)
            self.assertEqual(saved['ctrl'][0],0.)
            self.assertFalse(saved['task_initial_pose_approved'])
            with self.assertRaises(FileExistsError):capture.save_pose(output,scene,m,d,'model_default')


if __name__=='__main__':unittest.main()
