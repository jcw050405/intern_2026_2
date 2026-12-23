"""Small kinematic regressions; no physics episode or altered joint limits."""
from pathlib import Path
import unittest
import json
import numpy as np
import mujoco
from grasp_insertion_geometry import solve_pose,rotation_vector


class RecoveryIKTests(unittest.TestCase):
    def test_reachable_recorded_insertion_transport_goal(self):
        p=Path(__file__).resolve().parents[1]/'validation/zero_home_validation_20261104/insertion'
        m=mujoco.MjModel.from_xml_path(str(p/'scene.xml'))
        with np.load(p/'trajectory.npz') as a:
            seed=a['qpos'][-1,:6].copy();origin=a['wrist_pos'][-1];R0=a['wrist_R'][-1];center=a['center'][-1]
        fixture=json.loads((p/'action.json').read_text())['fixture']
        target=origin+np.r_[np.asarray(fixture['mouth_world_m'])[:2]-center[:2],0]
        R=np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
        from grasp_insertion_geometry import task_pose_segment
        segment=task_pose_segment(m,seed,origin,R0,target,R,.045,'transport')
        q=np.asarray(segment['items'][-1]['q'])
        self.assertTrue(np.all((q>=m.jnt_range[:6,0])&(q<=m.jnt_range[:6,1])))
        d=mujoco.MjData(m);d.qpos[:6]=q;mujoco.mj_fwdPosition(m,d)
        body=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
        self.assertLess(np.linalg.norm(d.xpos[body]-target),2e-5)
        self.assertLess(np.linalg.norm(rotation_vector(R@d.xmat[body].reshape(3,3).T)),1e-5)

    def test_approved_slot_ratio(self):
        from research_spec import insertion_slot_width
        self.assertAlmostEqual(insertion_slot_width(.045),.04275)


if __name__=='__main__':unittest.main()
