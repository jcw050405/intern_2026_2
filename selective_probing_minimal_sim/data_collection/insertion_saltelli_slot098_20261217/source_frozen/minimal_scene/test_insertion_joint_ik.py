"""FK-only contract tests: no dynamics, replay, or task physics runs."""
from pathlib import Path
import unittest
import importlib.util
import numpy as np
import mujoco

ROOT=Path(__file__).resolve().parents[1]

class InsertionJointIKTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model=mujoco.MjModel.from_xml_path(str(ROOT/'validation/insertion_lateral_extremes20_20261112/episodes/insertion/I03_p15/scene.xml'))
        cls.body=mujoco.mj_name2id(cls.model,mujoco.mjtObj.mjOBJ_BODY,'link6')

    def planner(self):
        self.assertIsNotNone(importlib.util.find_spec('insertion_joint_ik'), 'restricted insertion joint planner is missing')
        from insertion_joint_ik import InsertionJointPlanner
        return InsertionJointPlanner(self.model,np.zeros(6))

    def fk(self,q):
        d=mujoco.MjData(self.model);d.qpos[:6]=q;mujoco.mj_fwdPosition(self.model,d)
        return d.xpos[self.body].copy(),d.xmat[self.body].reshape(3,3).copy()

    def test_zero_home_lift_preserves_pitch_fixed_joints_and_dense_continuity(self):
        planner=self.planner();p,R=self.fk(np.zeros(6));target=p+[0,0,.04]
        seg=planner.segment(np.zeros(6),target,.07,'raise')
        self.assertLess(np.linalg.norm(np.array(seg['items'][-1]['p'])-target),2e-5)
        self.check_path(seg,np.zeros(6),R)

    def check_path(self,seg,seed,R=None):
        np.testing.assert_array_equal(seg['items'][0]['q'],seed)
        previous=seed;previous_p,_=self.fk(seed)
        for item in seg['items']:
            q=np.array(item['q']);p,actual_R=self.fk(q)
            np.testing.assert_array_equal(q[[0,3]],[0,0])
            self.assertTrue(np.all(q>=self.model.jnt_range[:6,0]))
            self.assertTrue(np.all(q<=self.model.jnt_range[:6,1]))
            self.assertLessEqual(np.max(abs(q-previous)),np.deg2rad(1)+1e-10)
            self.assertLessEqual(np.linalg.norm(p-previous_p),.001+1e-10)
            np.testing.assert_allclose(p,item['p'],atol=1e-12)
            np.testing.assert_allclose(actual_R,item['R'],atol=1e-12)
            if R is not None:
                self.assertEqual(q[5],seed[5]);np.testing.assert_allclose(actual_R,R,atol=1e-5)
            previous=q;previous_p=p

    def test_tilt_changes_only_j6_then_translation_retains_tilt(self):
        planner=self.planner();seed=np.array([0,.4,-.2,0,-.2,0.]);p,_=self.fk(seed)
        seg=planner.segment(seed,p,.04,'tilt',tilt_rad=np.deg2rad(15))
        for item in seg['items']:
            np.testing.assert_array_equal(np.array(item['q'])[:5],seed[:5])
        self.assertAlmostEqual(seg['items'][-1]['q'][5],np.deg2rad(15))
        self.check_path(seg,seed)
        q=np.array(seg['items'][-1]['q']);p,R=self.fk(q)
        move=planner.segment(q,p+[0,0,.004],.04,'insert')
        self.check_path(move,q,R)

    def test_representative_nominal_route_then_tilt_and_insert(self):
        planner=self.planner();q=np.zeros(6);home,R=self.fk(q)
        targets=[home+[0,0,.08],[.10594432,home[1],.268152],
                 [.10594432,home[1],.346152],[.14594432,home[1],.346152]]
        for phase,target in zip(('raise','approach','lift','transport'),targets):
            seg=planner.segment(q,target,.045,phase)
            self.check_path(seg,q,R)
            q=np.array(seg['items'][-1]['q'])
            p,actual_R=planner.fk(q,.045)
            np.testing.assert_allclose(p,self.fk(q)[0],atol=1e-12)
            self.assertLess(np.linalg.norm(p-target),2e-5)
        seg=planner.segment(q,p,.045,'tilt',tilt_rad=np.deg2rad(10))
        self.check_path(seg,q)
        q=np.array(seg['items'][-1]['q']);p,R=self.fk(q)
        seg=planner.segment(q,p+[0,0,-.015],.045,'insert')
        self.check_path(seg,q,R)

    def test_return_to_zero_holds_all_position_joint_commands(self):
        planner=self.planner();seed=np.array([0,.4,-.2,0,-.2,np.deg2rad(10)])
        segment=planner.return_segment(seed,.04)
        self.check_path(segment,seed)
        for item in segment['items']:
            np.testing.assert_array_equal(np.asarray(item['q'])[:5],seed[:5])
            self.assertGreaterEqual(item['q'][5],0.)
            self.assertLessEqual(item['q'][5],seed[5])
        self.assertEqual(segment['phase'],'tilt_return')
        self.assertEqual(segment['items'][-1]['q'][5],0.)

    def test_unreachable_out_of_plane_or_invalid_tilt_is_rejected(self):
        planner=self.planner();p,_=self.fk(np.zeros(6))
        for target,tilt in [(p+[0,.001,0],None),(p+[5,0,0],None),(p,np.deg2rad(16))]:
            with self.assertRaises(ValueError):planner.segment(np.zeros(6),target,.04,'bad',tilt_rad=tilt)

if __name__=='__main__':unittest.main()
