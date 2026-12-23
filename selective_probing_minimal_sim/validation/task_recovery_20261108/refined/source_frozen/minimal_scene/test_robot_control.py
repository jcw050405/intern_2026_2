"""Control wiring and contact compliance regression checks; no task episodes."""
import unittest
import numpy as np
import research_spec as spec

class RobotControlTests(unittest.TestCase):
    def test_research_contact_override_reaches_priority_one_surfaces(self):
        import json,tempfile
        from pathlib import Path
        import mujoco
        from build_piper_scene import build_scene,DEFAULT_ROBOT,load_config,ROOT
        settings=load_config(ROOT/'config/push_scene_development.json')
        settings['contact_model']={'solref':[.004,1.]}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'config.json').write_text(json.dumps(settings))
            m=mujoco.MjModel.from_xml_path(str(build_scene(DEFAULT_ROBOT,p/'config.json',p/'scene.xml')))
            for name in ['research_table','link7_collision_0','link8_collision_0']:
                g=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,name)
                np.testing.assert_allclose(m.geom_solref[g],[.004,1.])

class LiftHeightTrackingTests(unittest.TestCase):
    def test_payload_error_corrects_reference_without_position_jump(self):
        tracker=spec.LiftHeightTracker(.4,.02,.1)
        self.assertAlmostEqual(tracker.update(.005,.01),.40001)
        self.assertAlmostEqual(tracker.velocity,.001)

    def test_no_height_deficit_does_not_drive_arm_up(self):
        tracker=spec.LiftHeightTracker(.4,.02,.1)
        self.assertEqual(tracker.update(-.001,.01),.4)
        for _ in range(100):tracker.update(.02,.01)
        self.assertLessEqual(tracker.velocity,.02)

class ReleaseTrackingTests(unittest.TestCase):
    def test_recontact_invalidates_early_release_and_restarts_observation(self):
        release=spec.ContactReleaseTracker(.3)
        self.assertFalse(release.observe(1.,False,[0.,0.,0.]))
        self.assertFalse(release.observe(1.1,True,[.001,0.,0.]))
        self.assertFalse(release.observe(1.2,False,[.002,0.,0.]))
        self.assertFalse(release.observe(1.4,False,[.003,0.,0.]))
        self.assertTrue(release.observe(1.501,False,[.004,0.,0.]))
        self.assertEqual(release.time,1.2)
        np.testing.assert_array_equal(release.center,[.002,0.,0.])
        self.assertEqual(release.recontacts,1)

class ContactRegularizationTests(unittest.TestCase):
    def test_explicit_impratio_keeps_friction_coefficients_unchanged(self):
        import json,tempfile,mujoco
        from pathlib import Path
        from build_piper_scene import load_config,build_scene,DEFAULT_ROBOT,ROOT
        c=load_config(ROOT/'config/push_scene_development.json');c['contact_model']={'impratio':100}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'config.json').write_text(json.dumps(c))
            m=mujoco.MjModel.from_xml_path(str(build_scene(DEFAULT_ROBOT,p/'config.json',p/'scene.xml')))
            self.assertEqual(m.opt.impratio,100)
            gid=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_GEOM,'link7_collision_0')
            self.assertEqual(m.geom_friction[gid,0],.5)

class TiltPathTests(unittest.TestCase):
    def test_reachable_tilt_uses_continuous_joint_path_through_wrist_singularity(self):
        import tempfile,json,mujoco
        from pathlib import Path
        import grasp_insertion_geometry as geometry
        from build_piper_scene import ROOT,DEFAULT_ROBOT,build_scene
        with tempfile.TemporaryDirectory() as tmp:
            m=mujoco.MjModel.from_xml_path(str(build_scene(DEFAULT_ROBOT,ROOT/'config/development.json',Path(tmp)/'scene.xml')))
            seed=np.array([-.00187555,1.63506187,-1.52531379,-.13753389,-.01144941,.10900682])
            d=mujoco.MjData(m);d.qpos[:6]=seed;mujoco.mj_fwdPosition(m,d)
            b=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
            j=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_JOINT,'joint7')
            axis=d.xaxis[j].copy();axis*=1 if axis[1]>=0 else -1
            rotation=geometry.axis_rotation(axis,np.deg2rad(5))@np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
            goal=np.array([.39070406,.00062209,.42832750])
            path=geometry.joint_tilt_segment(m,seed,goal,rotation,.035,'tilt')
            np.testing.assert_allclose(path['items'][0]['q'],seed,atol=1e-12)
            end=path['items'][-1];d.qpos[:6]=end['q'];mujoco.mj_fwdPosition(m,d)
            self.assertLess(np.linalg.norm(d.xpos[b]-goal),2e-5)
            self.assertLess(np.linalg.norm(geometry.rotation_vector(rotation@d.xmat[b].reshape(3,3).T)),1e-5)
            points=np.array([item['p'] for item in path['items']])
            self.assertLess(np.linalg.norm(np.diff(points,axis=0),axis=1).max(),.001)

if __name__=='__main__':unittest.main()
