"""Push-only closed initialization with compiled geometry; no physics steps."""
import copy,json,tempfile,unittest
from pathlib import Path
import numpy as np
import mujoco
from research_tasks import scene_settings
from research_spec import object_profile
from build_piper_scene import ROOT,DEFAULT_ROBOT,build_scene
from initial_layout import apply_home_contact_layout

class ClosedPushTests(unittest.TestCase):
    def test_only_push_starts_closed_and_placement_uses_closed_fingers(self):
        profile=object_profile('squishy');props=dict(mass_kg=.01,keff_N_mm=1.,mu_table=.1)
        cal=dict(status='virtual_calibrated',profile={**profile,'mass_kg':.01},target_keff_N_mm=1.,keff_N_mm=1.,young_pa=25000.)
        base=json.loads((ROOT/'config/research_b3_b5.json').read_text())
        for task,opening in [('push',0.),('lift',.035),('insertion',.035)]:
            with self.subTest(task=task),tempfile.TemporaryDirectory() as tmp:
                settings=scene_settings(profile,cal,props,.0005,task=task)
                settings['initial_arm_qpos']=[0.]*6;fixture=copy.deepcopy(base['fixture'])
                layout=apply_home_contact_layout(settings,fixture,[.045]*3,.005,DEFAULT_ROBOT,task,.55,.04,.08 if task=='insertion' else .04)
                self.assertEqual(settings['piper_scene_development_only']['initial_gripper_joint7_m'],opening)
                np.testing.assert_array_equal(layout['initial_finger_qpos'],[opening,-opening])
                cfg=Path(tmp)/'scene.json';cfg.write_text(json.dumps(settings));scene=build_scene(DEFAULT_ROBOT,cfg,Path(tmp)/'scene.xml')
                m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
                mujoco.mj_resetDataKeyframe(m,d,mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'research_initial'));mujoco.mj_forward(m,d)
                np.testing.assert_array_equal(d.qpos[:8],[0,0,0,0,0,0,opening,-opening])
                np.testing.assert_array_equal(d.ctrl,[0,0,0,0,0,0,opening])
                np.testing.assert_array_equal(d.qvel,np.zeros(m.nv))
                self.assertTrue(all(c.dist>=-1e-9 for c in d.contact),[(c.geom.tolist(),c.dist) for c in d.contact if c.dist<0])

if __name__=='__main__':unittest.main()

class ClosedPadRoundoffTests(unittest.TestCase):
    def test_closed_pad_touch_roundoff_is_not_a_physical_overlap(self):
        from grasp_insertion_geometry import closed_pad_roundoff_contact
        from types import SimpleNamespace
        m=SimpleNamespace(geom_size=np.ones((2,3))*.01)
        c=SimpleNamespace(geom=np.array([0,1]),dist=-6e-19,pos=np.array([.17,0,.21]))
        self.assertTrue(closed_pad_roundoff_contact(m,c,0.,{0:7,1:8}))
        c.dist=-1e-8
        self.assertFalse(closed_pad_roundoff_contact(m,c,0.,{0:7,1:8}))
        c.dist=-6e-19
        self.assertFalse(closed_pad_roundoff_contact(m,c,.01,{0:7,1:8}))
        self.assertFalse(closed_pad_roundoff_contact(m,c,0.,{0:7,1:7}))
