"""Approved zero-arm initialization, compiled FK only; no stepping."""
import tempfile
from pathlib import Path
import unittest
import numpy as np
import mujoco
from build_piper_scene import ROOT,DEFAULT_ROBOT,load_config,build_scene
from initial_layout import apply_home_contact_layout


class ZeroPoseTests(unittest.TestCase):
    def test_layout_and_scene_use_same_zero_arm_keyframe(self):
        import json
        material=load_config(ROOT/'config/push_scene_development.json')
        material['initial_arm_qpos']=[0.]*6
        material['piper_scene_development_only']['block_center_m']=[.47,.0014,.373]
        fixture=json.loads((ROOT/'config/research_b3_b5.json').read_text())['fixture']
        layout=apply_home_contact_layout(material,fixture,[.045]*3,.005,DEFAULT_ROBOT,'lift',.55)
        np.testing.assert_array_equal(layout['initial_arm_qpos'],np.zeros(6))
        with tempfile.TemporaryDirectory() as tmp:
            cfg=Path(tmp)/'cfg.json';cfg.write_text(json.dumps(material));scene=build_scene(DEFAULT_ROBOT,cfg,Path(tmp)/'scene.xml')
            m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m)
            key=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_KEY,'research_initial')
            self.assertGreaterEqual(key,0)
            mujoco.mj_resetDataKeyframe(m,d,key);mujoco.mj_fwdPosition(m,d)
            np.testing.assert_array_equal(d.qpos[:8],[0,0,0,0,0,0,.035,-.035])
            np.testing.assert_array_equal(d.ctrl,[0,0,0,0,0,0,.035])
            np.testing.assert_array_equal(d.qvel,np.zeros(m.nv))
            wrist=mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,'link6')
            np.testing.assert_allclose(d.xpos[wrist],layout['wrist_world_m'],atol=1e-12)


if __name__=='__main__':unittest.main()
