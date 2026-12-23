import unittest
from types import SimpleNamespace
import numpy as np
from insertion_observation import robot_fixture_record

class FixtureForceTests(unittest.TestCase):
    def test_force_record_retains_contact_side_and_frame(self):
        c=SimpleNamespace(frame=np.array([0,1,0,1,0,0,0,0,-1.]),dist=-.001,pos=np.array([1.,2.,3.]),friction=np.ones(5)*.5,solref=np.array([.02,1]),solimp=np.array([.9,.95,.001,.5,2]))
        r=robot_fixture_record(c,np.array([2.,3.,0.]),0,1.,'insert','wall',4)
        self.assertEqual(r['robot_side'],0)
        np.testing.assert_array_equal(r['frame_rows_world'],c.frame.reshape(3,3))
        np.testing.assert_array_equal(r['robot_force_world_N'],[-3,-2,0])

class FixtureGeometryTests(unittest.TestCase):
    def test_wall_contacts_are_separate_from_tool_and_table(self):
        import json,tempfile,mujoco
        from pathlib import Path
        from build_piper_scene import ROOT,DEFAULT_ROBOT
        from insertion_scene import build_insertion_scene,FIXTURE_NAMES
        from insertion_observation import InsertionObserver
        c=json.loads((ROOT/'config/insertion_development.json').read_text());f=c['fixture'];f['gap_m']=.027;f['mouth_world_m']=[.47,.0014,.37]
        # Collision-query fixture only: no integration, no physical episode.
        with tempfile.TemporaryDirectory() as tmp:
            scene=build_insertion_scene(DEFAULT_ROBOT,ROOT/'config/push_scene_development.json',f,Path(tmp)/'scene.xml')
            m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
            mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'development_open'));mujoco.mj_forward(m,d)
            o=InsertionObserver(m,d,f);s=o.state(d)
            self.assertGreater(s[FIXTURE_NAMES[0]+'_contacts'],0)
            self.assertGreater(s[FIXTURE_NAMES[1]+'_contacts'],0)
            self.assertEqual(s['tool_contacts'],0)
            self.assertEqual(s['robot_fixture_contacts'],0)

class RotationDefinitionTests(unittest.TestCase):
    def test_yaw_is_not_vertical_tilt(self):
        from insertion_observation import rotation_metrics
        R=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
        r=rotation_metrics(R)
        self.assertAlmostEqual(r['object_tilt_from_initial_rad'],0.)
        self.assertAlmostEqual(r['object_rotation_from_initial_rad'],np.pi/2)
